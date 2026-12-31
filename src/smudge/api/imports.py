"""Answers from other sites: typed in, pasted, from a file, read off a picture, or sent by the browser extension. Owner: import.

Every way but typing ends in the same place: a draft the student looks over and saves. Nothing is saved on their behalf.
"""
from __future__ import annotations

import hmac
import json
import tempfile
import threading
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from smudge import brand, importer, incoming, jobs, prep_sites, sets
from smudge.api.http import ApiError, Request, Routes

routes = Routes()


def _table(v: Any) -> incoming.Table:
    """{columns, rows} from the page or the extension, checked."""
    if not isinstance(v, dict) or not isinstance(v.get("columns"), list) or not isinstance(v.get("rows"), list) or not all(isinstance(r, dict) for r in v["rows"]):
        raise ApiError(400, "That was not a table.")
    columns = [str(c)[:80] for c in v["columns"][:60]]
    lost = {"Past the rows one page can bring.": v["cut"]} if isinstance(v.get("cut"), int) and v["cut"] > 0 else {}
    return incoming.Table(columns, [{c: str(r.get(c) or "") for c in columns} for r in v["rows"]], lost)


def _drafted(req: Request, name: str, got: incoming.Table, source: str | None, fixed: dict[str, str] | None = None) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return importer.draft_rows(rec, name, *got, source, fixed, got=got)


def _sums(rec: Any, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Totals by topic that were pasted or read: the page puts them in the typing form, to be checked there."""
    out = []
    for r in rows:
        scope, sure = importer.guess_type(rec, r["topic"])
        out.append(r | {"scope": scope if sure else None})
    return {"totals": out}


# ---- which sites, and when each last came in ----
@routes.get("/api/sites")
def sites(req: Request) -> dict[str, Any]:
    exam = (req.store.get_profile() or {}).get("exam_id")
    with sets.opened(req.store) as rec:
        came = {r["source"].lower(): dict(r) for r in rec.con.execute(
            "SELECT i.source, max(i.created_at) AS last_at, count(a.id) AS answers, max(a.answered_at) AS upto FROM imports i JOIN answers a ON a.import_id = i.id"
            " WHERE i.kind = 'answers' AND i.state = 'saved' AND a.exam_id = ? GROUP BY lower(i.source)", (rec.pack.id,))}
    out, seen = [], set()
    for s in prep_sites.for_exam(exam):
        c = came.get(s["name"].lower())
        seen.add(s["name"].lower())
        out.append(s | {"listed": True, "last_at": c and c["last_at"], "answers": c["answers"] if c else 0, "upto": c and c["upto"]})
    for k, c in came.items():                   # one we do not know, that they have used before
        if k not in seen:
            out.append({"id": k, "name": c["source"], "url": "", "ways": [w for w in prep_sites.WAYS if w != "extension"], "why": None, "steps": [], "comes": [], "missing": [], "tried": False, "terms_url": None,
                        "listed": False, "last_at": c["last_at"], "answers": c["answers"], "upto": c["upto"]})
    return {"sites": out, "checked": prep_sites.load()["checked"]}


@routes.post("/api/sites/key")
def key(req: Request) -> dict[str, Any]:
    """The extension's key, when they ask for it. A POST, because a browser always says where one of those comes from, and server.py turns other extensions away."""
    return {"key": req.app.secrets["api_token"]}


# ---- typed ----
@routes.post("/api/log/totals")
def log_totals(req: Request) -> dict[str, Any]:
    [site, rows] = req.need("site", "rows")
    b = req.json()
    with sets.opened(req.store) as rec:
        return importer.totals(rec, str(site), rows, b.get("at"), b.get("so_far") is True, b.get("timed") is True, b["minutes"] if isinstance(b.get("minutes"), (int, float)) else None)


# ---- a file, or a paste ----
@routes.post("/api/imports/file", upload=True)
def from_file(req: Request) -> dict[str, Any]:
    """{draft}, or {look: true} when it is a picture or an unknown PDF and an AI would have to read it."""
    name, source = unquote(req.headers.get("X-Filename") or "file")[:120], unquote(req.headers.get("X-Site") or "") or None
    got = incoming.read_file(name, req.body)
    if got is None:
        return {"look": True}
    test, _ = incoming.named(name)
    return {"draft": _drafted(req, name, got, source or ("LSAC LawHub" if "Your answer" in got[0] and req.body[:5] == b"%PDF-" else None), {"set": test} if test else None)}


OTHER = "In another list on the page, laid out in another way. Copy it by itself."


@routes.post("/api/imports/paste")
def paste(req: Request, way: str = "paste") -> dict[str, Any]:
    """{text, tables?, source?}. `tables` is what reader.js found in the copied page; the plain text is the fallback."""
    b = req.json()
    source, text = str(b.get("source") or "").strip() or None, str(b.get("text") or "")
    if source and not prep_sites.allows(source, way):
        raise ApiError(409, f"{source} does not allow copying its pages.", "Type your totals instead.", code="terms")
    name = f"{'Read' if way == 'extension' else 'Pasted'} from {source}" if source else "Pasted"
    if rows := incoming.tallies(text):
        with sets.opened(req.store) as rec:
            return _sums(rec, rows)
    best: tuple[int, dict[str, Any]] | None = None
    found = [_table(t) for t in (b.get("tables") or [])[:200]]
    tries: list[incoming.Table] = [incoming.together([("", x) for x in found], {}, OTHER, t) for t in found if t[1]]      # a page may show each module as its own table
    why: ApiError | None = None
    try:
        tries.append(incoming.pasted(text))
    except ApiError as e:
        why = e
        if e.code == "questions" and not tries:
            raise
    with sets.opened(req.store) as rec:         # the reading that explains the most rows wins
        for t in tries:
            if not t[1]:
                continue
            d = importer.draft_rows(rec, name, *t, source, got=t)
            score = 3 * (d["ready"] + d["waiting"] + d["already"]) - 2 * bool(d["asks"]) + d["rows"] - d["unclear_rows"] + sum(k in d["mapping"]["columns"] for k in ("type", "correct"))
            lose = d["id"]
            if (best is None or score > best[0]) and {"type", "correct"} & set(d["mapping"]["columns"]):
                lose, best = best[1]["id"] if best else None, (score, d)
            if lose:
                rec.con.execute("DELETE FROM imports WHERE id = ?", (lose,))
    if not best:
        raise why or ApiError(400, "We could not find a list of results in that.", "Copy the whole list, with right or wrong. Or type the totals.", code="no_rows")
    return {"draft": best[1]}


# ---- a picture, read by the student's own AI ----
class _Listen:
    """Collects the reply. It gives the model nothing to call."""

    def __init__(self) -> None:
        self.stopping, self.said = threading.Event(), []

    def text(self, delta: str) -> None:
        self.said.append(delta)

    def call(self, name: str, args: dict[str, Any], call_id: str | None = None) -> tuple[str, bool]:
        return "There are no tools here.", True

    def think(self, delta: str = "") -> None: ...
    def tool_start(self, *a: Any, **k: Any) -> None: ...
    def tool_end(self, *a: Any, **k: Any) -> None: ...
    def title(self, text: str) -> None: ...


@routes.get("/api/imports/reader")
def reader(req: Request) -> dict[str, Any]:
    """Whose AI would read a picture, so the page can say so before anything is sent."""
    p = _provider(req)
    return {"name": p["name"] if p else None}


def _chat(req: Request) -> Any:
    from smudge.api.chat import chat
    return chat(req)


def _provider(req: Request) -> dict[str, Any] | None:
    c = _chat(req)
    ready = c.usable()
    want = c.host.default().get("provider")
    return next((p for p in ready if p["id"] == want), ready[0] if ready else None)


@routes.post("/api/imports/look", upload=True)
def look(req: Request) -> dict[str, Any]:
    """{job}, result {draft} or {totals}. The picture goes to the AI they are signed in to, and is deleted here when it has answered."""
    from smudge.chat import intake
    from smudge.chat.providers.base import Ask, File, ProviderError
    name, source = unquote(req.headers.get("X-Filename") or "picture")[:120], unquote(req.headers.get("X-Site") or "") or None
    if source and not prep_sites.allows(source, "shots"):
        raise ApiError(409, f"{source} does not allow this.", "Type your totals instead.", code="terms")
    if sets.tutor_off(req.store):
        raise ApiError(409, "A timed section is running.", "Finish it first.", code="timed")
    try:
        data, kind = intake.accept(req.body, name)
    except intake.IntakeError as e:
        raise ApiError(400, e.message, e.fix) from None
    if kind not in intake.IMAGES and kind != "application/pdf":
        raise ApiError(400, "That is not a picture or a PDF.", incoming.MORE)
    p = _provider(req)
    if not p:
        raise ApiError(409, "No AI is ready on this computer.", "Set one up in Settings, or copy and paste the results instead.", code="no_ai")
    c, model = _chat(req), (_chat(req).host.default() or {})
    pick = model.get("model") if model.get("provider") == p["id"] and model.get("model") else p.get("default") or p["models"][0]["id"]

    def work(job: jobs.Job) -> dict[str, Any]:
        job.step(note=f"{p['name']} is reading it")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / ("page.pdf" if kind == "application/pdf" else "page." + kind.split("/")[1])
            f.write_bytes(data)
            f_ = File(f.name, kind, f)
            if kind == "application/pdf" and p["id"] == "codex":
                f_.text = intake.text_of(f, kind)
            hear, tid = _Listen(), "import-" + job.id
            try:
                c.providers[p["id"]].run(Ask(thread=tid, model=pick, effort=None, system=incoming.PROMPT, tools=[], ref=None, history="", text="Copy out the results in the attached file, as told.", files=[f_]), hear)
                kind_, got = incoming.from_reply("".join(hear.said))
            except ProviderError as e:
                raise jobs.JobError(e.message, e.fix) from None
            except ApiError as e:
                raise jobs.JobError(e.message, e.fix) from None
            finally:
                c.providers[p["id"]].forget(tid)
        with sets.opened(req.store) as rec:
            try:
                return _sums(rec, got) if kind_ == "totals" else {"draft": importer.draft_rows(rec, f"Read from {name}", *got, source, read_by=p["name"], got=got)}
            except ApiError as e:
                raise jobs.JobError(e.message, e.fix) from None
    return {"job": jobs.start(req.store, "look", work)}


# ---- the browser extension. server.py lets an extension reach /api/ext/ and nothing else ----
def _key(req: Request) -> None:
    if not hmac.compare_digest((req.headers.get("X-Import-Key") or "").encode(), req.app.secrets["api_token"].encode()):
        raise ApiError(401, "That key is not right.", "Copy it again from Sources.", code="key")


@routes.get("/api/ext/hello")
def hello(req: Request) -> dict[str, Any]:
    _key(req)
    return {"app": brand.NAME}


@routes.post("/api/ext/results")
def results(req: Request) -> dict[str, Any]:
    """Makes a draft and says where to look it over. It can add nothing by itself, and is told nothing about the record."""
    _key(req)
    [url, tables] = req.need("url", "tables")
    site = prep_sites.by_url(str(url))
    if not site or "extension" not in site["ways"]:
        raise ApiError(403, "The extension does not run on that site.", "Open Sources for the way that works there.", code="terms")
    if not isinstance(tables, list):
        raise ApiError(400, "That was not a table.")
    req.record = "own"                          # never the made-up student
    mine = str((req.store.get_profile() or {}).get("exam_id") or "")
    if away := importer.other_site(mine, url) or (None if any(s["id"] == site["id"] for s in prep_sites.for_exam(mine)) else site["name"]):
        raise ApiError(409, f"That page is for {'the ' if away.isupper() else ''}{away}, and the app is set for the {mine.split('-')[0].upper()}.", "Switch tests in the app first.", code="exam")
    got = paste(Request(req.app, "POST", "/api/imports/paste", {}, {}, req.headers, json.dumps({"source": site["name"], "tables": tables}).encode(), "own"), "extension")
    return {"id": got["draft"]["id"]}


@routes.get("/api/imports/:id")
def one(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return importer.draft_out(rec, importer.row(rec, req.params["id"]))


@routes.post("/api/log")
def log(req: Request) -> dict[str, Any]:
    [answers] = req.need("answers")
    if not isinstance(answers, list) or not all(isinstance(a, dict) for a in answers):
        raise ApiError(400, "Send a list of answers.")
    with sets.opened(req.store) as rec:
        return importer.log(rec, answers)


@routes.get("/api/imports")
def imports(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return {"imports": [importer.draft_out(rec, r, sample=False) for r in rec.con.execute("SELECT * FROM imports WHERE kind = 'answers' AND state != 'undone' ORDER BY created_at DESC LIMIT 50").fetchall()]}


@routes.post("/api/imports")
def draft(req: Request) -> dict[str, Any]:
    name, text = req.need("name", "text")
    with sets.opened(req.store) as rec:
        return importer.draft(rec, str(name), str(text), req.json().get("source"))


@routes.post("/api/imports/:id/check")
def check(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return importer.commit(rec, req.params["id"], req.json().get("mapping"), keep=False)


@routes.post("/api/imports/:id/save")
def save(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return importer.commit(rec, req.params["id"], req.json().get("mapping"), keep=True, replace=req.json().get("replace") is True)


@routes.delete("/api/imports/:id")
def undo(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        importer.undo(rec, req.params["id"])
    return {"ok": True}
