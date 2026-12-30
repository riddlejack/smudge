"""Free official tests, fetched from the publisher to this computer. Owner: official."""
from __future__ import annotations

import mimetypes
import re
from typing import Any
from urllib.parse import unquote

from smudge import jobs
from smudge.api.http import ApiError, Reply, Request, Routes
from smudge.exams import ExamPackError, load_exam
from smudge.official import catalogue, library
from smudge.official.common import Unreadable

routes = Routes()


def _source(req: Request, fetchable: bool = False) -> dict[str, Any]:
    src = catalogue.BY_ID.get(req.params["id"])
    if not src:
        raise ApiError(404, "We do not know that source.", "Pick one from the list.")
    if fetchable and not src.get("files"):
        raise ApiError(409, f"{src['publisher']} does not allow its questions in other apps.", "Open it there, then log your result here.", code="link_only")
    return src


@routes.get("/api/sources")
def sources(req: Request) -> dict[str, Any]:
    exam = (req.store.get_profile() or {}).get("exam_id")
    ours = [library.public(req.store, s) for s in catalogue.SOURCES if s["exam"] == exam]
    return {"official": ours + _links(req, exam, {s["url"] for s in ours}), "sites": catalogue.SITES}


def _links(req: Request, exam: str | None, have: set[str]) -> list[dict[str, Any]]:
    """The official practice an exam pack names (docs/EXAMS.md), in the same shape. They open at the publisher."""
    try:
        card = load_exam(exam or "", req.store.custom_exams_dir).card()
    except ExamPackError:
        return []
    return [{"id": f"{exam}-link-{n}", "exam": exam, "name": x["name"], "publisher": (card["body"] or {}).get("name", ""), "what": x["what"], "how": "link", "url": x["url"], "terms_url": None,
             "state": "none", "job": None, "questions": 0, "error": None, "when": "Free" if x.get("free") else "Paid", "log": [], "dropped": []} for n, x in enumerate(card["links"]) if x["url"] not in have]


@routes.post("/api/sources/:id/fetch")
def fetch(req: Request) -> dict[str, Any]:
    return {"job": library.begin(req.store, _source(req, fetchable=True))}


@routes.post("/api/sources/:id/file", upload=True)
def file(req: Request) -> dict[str, Any]:
    src = _source(req, fetchable=True)
    if not req.body:
        raise ApiError(400, "That file is empty.", "Choose the file you saved from the publisher.")
    try:
        got = library.from_upload(req.store, src, unquote(req.headers.get("X-Filename") or ""), req.body)
    except Unreadable as e:
        raise ApiError(400, str(e), f"Save the files from {src['publisher']} without renaming them.") from e
    if isinstance(got, int):
        return {"job": jobs.start(req.store, "source", lambda job: {"source": src["id"], "waiting_for": got})}
    return {"job": library.begin(req.store, src, got)}


@routes.get("/api/sources/:id/files/:name")
def picture(req: Request) -> Reply:
    name = req.params["name"]
    f = library.folder(req.store, _source(req)["id"]) / "files" / name
    if not re.fullmatch(r"[\w-]+\.(png|jpe?g|gif)", name) or not f.is_file():
        raise ApiError(404, "That picture is not here.")
    return Reply(f, type=mimetypes.guess_type(name)[0] or "image/png", headers={"Cache-Control": "private, max-age=86400"})


@routes.delete("/api/sources/:id")
def remove(req: Request) -> dict[str, Any]:
    src = _source(req)
    if library.public(req.store, src)["state"] == "fetching":
        raise ApiError(409, "It is still downloading.", "Try again when it is done.")
    library.remove(req.store, src)
    return {"ok": True}
