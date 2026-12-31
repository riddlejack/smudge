"""The connector: the student's record and questions inside Claude, Codex and other apps, over MCP (stdio, or HTTP at /mcp/<token>).

Six tools shared with the tutor (smudge.tools), plus start for the first minutes and two that write: submit_answer and save_learning. Apps that can draw cards (MCP
Apps) get the question and its figure as a card, and the card itself saves the answer. Others get the same question as text.

A key never leaves here before the question is answered. show() sends items.public only; submit_answer() returns the key with the result;
and in an app with cards the model is not given submit_answer at all, so it cannot answer to find out.
"""
from __future__ import annotations

import json
import re
import secrets
import sys
import threading
import traceback
from dataclasses import dataclass
from typing import Any

from smudge import __version__, brand, items
from smudge.api.http import ApiError
from smudge.connect import cards
from smudge.contract import ContractError
from smudge.db import now_iso

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
UI = "io.modelcontextprotocol/ui"
INSTRUCTIONS = (
    f"{brand.NAME}: the student's own test prep, kept on this computer. To practise, call show; it deals a question they have not seen. "
    "If no test is chosen yet, ask which one they are taking and call start. "
    "Never give or hint at the answer before they answer. When a key is withheld, help with the next step only. "
    "Trust the stored key and hold to it. When they show a misconception or a new understanding, call save_learning once, in one sentence. "
    "Never save small talk. Use the counts from progress and never make up a number."
)
TEXT = {"type": "string"}


def _tool(name: str, title: str, description: str, props: dict[str, Any], need: list[str] | None = None, *, writes: bool = False, again: bool = False, ui: dict[str, Any] | None = None) -> dict[str, Any]:
    t = {"name": name, "title": title, "description": description, "inputSchema": {"type": "object", "properties": props} | ({"required": need} if need else {}),
         "annotations": {"readOnlyHint": not writes, "openWorldHint": False} | ({"destructiveHint": False, "idempotentHint": again} if writes else {})}
    return t | ({"_meta": {"ui": ui}} if ui else {})


FIGURE = (
    "A diagram to draw, exact and never by eye. {kind:'geometry', points:{A:[0,0], B:[4,0], C:{dist:{A:3,B:5}}}, segments:[['A','B'],...], circles:[{center,radius}], "
    "angles:[{at,from,to,label,right}]} | {kind:'plot', functions:[{expr:'x^2-2'}], points:[{x,y,label}], regions:[{where:'y > x'}]} | {kind:'chart', type:'bar|line|scatter|box', categories, series:[{name,data}]} | "
    "{kind:'table', columns, rows} | {kind:'numberline', min, max, points:[{at,open}], intervals:[{from,to}]} | {kind:'venn', sets:[{label}], regions:{'0':..,'01':..}} | "
    "{kind:'argument', premises, gap, conclusion} | {kind:'steps', items}"
)
TOOLS: list[dict[str, Any]] = [
    _tool("start", "Set up, or open the app", "The first time: set the test they are taking. With page: open the app in their browser, starting it if it is not running.", {
        "exam": TEXT | {"description": "Such as LSAT. Ask them, never guess."}, "test_date": TEXT | {"description": "YYYY-MM-DD, if they have one."}, "page": {"type": "boolean"}}, writes=True, again=True),
    _tool("show", "Show a question or a diagram", "Show a practice question, or draw a diagram. With no arguments: a new question they have never seen.", {
        "topic": TEXT | {"description": "Such as algebra. Leave out for a mix."},
        "kind": {"enum": ["new", "redo", "variant"], "description": "redo: one they missed. variant: a kind they know, new numbers."},
        "question_id": TEXT, "figure": {"type": "object", "description": FIGURE}, "title": TEXT}, writes=True, ui={"resourceUri": cards.URI}),
    _tool("screen", "See what is open", "What the student has open in the app.", {}),
    _tool("search", "Search the record", "Find questions they have met, misses, notes, words and past chats.",
          {"query": TEXT, "kind": {"enum": ["question", "miss", "note", "word", "chat"]}, "limit": {"type": "integer"}}, ["query"]),
    _tool("read", "Read one item", "One thing search found, in full. A question's key is withheld until it is answered, and while a redo is due.", {"id": TEXT}, ["id"]),
    _tool("progress", "See progress", "What is costing them points, with counts and what is due. deep: what stands out in their whole record, tested against luck, with examples to read.", {"topic": TEXT, "deep": {"type": "boolean"}}),
    _tool("act", "Do something in the app", "words {words:[{word,meaning}], list}. set {topic, n, intent:new|redo}: a set to do in the app. note {text, question_id}. "
          "log {answers:[{site, topic, correct, given, key, seconds, at}]}: from another site. cause {id, cause, note}: why a miss happened. forget {id}: delete a note. "
          "report {text, question_id}: something is wrong.", {
        "do": {"enum": ["words", "set", "note", "log", "cause", "forget", "report"]}, "text": TEXT, "topic": TEXT, "question_id": TEXT, "id": TEXT, "words": {"type": "array", "items": {"type": "object"}},
        "list": TEXT, "n": {"type": "integer"}, "intent": TEXT, "answers": {"type": "array", "items": {"type": "object"}}, "cause": TEXT, "note": TEXT}, ["do"], writes=True),
    _tool("submit_answer", "Save an answer", "Save the student's own answer to the question show dealt, and get the key. Never answer for them.", {
        "set_id": TEXT, "given": {"description": "'B', ['A','C'], '3/4', or {blank: choice}"}, "pos": {"type": "integer"}, "seconds": {"type": "integer"},
        "helped": {"type": "boolean", "description": "You gave a hint first."}, "request": TEXT}, ["set_id", "given"], writes=True, again=True, ui={"visibility": ["app", "model"]}),
    _tool("save_learning", "Save what they learned", "Save one lasting fact about the student: a misconception, or something they now understand. One sentence. They can see and delete it.", {
        "text": TEXT | {"maxLength": 300}, "topic": TEXT, "question_id": TEXT}, ["text"], writes=True, again=True),
]
SHARED = {"screen", "search", "read", "progress", "act"}


# ---- who is asking ----
@dataclass
class Session:
    """One app's connection. Over HTTP it travels in the Mcp-Session-Id header, so the server keeps nothing."""
    id: str = "other"
    name: str = "Another app"
    ui: bool = False

    KNOWN = {"claude-code": ("claude-code", "Claude Code"), "claude-ai": ("claude-desktop", "Claude"), "claude-desktop": ("claude-desktop", "Claude"),
             "codex": ("codex", "Codex"), "openai": ("chatgpt", "ChatGPT"), "chatgpt": ("chatgpt", "ChatGPT")}

    @classmethod
    def of(cls, params: dict[str, Any]) -> "Session":
        info = params.get("clientInfo") or {}
        raw = str(info.get("name") or "")
        slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")[:40] or "other"
        known = next((v for k, v in cls.KNOWN.items() if slug.startswith(k)), None)
        caps = params.get("capabilities") or {}
        ui = UI in (caps.get("extensions") or {}) or UI in (caps.get("experimental") or {})
        return cls(*(known or (slug, str(info.get("title") or raw or "Another app")[:60])), ui)

    def token(self) -> str:
        return f"{self.id}.{int(self.ui)}.{secrets.token_hex(8)}"

    @classmethod
    def from_token(cls, token: str | None) -> "Session":
        m = re.fullmatch(r"([a-z0-9-]{1,40})\.([01])\.[0-9a-f]{16}", token or "")
        return cls(m[1], next((n for i, n in cls.KNOWN.values() if i == m[1]), m[1]), m[2] == "1") if m else cls()


def _seen(store: Any, s: Session, transport: str, version: str | None = None, call: bool = False) -> None:
    at = now_iso()
    with store.connect() as con:
        con.execute("INSERT INTO mcp_clients(id, name, version, transport, first_at, last_at, calls) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET"
                    " name = excluded.name, version = COALESCE(excluded.version, version), transport = excluded.transport, last_at = excluded.last_at, calls = calls + excluded.calls",
                    (s.id, s.name, version, transport, at, at, int(call)))


# ---- the tools ----
def _scope(pack: Any, topic: Any) -> str | None:
    """'algebra', 'Algebra' or 'quant.algebra' -> the address. Unknown topics are an error that lists the real ones."""
    from smudge.record import Names
    names = Names(pack)
    t = str(topic or "").strip().lower()
    if not t or t in ("mixed", "any", "all"):
        return None
    if t in names.all:
        return t
    hits = [k for k, v in names.all.items() if v.lower() == t or k.split(".")[-1].replace("_", " ") == t.replace("_", " ")]
    hits = hits or [k for k, v in names.all.items() if t in v.lower()]
    if hits:
        return min(hits, key=len)
    raise ApiError(404, f"There is no topic called {topic}.", f"Topics: {', '.join(f'{k} ({v})' for k, v in names.all.items() if k.count('.') < 2)}")


def _ready(store: Any) -> None:
    from smudge import sets
    if not store.get_profile():
        raise ApiError(409, "No test is chosen yet.", "Ask which test they are taking, then call start with it.", "no_profile")
    if sets.tutor_off(store):
        raise ApiError(409, "A timed section is running, so help is off.", "Finish it in the app first.", "timed")


def _question_text(q: dict[str, Any]) -> str:
    """The question as words, for apps without cards."""
    out, p, r = [], q.get("passage"), q["response"]
    if p:
        out += [p.get("title") or "", p.get("body") or "", *(f"{x['label']}\n{x.get('body') or json.dumps(x.get('figure'))}" for x in p.get("parts") or [])]
        if p.get("figure"):
            out.append(f"Figure: {json.dumps(p['figure'])}")
    out += [q.get("directions") or "", re.sub(r"\{\{(\w+)\}\}", r"(\1) ____", q["stem"])]
    if q.get("figure"):
        out.append(f"Figure: {json.dumps(q['figure'])}")
    out += [f"{c['id']}) {c['text']}" for c in q.get("choices") or []]
    for s in r.get("slots") or []:
        out.append(f"{s.get('label') or 'Blank ' + s['id']} [{s['id']}]: " + "; ".join(f"{c['id']}) {c['text']}" for c in s.get("choices") or q.get("choices") or []))
    if r["kind"] == "many":
        out.append(f"Pick {r['pick']}." if r.get("pick") else "Pick all that apply.")
    return re.sub(r"\[([^\]]*)\]\{#\w+\}", r"\1", "\n\n".join(x for x in out if x))


def show(store: Any, s: Session, a: dict[str, Any]) -> dict[str, Any]:
    from smudge import sets
    if a.get("figure"):
        from smudge.chat import figures
        spec = a["figure"]
        kind = spec.get("kind") if isinstance(spec, dict) else None
        wrong = "Cards cannot draw this kind. Use steps, argument, table or another typed kind." if kind in ("mermaid", "html") else None if kind == "question" else figures.check(spec)
        if wrong:
            raise ApiError(400, wrong, "Fix the figure and call show again.")
        if kind != "question":
            text = "The student sees this drawn." if s.ui else "This app cannot draw it. Describe it in words, or tell the student it draws in the Smudge page.".replace("Smudge", brand.NAME)
            return {"text": text, "data": {"kind": "figure", "title": a.get("title"), "figure": spec}}
        a = {"question_id": spec.get("question_id")}
    _ready(store)
    scope = _scope(store.active_exam(), a.get("topic"))
    ids = [str(a["question_id"])] if a.get("question_id") else None
    with sets.opened(store) as rec:
        # One open question per app: leaving one unanswered must not fill Today with sets to continue.
        for r in rec.con.execute("SELECT id FROM sets WHERE by = ? AND asked = 1 AND closed_at IS NULL", (s.name,)).fetchall():
            sets.close(rec, r[0])
        v = sets.start(rec, intent="pick" if ids else a.get("kind") or "new", scope=scope, n=1, ids=ids, by=s.name)
        if not v["cards"]:
            offers = "; ".join(n["label"] for n in v["next"])
            return {"text": ("That question is not here." if ids else f"None left in {v['title']}.") + (f" You could offer: {offers}." if offers else ""), "data": {"kind": "none", "next": v["next"]}}
        sets.shown(rec, v["id"], v["cards"][0]["pos"])
    c = v["cards"][0]
    q = items.public(c["question"])
    met = " They have met it before." if c["met"] else ""
    rule = f"The student sees this question on a card and answers there.{met} Do not repeat it. Do not solve it or hint at the answer until they have answered."
    text = (f"{rule}\n\n" if s.ui else
            f"Show the student this question as written, then wait.{met} When they answer, call submit_answer with set_id {v['id']}. Do not solve it or hint first.\n\n") + _question_text(q)
    return {"text": text, "data": {"kind": "question", "for_the_model": rule, "set_id": v["id"], "title": v["title"], "scope": scope, "cards": [{"pos": c["pos"], "question": q}]}}


def _given(raw: Any, response: dict[str, Any]) -> Any:
    """'a, c' or 'A' or '["A"]' as the question's kind wants it."""
    kind = response.get("kind")
    if isinstance(raw, str) and raw.strip()[:1] in ("[", "{"):
        try:
            raw = json.loads(raw)
        except ValueError:
            pass
    if kind == "many" and not isinstance(raw, list):
        return sorted({x.upper() for x in re.split(r"[^A-Za-z0-9]+", str(raw)) if x})
    if kind == "one":
        return str(raw[0] if isinstance(raw, list) and raw else raw).strip().strip("().").upper()
    if kind in ("blanks", "grid"):
        if not isinstance(raw, dict):
            raise ApiError(400, "This question has more than one part.", f"Send given as an object with {', '.join(x['id'] for x in response['slots'])}.")
        return raw
    return raw if kind == "many" else str(raw)


def submit_answer(store: Any, s: Session, a: dict[str, Any]) -> dict[str, Any]:
    from smudge import sets
    _ready(store)
    pos = int(a.get("pos") or 0)
    with store.connect() as con:
        row = con.execute("SELECT c.question_id, x.id AS section FROM cards c LEFT JOIN sections x ON x.set_id = c.set_id WHERE c.set_id = ? AND c.pos = ?", (str(a.get("set_id")), pos)).fetchone()
    if not row or row["section"]:
        raise ApiError(404, "That question is not open.", "Call show for a new one.")
    it = store.get_item(row["question_id"])
    given = _given(a.get("given"), it["response"])
    allowed = {c["id"].upper() for c in it.get("choices") or []}
    if it["response"]["kind"] in ("one", "many") and not items.is_blank(given) and not {str(x).upper() for x in ([given] if isinstance(given, str) else given)} <= allowed:
        raise ApiError(400, "That is not one of the choices.", f"Choices: {', '.join(sorted(allowed))}.")
    if a.get("helped"):
        sets.mark_aided(store, it["id"])
    with sets.opened(store) as rec:
        out = sets.answer(rec, str(a["set_id"]), pos=pos, given=given, seconds=a.get("seconds") or 0, request=a.get("request"))
    ex = (out["reveal"] or {}).get("explanation") or {}
    from smudge.store import answer_text
    text = "Saved." if out["correct"] is None else f"{'Right' if out['correct'] else 'Wrong'}. Saved. The key is {answer_text(it['key'])}."
    for k, label in (("key_step", "Key step"), ("trap", "The trap"), ("full", "Explanation")):
        text += f"\n{label}: {ex[k]}" if ex.get(k) else ""
    return {"text": text, "data": out}


def save_learning(store: Any, s: Session, a: dict[str, Any]) -> dict[str, Any]:
    text = " ".join(str(a.get("text") or "").split())
    if not text or len(text) > 300:
        raise ApiError(400, "Send one sentence, up to 300 characters.")
    try:
        topic = _scope(store.active_exam(), a.get("topic"))
    except (ApiError, ContractError):
        topic = None                    # worth keeping without its topic
    qid = a.get("question_id") if a.get("question_id") and store.get_item(str(a["question_id"])) else None
    with store.connect() as con:
        old = con.execute("SELECT id FROM notes WHERE kind = 'learned' AND text = ? AND deleted_at IS NULL", (text,)).fetchone()
    if not old:
        from smudge import tools
        tools.act(store, do="note", kind="learned", text=text, question_id=qid, topic=topic, by=s.name)
    return {"text": "Saved. The student can see and delete it."}


def _chat(store: Any, cid: str) -> str | None:
    """A saved chat as words, the end of it when it is long."""
    with store.connect() as con:
        c = con.execute("SELECT title, updated_at FROM chats WHERE id = ?", (cid,)).fetchone()
        evs = [json.loads(r[0]) for r in con.execute("SELECT ev_json FROM chat_events WHERE thread_id = ? ORDER BY seq", (cid,))] if c else []
    if not c:
        return None
    said, who = [], ""
    for e in evs:
        if e["t"] in ("user", "text"):
            now = "Student" if e["t"] == "user" else "Tutor"
            said.append((f"\n{now}: " if now != who else "") + (e.get("text") or e.get("delta") or ""))
            who = now
    body = "".join(said).strip()
    return f"{c['title']} ({c['updated_at'][:10]})\n" + (f"[start left out]\n{body[-12000:]}" if len(body) > 12000 else body)


def shared(store: Any, s: Session, name: str, a: dict[str, Any]) -> Any:
    """The tools the tutor has too, with topics by name and without its way to answer a question."""
    from smudge import tools
    if name != "progress":
        _ready(store)
    if name in ("progress", "act") and "topic" in a:
        a["scope"] = _scope(store.active_exam(), a.pop("topic"))
    if name == "read" and (chat := _chat(store, str(a.get("id")))):
        return chat
    if name == "act":
        do = a.get("do")
        if do not in ("words", "set", "note", "log", "cause", "forget", "report"):          # `answer` would hand over the key
            raise ApiError(400, "do is words, set, note, log, cause, forget or report.")
        if do == "note":
            a |= {"kind": "note", "topic": a.pop("scope", None)}
        if do == "log":
            pack = store.active_exam()
            a["answers"] = [{k: v for k, v in x.items() if k != "topic"} | {"scope": x.get("scope") or _scope(pack, x.get("topic"))} for x in a.get("answers") or [] if isinstance(x, dict)]
        a["by"] = s.name
    return tools.TOOLS[name](store, **a)


def call_tool(store: Any, name: str, args: dict[str, Any] | None = None, session: Session | None = None) -> dict[str, Any]:
    """{text, data?}: what the model reads, and what a card draws. Raises ApiError with words for the model."""
    s, a = session or Session(), {k: v for k, v in (args or {}).items() if v is not None}
    if name == "show":
        return show(store, s, a)
    if name == "start":
        from smudge.connect.start import start
        return start(store, a)
    if name == "submit_answer":
        return submit_answer(store, s, a)
    if name == "save_learning":
        return save_learning(store, s, a)
    if name in SHARED:
        out = shared(store, s, name, a)
        return {"text": out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)}
    raise ApiError(404, f"There is no tool called {name}.")


# ---- the protocol ----
def tools_for(s: Session) -> list[dict[str, Any]]:
    """In an app with cards only the card may submit. Elsewhere the model passes on what the student typed."""
    out = []
    for t in TOOLS:
        if t["name"] == "submit_answer":
            t = t | {"_meta": {"ui": {"visibility": ["app"]}}} if s.ui else {k: v for k, v in t.items() if k != "_meta"}
        out.append(t)
    return out


def handle_rpc(store: Any, msg: Any, session: Session | None = None, transport: str = "http") -> dict[str, Any] | None:
    """One JSON-RPC message. None for a notification. `session` is updated by initialize."""
    s = session if session is not None else Session()
    if not isinstance(msg, dict) or not isinstance(msg.get("method"), str):
        return None if isinstance(msg, dict) and ("result" in msg or "error" in msg) else {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Not a request."}}
    method, params, rid = msg["method"], msg.get("params") or {}, msg.get("id")
    if "id" not in msg:
        return None
    try:
        if method == "initialize":
            new = Session.of(params)
            s.id, s.name, s.ui = new.id, new.name, new.ui
            _seen(store, s, transport, str((params.get("clientInfo") or {}).get("version") or "")[:40] or None)
            asked = params.get("protocolVersion")
            result: Any = {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}, "resources": {}, "extensions": {UI: {}}},
                           "serverInfo": {"name": brand.SLUG, "title": brand.NAME, "version": __version__}, "instructions": INSTRUCTIONS}
        elif method == "tools/list":
            result = {"tools": tools_for(s)}
        elif method == "tools/call":
            _seen(store, s, transport, call=True)
            try:
                out = call_tool(store, str(params.get("name")), params.get("arguments") or {}, s)
                # Only for apps with cards. Claude Code shows the model the data and drops the words, and the words are what tell it not to give the answer.
                data = {"structuredContent": out["data"]} if out.get("data") and s.ui else {}
                result = {"content": [{"type": "text", "text": out["text"]}], "isError": False} | data
            except (ApiError, ContractError) as e:
                fix = getattr(e, "fix", None)
                result = {"content": [{"type": "text", "text": f"{e} {fix}" if fix else str(e)}], "isError": True}
        elif method == "resources/list":
            result = {"resources": [cards.about()]}
        elif method == "resources/templates/list":
            result = {"resourceTemplates": []}
        elif method == "resources/read":
            found = cards.read(str(params.get("uri")))
            if not found:
                return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32002, "message": "There is nothing at that address."}}
            result = {"contents": [found]}
        elif method == "ping":
            result = {}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"No method {method}."}}
    except Exception as e:
        traceback.print_exc()               # stderr. The model gets no internals
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602 if isinstance(e, (TypeError, ValueError)) else -32603, "message": "Something went wrong here. Try again."}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def serve_stdio(store: Any) -> int:
    """MCP over stdin and stdout, one message a line. Works with the app closed: same records, same questions."""
    s, out = Session(), sys.stdout
    sys.stdout = sys.stderr                 # a stray print must not break the stream
    load = threading.Thread(target=store.load_packs, daemon=True)
    load.start()                            # answer hello at once, even while a new bank is read in
    for stream in (sys.stdin, out):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply: Any = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Not JSON."}}
        else:
            if isinstance(msg, dict) and msg.get("method") == "tools/call":
                load.join()
            reply = handle_rpc(store, msg, s, "stdio")
        if reply is not None:
            out.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out.flush()
    return 0
