"""The chat: threads, replies, tools, files. One event model whatever the provider. See README.md for how an app plugs in."""
from __future__ import annotations

import json
import mimetypes
import re
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Iterator, Protocol

from . import figures, intake, skills
from .providers.base import Ask, Done, File, Provider, ProviderError
from .store import ChatStore, merged, new_id, no_key, now

HISTORY = 40_000            # characters of the chat so far given to a new session
OUTPUT = 60_000             # characters of one tool result
REST_AFTER = 600            # seconds before an unused process is closed


class ChatError(Exception):
    def __init__(self, status: int, message: str, fix: str | None = None, code: str | None = None):
        super().__init__(message)
        self.status, self.message, self.fix, self.code = status, message, fix, code


class Host(Protocol):
    """Everything the chat needs from the app around it. The only seam: see adapter.py."""
    folder: Path                                                                # ours to write in

    def connect(self) -> Any: ...
    def transaction(self) -> Any: ...
    def locked(self) -> str | None: ...                                         # why the tutor is off now, or None
    def system(self) -> str: ...                                                # the system prompt. Keep it still, so it caches
    def tools(self) -> list[dict[str, Any]]: ...                                # [{name, description, schema}], `show` included
    def call(self, name: str, args: dict[str, Any], thread: dict[str, Any]) -> tuple[str, bool]: ...     # text for the model, failed
    def label(self, name: str, args: dict[str, Any] | None) -> str: ...         # "Read question 14"
    def question(self, question_id: str) -> dict[str, Any] | str | None: ...    # a card for a question of the app's own, without its key, or why it cannot be one
    def answer(self, question_id: str, picked: Any) -> dict[str, Any]: ...      # {correct, key, explanation}
    def default(self) -> dict[str, str | None]: ...                             # {provider, model, effort} the person last chose


class Log:
    """One thread's events: numbered here, sent to whoever listens, saved in small batches."""

    def __init__(self, store: ChatStore, tid: str):
        self.store, self.tid, self.seq = store, tid, store.last_seq(tid)
        self.ready = threading.Condition()
        self.saving = threading.Lock()
        self.unsaved: list[tuple[int, str, dict[str, Any]]] = []
        self.recent: deque[tuple[int, dict[str, Any]]] = deque(maxlen=3000)
        self.listeners = 0

    def add(self, ev: dict[str, Any]) -> int:
        with self.ready:
            self.seq += 1
            self.unsaved.append((self.seq, now(), ev))
            self.recent.append((self.seq, ev))
            self.ready.notify_all()
            seq = self.seq
        if ev["t"] in ("user", "turn", "end", "ask", "rewind"):
            self.save()
        return seq

    def save(self) -> None:
        with self.saving:
            with self.ready:
                rows, self.unsaved = self.unsaved, []
            if not rows:
                return
            try:
                moved = self.store.put(self.tid, rows)
            except Exception:
                with self.ready:
                    self.unsaved = rows + self.unsaved                  # nothing is dropped: the next save tries again
                raise
            if moved:                                                   # another copy of the app wrote to this chat: ours go after its
                with self.ready:
                    self.seq += moved
                    self.unsaved = [(s + moved, at, ev) for s, at, ev in self.unsaved]
                    self.recent = deque(((s + moved, ev) for s, ev in self.recent), maxlen=3000)

    def after(self, seq: int) -> list[tuple[int, dict[str, Any]]]:
        with self.ready:
            if seq >= self.seq:
                return []
            if self.recent and self.recent[0][0] <= seq + 1:
                return [e for e in self.recent if e[0] > seq]
        self.save()
        return self.store.events(self.tid, seq)


class Reply:
    """One reply while it runs. Providers report here; it gives parts their ids, runs the tools, and writes events."""

    def __init__(self, chat: "Chat", tid: str):
        self.chat, self.tid, self.id = chat, tid, new_id("r")
        self.stopping, self.answered = threading.Event(), threading.Event()
        self.log = chat.log(tid)
        self.lock = threading.RLock()
        self.n = 0
        self.open: tuple[str, str] | None = None                # (think | text, part id) being written
        self.buffer, self.buffered_at, self.think_at = "", 0.0, 0.0
        self.calls: dict[str, dict[str, Any]] = {}
        self.announced = threading.Condition()
        self.wrote = False
        self.ask_id: str | None = None
        self.pick: Any = None

    def emit(self, ev: dict[str, Any]) -> None:
        self.log.add(ev)

    def part(self) -> str:
        self.n += 1
        return f"{self.id}.{self.n}"

    # ---- text and reasoning ----
    def _write(self, kind: str, delta: str) -> None:
        with self.lock:
            if self.stopping.is_set():
                return
            if not self.open or self.open[0] != kind:
                self.settle()
                self.open = (kind, self.part())
                if kind == "think":
                    self.think_at = time.monotonic()
                    self.emit({"t": "think", "id": self.open[1]})
            self.wrote = True
            self.buffer += delta
            if time.monotonic() - self.buffered_at > 0.05:
                self.flush()

    def flush(self) -> None:
        with self.lock:
            if self.buffer and self.open:
                self.emit({"t": self.open[0], "id": self.open[1], "delta": self.buffer})
                self.buffer, self.buffered_at = "", time.monotonic()

    def settle(self) -> None:
        """Close the part being written: something else begins."""
        with self.lock:
            self.flush()
            if self.open and self.open[0] == "think":
                self.emit({"t": "think", "id": self.open[1], "done": True, "ms": round((time.monotonic() - self.think_at) * 1000)})
            self.open = None

    def think(self, delta: str = "") -> None:
        self._write("think", delta)

    def text(self, delta: str) -> None:
        if delta:
            self._write("text", delta)

    def title(self, text: str) -> None:
        self.chat.auto_title(self.tid, text)

    # ---- tools ----
    def tool_start(self, call_id: str, name: str, args: Any = None) -> None:
        with self.lock:
            c = self.calls.get(call_id)
            if c and (c["done"] or args is None):
                return
            self.settle()
            if not c:
                c = self.calls[call_id] = {"id": self.part(), "name": name, "done": False, "taken": False, "at": time.monotonic()}
            self.wrote = True
            ev = {"t": "tool", "id": c["id"], "name": name, "label": self.chat.label(name, args), "state": "running"}
            if args is not None:
                ev["input"] = no_key(name, args)
            self.emit(ev)
        with self.announced:
            self.announced.notify_all()

    def tool_end(self, call_id: str, failed: bool, output: str = "") -> None:
        """Only for a call that never reached us, such as a tool that does not exist."""
        with self.lock:
            c = self.calls.get(call_id)
            if c and not c["done"] and not c["taken"]:
                c["done"] = True
                self.emit({"t": "tool", "id": c["id"], "name": c["name"], "label": self.chat.label(c["name"], None), "state": "failed" if failed else "ok", **({"output": output} if output else {})})

    def _claim(self, name: str, call_id: str | None) -> dict[str, Any]:
        """The row the page already shows for this call. The call can get here just before the provider's stream announces it."""
        def free() -> dict[str, Any] | None:
            if call_id in self.calls:
                return self.calls[call_id]                                                          # type: ignore[index]
            return next((c for c in self.calls.values() if c["name"] == name and not c["taken"] and not c["done"]), None)

        with self.announced:
            self.announced.wait_for(lambda: free() is not None or self.stopping.is_set(), 1.0)
        with self.lock:
            c = free()
        if not c:
            self.tool_start(call_id or new_id("k"), name, {})
            c = list(self.calls.values())[-1]
        c["taken"] = True
        return c

    def call(self, name: str, args: dict[str, Any], call_id: str | None = None) -> tuple[str, bool]:
        c = self._claim(name, call_id)
        began = time.monotonic()
        show = None
        locked = self.chat.host.locked()
        if self.stopping.is_set() or locked:
            text, failed = locked or "The student stopped this reply.", True
        else:
            try:
                if name == "show":
                    text, failed, show = self.chat.prepare_figure(args)
                elif name == "read" and str(args.get("id", "")).startswith("skill:"):
                    text, failed = self.chat.read_skill(self.tid, args["id"])
                elif name == "read" and self.chat.store.row(str(args.get("id", ""))):
                    text, failed = transcript(self.chat._past(args["id"], None), "A past chat:"), False
                else:
                    text, failed = self.chat.host.call(name, args, self.chat.row(self.tid))
            except Exception as e:                                                                  # a broken tool must not end the reply
                text, failed = " ".join(x for x in (getattr(e, "message", None) or f"That did not work: {e}", getattr(e, "fix", None)) if x), True
        if len(text) > OUTPUT:
            text = text[:OUTPUT] + f"\n[cut here: {len(text) - OUTPUT} more characters]"
        with self.lock:
            self.settle()
            c["done"] = True
            self.emit({"t": "tool", "id": c["id"], "name": name, "label": self.chat.label(name, args), "input": no_key(name, args), "output": text,
                       "state": "failed" if failed else "ok", "ms": round((time.monotonic() - began) * 1000)})
            if show and not failed:
                pid = self.part()
                spec, title = show
                self.emit({"t": "show", "id": pid, "spec": self.chat.keep_key(self.tid, pid, spec, title), **({"title": title} if title else {})})
        return text, failed


class Chat:
    def __init__(self, host: Host, providers: list[Provider]):
        self.host = host
        self.store = ChatStore(host.connect, host.transaction)
        self.providers = {p.id: p for p in providers}
        self.files = host.folder / "files"
        self.files.mkdir(parents=True, exist_ok=True)
        self.logs: dict[str, Log] = {}
        self.running: dict[str, Reply] = {}
        self.waiting: dict[str, deque[dict[str, Any]]] = {}
        self.lock = threading.RLock()
        self.changed = threading.Condition()
        self.version = 0
        self.closed = threading.Event()
        self._status: list[dict[str, Any]] = []
        self._status_at = 0.0
        self._status_lock = threading.Lock()
        self._saving_status = threading.Lock()                                  # held only to write the file. A check can take many seconds, and closing does not wait for that
        for tid in self.store.open_turns():                                     # the app was quit in the middle of a reply
            self.log(tid).add({"t": "end", "why": "error", "error": {"message": "This reply was cut off when the app closed.", "fix": "Retry it."}})
            self.store.set(tid, status="error")
        threading.Thread(target=self._tick, daemon=True, name="chat-tick").start()

    def _tick(self) -> None:
        n = 0
        while not self.closed.wait(0.05 if self.running else 0.4):
            n += 1
            for r in list(self.running.values()):
                r.flush()
            if n % 8 == 0:
                for log in list(self.logs.values()):
                    if log.unsaved:
                        try:
                            log.save()
                        except Exception as e:                          # a busy or full disk. This thread serves every chat, so it goes on
                            print(f"Chat not saved yet: {e}", file=sys.stderr)
            if n % 40 == 0 and self.running and self.host.locked():
                for tid in list(self.running):
                    self.stop(tid)
            if n % 100 == 0:
                for p in self.providers.values():
                    p.rest(REST_AFTER)

    def close(self) -> None:
        for tid in list(self.running):
            self.stop(tid)
        with self._saving_status:                                               # a check still running saves nothing from here on: the folder may be gone
            self.closed.set()
        for p in self.providers.values():
            p.close()
        for log in self.logs.values():
            log.save()

    # ---- reading ----
    def log(self, tid: str) -> Log:
        with self.lock:
            if tid not in self.logs:
                self.logs[tid] = Log(self.store, tid)
            return self.logs[tid]

    def row(self, tid: str) -> dict[str, Any]:
        r = self.store.row(tid)
        if not r:
            raise ChatError(404, "That chat is not here.", "Open another one, or start a new chat.")
        return r

    def thread(self, r: dict[str, Any]) -> dict[str, Any]:
        out = {"id": r["id"], "title": r["title"], "provider": r["provider"], "model": r["model"], "status": r["status"], "updated": r["updated_at"], "unread": bool(r["unread"]),
               "archived": bool(r["archived_at"]), "skills": json.loads(r["skills_json"]), "effort": r["effort"], "side_of": json.loads(r["side_of_json"] or "null"),
               "source": json.loads(r["source_json"] or "null")}
        if out["source"]:
            out["can_reply"] = out["can_change"] = False
        return {k: v for k, v in out.items() if v is not None}

    def threads(self) -> list[dict[str, Any]]:
        return [self.thread(r) for r in self.store.rows()]

    def open(self, tid: str) -> dict[str, Any]:
        r = self.row(tid)
        log = self.log(tid)
        log.save()
        return {"thread": self.thread(r), "events": merged(self.store.events(tid))}

    def follow(self, tid: str, after: int) -> Iterator[tuple[int | None, Any]]:
        self.row(tid)
        log = self.log(tid)
        log.listeners += 1
        try:
            yield None, None
            while not self.closed.is_set():
                got = log.after(after)
                for seq, ev in got:
                    yield seq, ev
                    after = seq
                if not got:
                    with log.ready:
                        fresh = log.ready.wait_for(lambda: log.seq > after or self.closed.is_set(), 15)
                    if not fresh:
                        yield None, None
        finally:
            log.listeners -= 1

    def watch(self) -> Iterator[tuple[int | None, Any]]:
        seen = -1
        while not self.closed.is_set():
            with self.changed:
                fresh = self.changed.wait_for(lambda: self.version != seen or self.closed.is_set(), 15)
                seen = self.version
            yield (None, self.threads()) if fresh else (None, None)

    def touch(self) -> None:
        with self.changed:
            self.version += 1
            self.changed.notify_all()

    def sent(self, tid: str, turn: str) -> dict[str, Any]:
        s = self.store.sent(tid, turn)
        if not s:
            raise ChatError(404, "What was sent for this reply was not kept.")
        return s

    # ---- providers ----
    def status(self, fresh: bool = False) -> list[dict[str, Any]]:
        saved = self.host.folder / "providers.json"
        if not self._status and saved.exists() and not fresh:
            try:
                self._status = [p for p in json.loads(saved.read_text(encoding="utf-8")) if p["id"] in self.providers]
            except (ValueError, KeyError, TypeError):
                pass
        if not fresh and any(p["installed"] and p["signed_in"] for p in self._status):      # when nobody could answer, look again: it takes two seconds, and they may have signed in
            if time.monotonic() - self._status_at > 300 or not self._status_at:
                self._status_at = time.monotonic()
                threading.Thread(target=self.status, args=(True,), daemon=True).start()
            return self._status
        with self._status_lock:
            def one(p: Provider) -> dict[str, Any]:
                try:
                    return p.status()
                except Exception as e:
                    return {"id": p.id, "name": p.name, "installed": True, "signed_in": False, "models": [], "fix": f"It did not answer: {str(e)[:120]}"}
            with ThreadPoolExecutor(len(self.providers) or 1) as pool:
                self._status = list(pool.map(one, self.providers.values()))
            self._status_at = time.monotonic()
            try:
                with self._saving_status:
                    if not self.closed.is_set():
                        saved.write_text(json.dumps(self._status), encoding="utf-8")
            except OSError:
                pass                                                            # only a head start for the next launch
        return self._status

    def usable(self) -> list[dict[str, Any]]:
        return [p for p in self.status() if p["installed"] and p["signed_in"] and p["models"]]

    # ---- threads ----
    def create(self, b: dict[str, Any]) -> dict[str, Any]:
        want = {**{k: v for k, v in self.host.default().items() if v}, **{k: b[k] for k in ("provider", "model", "effort") if b.get(k)}} if not b.get("provider") else dict(b)
        if not want.get("provider"):
            ready = self.usable()
            if not ready:
                raise ChatError(409, "No tutor is ready yet.", "Sign in to Claude Code, Codex or Antigravity, or add an API key in Settings.")
            want["provider"] = ready[0]["id"]
        if want["provider"] not in self.providers:
            raise ChatError(400, "That provider is not known here.")
        if not want.get("model"):
            st = next(p for p in self.status() if p["id"] == want["provider"])
            want["model"] = st.get("default") or ""
        r = self.store.add(want["provider"], want["model"], want.get("effort"), b.get("title"), b.get("about"), b.get("side_of"), list(b.get("skills") or []))
        self.touch()
        return self.thread(r)                                                                       # type: ignore[arg-type]

    def patch(self, tid: str, b: dict[str, Any]) -> dict[str, Any]:
        r, cols = self.row(tid), {}
        if "title" in b and str(b["title"]).strip():
            cols |= {"title": str(b["title"]).strip()[:200], "titled": 1}
        if "archived" in b:
            cols["archived_at"] = now() if b["archived"] else None
        if "unread" in b:
            cols["unread"] = int(bool(b["unread"]))
        if "skills" in b:
            cols["skills_json"] = json.dumps([str(s) for s in b["skills"] or []])
        if b.get("provider") and b["provider"] != r["provider"]:
            if b["provider"] not in self.providers:
                raise ChatError(400, "That provider is not known here.")
            cols |= {"provider": b["provider"], "session_ref": None, "effort": None}
        cols |= {k: b[k] for k in ("model", "effort") if k in b and (b[k] or k == "effort")}
        if cols:
            self.store.set(tid, **cols)
        if "title" in cols:
            self.log(tid).add({"t": "title", "text": cols["title"]})
        run = self.running.get(tid)
        if run and run.ask_id and "provider" in cols:                                               # picked another model while we were asking
            run.pick = f"{b['provider']}/{b.get('model') or ''}"
            run.answered.set()
        self.touch()
        return self.thread(self.row(tid))

    def auto_title(self, tid: str, text: str) -> None:
        if self.row(tid)["titled"] != 1 and text.strip():
            self.store.set(tid, title=text.strip()[:80], titled=2)
            self.log(tid).add({"t": "title", "text": text.strip()[:80]})
            self.touch()

    # ---- sending ----
    def guard(self) -> None:
        why = self.host.locked()
        if why:
            raise ChatError(409, why, "Finish the section first.", "timed")

    def send(self, tid: str, b: dict[str, Any]) -> dict[str, Any]:
        self.guard()
        r = self.row(tid)
        if r["source_json"]:
            raise ChatError(409, "This chat came from another app, so it is read only.", "Start a new chat about it.")
        msg = {"id": str(b.get("message_id") or new_id("m")), "text": str(b.get("text") or "").strip(), "files": [str(x) for x in b.get("attachments") or []], "screen": b.get("screen")}
        if not msg["text"] and not msg["files"]:
            raise ChatError(400, "There is nothing to send.")
        for f in msg["files"]:
            if not self.store.file(f):
                raise ChatError(400, "One of the files is no longer here.", "Attach it again.")
        with self.lock:
            q = self.waiting.setdefault(tid, deque())
            if any(m["id"] == msg["id"] for m in q) or any(ev["t"] == "user" and ev["id"] == msg["id"] for _, ev in self.log(tid).after(0)):
                return {"ok": True}                                                                  # sent twice
            q.append(msg)
            run = self.running.get(tid)
            if run and run.ask_id:                                                                  # they typed instead of answering
                run.answered.set()
            queued = bool(run)
        self._go(tid)
        return {"ok": True, "queued": queued}

    def _go(self, tid: str, again: dict[str, Any] | None = None) -> None:
        """Start working on this thread unless someone already is."""
        with self.lock:
            if tid in self.running:
                return
            self.running[tid] = Reply(self, tid)
        self.store.set(tid, status="running", updated_at=now())
        self.touch()
        threading.Thread(target=self._work, args=(tid, again), daemon=True, name=f"chat-{tid}").start()

    def _work(self, tid: str, again: dict[str, Any] | None) -> None:
        why = "done"
        while True:
            msg = again
            again = None
            with self.lock:
                if msg is None:
                    q = self.waiting.get(tid)
                    if not q:
                        self.store.set(tid, status="error" if why == "error" else "idle", updated_at=now(), **({} if self.log(tid).listeners else {"unread": 1}))
                        del self.running[tid]
                        break
                    msg = q.popleft()
                if self.running[tid].wrote or self.running[tid].stopping.is_set():
                    self.running[tid] = Reply(self, tid)
            try:
                why = self._reply(tid, msg)
            except Exception as e:                                                                  # never leave a reply open
                import traceback
                traceback.print_exc()
                self.running[tid].settle()
                self.log(tid).add({"t": "end", "why": "error", "error": {"message": "Something went wrong here.", "fix": f"Retry. ({type(e).__name__})"}})
                why = "error"
        self.touch()

    def _reply(self, tid: str, msg: dict[str, Any]) -> str:
        log, r = self.log(tid), self.row(tid)
        if not msg.get("again"):
            shown = [{"id": f["id"], "name": f["name"], "type": f["type"], "size": f["size"], "url": f"/api/chat/attachments/{f['id']}"} for f in map(self.store.file, msg["files"]) if f]
            log.add({"t": "user", "id": msg["id"], "text": msg["text"], "at": now(), **({"attachments": shown} if shown else {})})
        if not r["titled"]:
            self.auto_title(tid, make_title(msg["text"]) or (self.store.file(msg["files"][0]) or {}).get("name", "New chat") if msg["files"] or msg["text"] else "New chat")
        extra = self._news(tid, r, msg)
        rebuilt = False
        while True:
            run, r = self.running[tid], self.row(tid)
            provider = self.providers.get(r["provider"])
            log.add({"t": "turn", "id": run.id, "thread": tid, "provider": r["provider"], "model": r["model"], "at": now()})
            try:
                if not provider:
                    raise ProviderError("The provider this chat used is not here any more.", "Pick another model.")
                kind, _, ref = (r["session_ref"] or "").partition(":")
                ask = self._ask(tid, r, msg, extra, ref if kind == r["provider"] and ref and not rebuilt else None)
                self.store.put_sent(tid, run.id, sent(ask, provider.name))
                done = provider.run(ask, run)
            except (ProviderError, intake.IntakeError) as e:
                run.settle()
                kind = getattr(e, "kind", "other")
                if run.stopping.is_set():
                    done = Done("stopped")
                elif kind == "lost" and not rebuilt and not run.wrote:                              # their copy is gone: tell the chat again from ours
                    rebuilt = True
                    log.add({"t": "rewind", "id": run.id})
                    self.store.set(tid, session_ref=None)
                    self.running[tid] = Reply(self, tid)
                    continue
                else:
                    if kind in ("limit", "signin") and self._offer(tid, run, e):                    # type: ignore[arg-type]
                        log.add({"t": "rewind", "id": run.id})
                        self.running[tid] = Reply(self, tid)
                        continue
                    self.store.set(tid, session_ref=None if kind in ("lost", "size") else r["session_ref"])
                    log.add({"t": "end", "why": "error", "error": {"message": e.message, **({"fix": e.fix} if e.fix else {})}})
                    return "error"
            run.settle()
            if done.ref:
                self.store.set(tid, session_ref=f"{r['provider']}:{done.ref}")
            if done.usage:
                log.add({"t": "usage", **{k: v for k, v in done.usage.items() if v or k != "window"}})
            s = self.store.sent(tid, run.id) or {}
            self.store.put_sent(tid, run.id, s | {"command": done.command} | ({"prompt": done.usage["prompt"], "cached": done.usage["cached"]} if done.usage else {}))
            log.add({"t": "end", "why": "stopped" if run.stopping.is_set() or done.why == "stopped" else "done"})
            return done.why

    def _offer(self, tid: str, run: Reply, e: ProviderError) -> bool:
        """Out of usage or signed out: offer the others. True when one was picked."""
        now_with = self.row(tid)["provider"]
        others = [p for p in self.usable() if p["id"] != now_with]
        if not others:
            return False
        run.ask_id = run.part()
        run.emit({"t": "ask", "id": run.ask_id, "kind": "question", "title": e.message, "detail": "Carry on here with another one? It gets this chat so far.", "free": False,
                  "options": [{"id": f"{p['id']}/{p.get('default') or p['models'][0]['id']}", "label": p["name"]} for p in others] + [{"id": "no", "label": "Not now"}]})
        self.store.set(tid, status="needs-you")
        self.touch()
        while not run.answered.wait(1) and not run.stopping.is_set() and not self.closed.is_set():
            pass
        pick, run.ask_id = run.pick, None
        self.store.set(tid, status="running")
        self.touch()
        if not pick or pick == "no" or run.stopping.is_set():
            return False
        provider, _, model = str(pick).partition("/")
        if self.row(tid)["provider"] != provider:
            self.patch(tid, {"provider": provider, "model": model})
        return True

    def _news(self, tid: str, r: dict[str, Any], msg: dict[str, Any]) -> dict[str, Any]:
        """What changed since the last message, for the lines under the person's words."""
        cards = []
        for c in self.store.untold(tid):
            q = c["spec"].get("question") or {}
            picked = json.loads(c["picked_json"])
            verdict = "" if c["correct"] is None else ", right" if c["correct"] else ", wrong"
            cards.append(f"{(q.get('stem') or c['spec'].get('question_id') or '')[:60]!r}: picked {picked if isinstance(picked, str) else ', '.join(picked)}{verdict}")
        return {"cards": cards}

    def _ask(self, tid: str, r: dict[str, Any], msg: dict[str, Any], extra: dict[str, Any], ref: str | None) -> Ask:
        past = [] if ref else self._past(tid, msg["id"])
        side = json.loads(r["side_of_json"] or "null")
        lines = [msg["text"] or "See the file."]
        screen = msg.get("screen") or None
        under = []
        if screen and (screen != r["last_screen"] or not ref):
            under.append(f"[On screen: {str(screen)[:300]}]")
        if msg.get("screen") is not None:
            self.store.set(tid, last_screen=screen)
        if r["about_json"] and not ref:
            about = json.loads(r["about_json"])
            under.append(f"[This chat is about: {', '.join(f'{k} {v}' for k, v in about.items()) if isinstance(about, dict) else about}]"[:300])
        if extra["cards"]:
            under.append(f"[Your question cards they answered: {'; '.join(extra['cards'])}]")
        on, told = json.loads(r["skills_json"]), json.loads(r["skills_sent_json"]) if ref else []
        for s in on:
            if s not in told and (text := skills.read(s)):
                under.append(f"[They turned on their skill {s!r} for this chat. Follow it where it fits:\n{text}\n]")
        under += [f"[Their skill {s!r} is off now.]" for s in told if s not in on]
        if on != told:
            self.store.set(tid, skills_sent_json=json.dumps(on))
        lines += ["\n".join(under)] if under else []
        history = transcript(past)
        if side and not ref:
            quote = f'\nThey ask about this part: "{side["quote"][:2000]}"' if side.get("quote") else ""
            src = self._past(side["thread"], None, side.get("message_id")) if self.store.row(side["thread"]) else []
            history = (transcript(src, "A side question about another chat. That chat so far:") + quote + ("\n\n" + history if history else "")).strip()
        return Ask(thread=tid, model=r["model"], effort=r["effort"], system=self.host.system(), tools=self.host.tools(), ref=ref, history=history, text="\n\n".join(lines),
                   files=[f for f in map(self._file, msg["files"], [r["provider"]] * len(msg["files"])) if f], title=self.row(tid)["title"], past=past or self._past(tid, msg["id"]))

    def _file(self, fid: str, provider: str) -> File | None:
        f = self.store.file(fid)
        if not f or not Path(f["path"]).exists():
            return None
        out = File(f["name"], f["type"], Path(f["path"]))
        if f["type"] in intake.IMAGES or (f["type"] == "application/pdf" and provider not in ("codex",)):
            return out
        out.text = intake.text_of(out.path, f["type"])
        if out.text is None:
            raise intake.IntakeError(f"{self.providers[provider].name} cannot read {f['name']} here.", "Pick a Claude or Antigravity model for this chat, or attach a picture of the page.")
        if len(out.text) > intake.MAX_TEXT:
            out.text = out.text[:intake.MAX_TEXT] + f"\n[cut here: the file has {len(out.text):,} characters and this is the first {intake.MAX_TEXT:,}]"
        return out

    def _past(self, tid: str, before: str | None, through: str | None = None) -> list[dict[str, Any]]:
        """The chat as plain messages, up to one message or through another."""
        self.log(tid).save()
        out: list[dict[str, Any]] = []
        for _, ev in self.store.events(tid):
            t = ev["t"]
            if t == "user":
                if ev["id"] == before:
                    break
                out.append({"id": ev["id"], "role": "user", "text": ev["text"], "files": [a["id"] for a in ev.get("attachments") or []], "names": [a["name"] for a in ev.get("attachments") or []]})
            elif t == "turn":
                out.append({"id": ev["id"], "role": "assistant", "text": "", "last": ""})
            elif t == "rewind":
                i = next((i for i, m in enumerate(out) if m["id"] == ev["id"]), None)
                out = out if i is None else out[:i]
            elif out and out[-1]["role"] == "assistant":
                m = out[-1]
                if t == "text":
                    m["text"] += ("\n\n" if m["text"] and m["last"] != ev["id"] else "") + ev["delta"]
                    m["last"] = ev["id"]
                elif t == "show" and m["last"] != ev["id"]:
                    card = self.store.card(tid, ev["id"])
                    what = json.dumps(card["spec"], ensure_ascii=False)[:1500] if card else f"{ev['spec'].get('kind')} {ev.get('title') or ''}".strip()
                    m["text"] += f"\n\n[you showed: {what}]"
                    m["last"] = ev["id"]
        if through:
            i = next((i for i, m in enumerate(out) if m["id"] == through), len(out) - 1)
            out = out[:i + 1]
        return [m for m in out if m["text"] or m.get("files")]

    # ---- stop, retry, edit, answer ----
    def stop(self, tid: str) -> dict[str, Any]:
        self.row(tid)
        run = self.running.get(tid)
        if run and not run.stopping.is_set():
            run.settle()
            run.stopping.set()
            run.answered.set()
            p = self.providers.get(self.row(tid)["provider"])
            if p:
                p.stop(tid)

                def insist() -> None:                                                               # it did not listen: end the process
                    if self.running.get(tid) is run:
                        p.forget(tid)
                threading.Timer(6, insist).start()
        return {"ok": True}

    def _last_user(self, tid: str) -> dict[str, Any] | None:
        return next((m for m in reversed(self._past(tid, None)) if m["role"] == "user"), None)

    def retry(self, tid: str) -> dict[str, Any]:
        self.guard()
        if tid in self.running:
            raise ChatError(409, "A reply is still being written.", "Stop it first.")
        user = self._last_user(tid)
        if not user:
            raise ChatError(409, "There is nothing to retry yet.")
        turns = [ev["id"] for _, ev in self.store.events(tid) if ev["t"] == "turn"]
        self._drop_session(tid)
        self.log(tid).add({"t": "rewind", "id": turns[-1]} if turns else {"t": "title", "text": self.row(tid)["title"]})
        self._go(tid, {"id": user["id"], "text": user["text"], "files": user["files"], "screen": self.row(tid)["last_screen"], "again": True})
        return {"ok": True}

    def _drop_session(self, tid: str) -> None:
        """What the provider remembers no longer matches the chat. The next message tells it the chat again."""
        p = self.providers.get(self.row(tid)["provider"])
        if p:
            p.forget(tid)
        self.store.set(tid, session_ref=None, skills_sent_json="[]")

    def edit(self, tid: str, message_id: str, text: str, fork: bool = False) -> dict[str, Any]:
        self.guard()
        r, past = self.row(tid), self._past(tid, None)
        old = next((m for m in past if m["id"] == message_id and m["role"] == "user"), None)
        if not old:
            raise ChatError(404, "That message is not here any more.")
        if not str(text or "").strip():
            raise ChatError(400, "There is nothing to send.")
        msg = {"id": new_id("m"), "text": text.strip(), "files": old["files"], "screen": r["last_screen"]}
        if fork:
            new = self.store.add(r["provider"], r["model"], r["effort"], None, json.loads(r["about_json"] or "null"), json.loads(r["side_of_json"] or "null"), json.loads(r["skills_json"]))
            nid, keep = new["id"], []                                                               # type: ignore[index]
            for seq, ev in self.store.events(tid):
                if ev["t"] == "user" and ev["id"] == message_id:
                    break
                keep.append((seq, now(), ev))
            self.store.put(nid, keep)
            for _, _, ev in keep:
                card = self.store.card(tid, ev["id"]) if ev["t"] == "show" else None
                if card:
                    self.store.put_card(nid, ev["id"], card["spec"], card["title"])
            with self.lock:
                self.waiting.setdefault(nid, deque()).append(msg)
            self._go(nid)
            return {"thread": nid}
        if tid in self.running:
            raise ChatError(409, "A reply is still being written.", "Stop it first.")
        self._drop_session(tid)
        self.log(tid).add({"t": "rewind", "id": message_id})
        with self.lock:
            self.waiting.setdefault(tid, deque()).append(msg)
        self._go(tid)
        return {"ok": True}

    def answer(self, tid: str, ask_id: str, value: Any) -> dict[str, Any]:
        """An ask, or a question card (its show id)."""
        run = self.running.get(tid)
        if run and run.ask_id == ask_id:
            run.emit({"t": "answered", "id": ask_id, "value": value})
            run.pick = value
            run.answered.set()
            return {"ok": True}
        card = self.store.card(tid, ask_id)
        if not card:
            raise ChatError(409, "That question is closed.", "Send a message instead.")
        self.guard()
        spec, q = card["spec"], dict(card["spec"].get("question") or {})
        if spec.get("question_id"):
            res = self.host.answer(spec["question_id"], value)
            correct, key, why = res.get("correct"), res.get("key"), res.get("explanation")
        else:
            key, why = q["key"], q.get("explanation")
            correct = sorted([value] if isinstance(value, str) else value) == sorted([key] if isinstance(key, str) else key)
        if self.store.answer_card(tid, ask_id, value, correct):
            q |= {"key": key, "picked": value, **({"explanation": why} if why else {})}
            self.log(tid).add({"t": "show", "id": ask_id, "spec": spec | {"question": q}, **({"title": card["title"]} if card["title"] else {})})
            self.log(tid).save()
        return {"ok": True, "correct": correct}

    # ---- the show tool ----
    def label(self, name: str, args: dict[str, Any] | None) -> str:
        if name == "show":
            spec = (args or {}).get("spec") or args or {}
            kind = spec.get("kind") if isinstance(spec, dict) else None
            if isinstance(spec, dict) and set(spec) == {"kind"}:
                return f"Look up how to draw a {kind}"
            return "Question card" if kind == "question" else f"Drawing: {(args or {})['title']}" if (args or {}).get("title") else "Drawing"
        if name == "read" and str((args or {}).get("id", "")).startswith("skill:"):
            return f"Read your skill {args['id'][6:]}"                                             # type: ignore[index]
        return self.host.label(name, args)

    def prepare_figure(self, args: dict[str, Any]) -> tuple[str, bool, Any]:
        spec, title = args.get("spec"), args.get("title")
        if isinstance(spec, str):                                                                   # some models send it as text
            try:
                spec = json.loads(spec)
            except ValueError:
                return "spec must be a JSON object.", True, None
        if spec is None and "kind" in args:
            spec = {k: v for k, v in args.items() if k != "title"}
        if isinstance(spec, dict) and set(spec) == {"kind"} and spec["kind"] in figures.SHAPES:       # asking how
            return f"{spec['kind']}: {figures.SHAPES[spec['kind']]}", False, None
        wrong = figures.check(spec)
        if wrong:
            shape = figures.SHAPES.get(spec.get("kind", "")) if isinstance(spec, dict) else None
            return f"Not drawn. {wrong} Correct it and call show again." + (f" Shape of {spec['kind']}: {shape}" if shape else ""), True, None
        if spec["kind"] != "question":
            return "Drawn. They can see it.", False, (spec, title)
        if spec.get("question_id"):
            q = self.host.question(spec["question_id"])
            if not q:
                return "There is no question with that id. Find one with search.", True, None
            if isinstance(q, str):
                return q, True, None
            spec = {"kind": "question", "question_id": spec["question_id"], "question": q}
        said = "" if spec.get("question_id") else " It is practice only: their answer is not counted in their record."
        return f"Shown. They have not answered yet; you will be told what they pick. Do not give the answer away.{said}", False, (spec, title)

    def keep_key(self, tid: str, show_id: str, spec: dict[str, Any], title: str | None) -> dict[str, Any]:
        """The spec for the page. A question's key and explanation stay here until it is answered."""
        if spec["kind"] != "question":
            return spec
        self.store.put_card(tid, show_id, spec, title)
        return spec | {"question": {k: v for k, v in (spec.get("question") or {}).items() if k not in ("key", "explanation")} | {"id": show_id}}

    # ---- files and skills ----
    def attach(self, data: bytes, name: str) -> dict[str, Any]:
        name = re.sub(r"[\x00-\x1f/\\]", " ", name).strip()[:150] or "file"
        try:
            data, kind = intake.accept(data, name)
        except intake.IntakeError as e:
            raise ChatError(415, e.message, e.fix) from None
        fid = new_id("f")
        path = self.files / f"{fid}{mimetypes.guess_extension(kind) or '.bin'}"
        path.write_bytes(data)
        self.store.add_file(fid, name, kind, len(data), str(path))
        return {"id": fid, "name": name, "type": kind, "size": len(data), "url": f"/api/chat/attachments/{fid}"}

    def attachment(self, fid: str) -> dict[str, Any]:
        f = self.store.file(fid)
        if not f or not Path(f["path"]).exists():
            raise ChatError(404, "That file is no longer here.")
        return f

    def skills(self) -> list[dict[str, Any]]:
        return skills.listing()

    def read_skill(self, tid: str, ref: str) -> tuple[str, bool]:
        sid, _, file = ref[6:].partition("/")
        if sid not in json.loads(self.row(tid)["skills_json"]):
            return "That skill is not on for this chat.", True
        text = skills.read(sid, file or None)
        return (text, False) if text is not None else ("That file is not in the skill.", True)


def transcript(past: list[dict[str, Any]], head: str = "This chat so far, from another session:") -> str:
    if not past:
        return ""
    lines = [("Student: " if m["role"] == "user" else "You: ") + m["text"] + "".join(f" [attached {n}]" for n in m.get("names") or []) for m in past]
    text, cut = "\n\n".join(lines), ""
    if len(text) > HISTORY:
        text, cut = text[-HISTORY:], "[earlier messages left out]\n"
    return f"<chat_so_far>\n{head}\n{cut}{text}\n</chat_so_far>"


def make_title(text: str) -> str:
    """The first line of what they wrote, cut at a word."""
    s = re.sub(r"\s+", " ", re.split(r"\n|(?<=[.?!])\s", text.strip(), maxsplit=1)[0]).strip(" .")
    if len(s) <= 48:
        return s
    return s[:48].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def sent(ask: Ask, provider: str) -> dict[str, Any]:
    parts = [{"name": "System prompt", "text": ask.system}, {"name": f"Tools ({len(ask.tools)})", "text": json.dumps(ask.tools, indent=1, ensure_ascii=False)}]
    if ask.history:
        parts.append({"name": "The chat so far", "text": ask.history})
    elif ask.past:
        parts.append({"name": "The chat so far", "text": f"{provider} keeps the {len(ask.past)} earlier messages itself. They are not sent again from here."})
    for f in ask.files:
        parts.append({"name": f"File: {f.name}", "text": f.text if f.text is not None else f"{f.type}, {f.path.stat().st_size:,} bytes, sent as is"})
    return {"parts": [*parts, {"name": "Message", "text": ask.text}]}
