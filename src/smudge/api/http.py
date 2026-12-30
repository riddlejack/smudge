"""The small part of HTTP the route modules need. No framework.

    routes = Routes()

    @routes.get("/api/notes/:id")
    def note(req):                       # return a dict or list for JSON, or a Reply
        return {"id": req.params["id"]}

Raise ApiError for anything the person should read. Host and Origin are already checked before a handler runs.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

MAX_JSON = 5_000_000
MAX_UPLOAD = 200_000_000


class ApiError(Exception):
    """An error the page shows as written: what happened, then what to do next."""

    def __init__(self, status: int, message: str, fix: str | None = None, code: str | None = None, to: str | None = None, exam: str | None = None):
        super().__init__(message)
        self.status, self.message, self.fix, self.code = status, message, fix, code
        self.to, self.exam = to, exam            # a page to go to, and the exam it belongs to

    def body(self) -> dict[str, Any]:
        return {"error": {k: v for k, v in (("message", self.message), ("fix", self.fix), ("code", self.code), ("to", self.to), ("exam", self.exam)) if v}}


@dataclass
class App:
    """What handlers share. Kept on req.app."""
    store: Any
    secrets: dict[str, str]
    port: int = 0
    sample: bool = False            # showing the made-up student
    extra: dict[str, Any] = field(default_factory=dict)     # one key per lane, such as extra["chat"]


@dataclass
class Request:
    app: App
    method: str
    path: str
    params: dict[str, str]
    query: dict[str, str]
    headers: Any
    body: bytes = b""
    record: str | None = None       # set by a handler that has just changed whose record this page shows

    @property
    def whose(self) -> str:
        """"own" or "sample": the record this page is showing. Each tab says, so the made-up student in one never moves another."""
        said = self.record or (self.headers.get("X-Record") if self.headers else None) or self.query.get("record")      # a stream cannot carry a header
        return said if said in ("own", "sample") else "sample" if self.app.sample else "own"

    @property
    def store(self) -> Any:
        x = self.app.extra
        if self.whose == "own":
            return x.get("own") or self.app.store
        if self.app.sample:
            return self.app.store
        if x.get("sample"):
            return x["sample"]
        raise ApiError(409, "This tab is showing the made-up student, who has been put away.", "Reload the page.", code="record")

    def json(self) -> dict[str, Any]:
        try:
            v = json.loads(self.body or b"{}")
        except ValueError:
            v = None
        if not isinstance(v, dict):
            raise ApiError(400, "That request was not readable.", code="bad_json")
        return v

    def need(self, *names: str) -> list[Any]:
        """Values that must be in the JSON body."""
        b = self.json()
        missing = [n for n in names if b.get(n) in (None, "")]
        if missing:
            raise ApiError(400, f"Missing: {', '.join(missing)}.", code="missing")
        return [b[n] for n in names]


@dataclass
class Reply:
    """Anything that is not plain JSON with a 200. `body` may be bytes, a Path, or an iterator of bytes (streamed)."""
    body: bytes | Path | Iterable[bytes] = b""
    status: int = 200
    type: str = "application/octet-stream"
    headers: dict[str, str] = field(default_factory=dict)


def sse(events: Iterable[tuple[int | None, Any]]) -> Reply:
    """Server-sent events from (id, JSON value) pairs. Yield (None, None) about every 15 s so a closed page is noticed."""
    def lines() -> Iterable[bytes]:
        for eid, data in events:
            if data is None:
                yield b": keep\n\n"
            else:
                yield (f"id: {eid}\n" if eid is not None else "").encode() + b"data: " + json.dumps(data, ensure_ascii=False).encode() + b"\n\n"
    return Reply(lines(), type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@dataclass
class Route:
    method: str
    pattern: str
    handler: Callable[[Request], Any] | None    # None: in the contract, not built yet
    upload: bool = False                        # takes raw bytes, up to MAX_UPLOAD

    def __post_init__(self) -> None:
        self.regex = re.compile("^" + re.sub(r":(\w+)", r"(?P<\1>[^/]+)", self.pattern) + "$")


class Routes:
    def __init__(self) -> None:
        self.all: list[Route] = []

    def add(self, method: str, pattern: str, upload: bool = False) -> Callable:
        def deco(fn: Callable[[Request], Any]) -> Callable[[Request], Any]:
            self.all = [r for r in self.all if (r.method, r.pattern) != (method, pattern)]     # replaces a todo
            self.all.append(Route(method, pattern, fn, upload))
            return fn
        return deco

    def get(self, p: str) -> Callable:
        return self.add("GET", p)

    def post(self, p: str, upload: bool = False) -> Callable:
        return self.add("POST", p, upload)

    def patch(self, p: str) -> Callable:
        return self.add("PATCH", p)

    def delete(self, p: str) -> Callable:
        return self.add("DELETE", p)

    def todo(self, *specs: str) -> None:
        """Routes in docs/API.md that nobody has built yet. Delete the line when you build it."""
        for s in specs:
            method, pattern = s.split()
            self.all.append(Route(method, pattern, None))
