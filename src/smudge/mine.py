"""The student's own changes to the app: a line of what it does, some CSS, some script. Asked for in the chat, tried, then kept or undone.

They live beside the records in `mine/`, never in the app's own files, so an update keeps them and taking them away puts the app back.
Nothing here runs until the student presses Try it. The page's rules (server.CSP) let a script talk only to this app."""
from __future__ import annotations

import json
import re
import secrets
from pathlib import Path
from typing import Any

from smudge.api.http import ApiError
from smudge.store import Store, now_utc_iso

STATES = ("draft", "trying", "kept", "undone")
MOST = 60_000                    # characters of CSS or script in one change
# A script may read and draw. Saving, answering and deleting stay with the app's own buttons
BARRED = re.compile(r"\b(?:eval|Function|WebSocket|EventSource|importScripts|sendBeacon)\s*\(|\bimport\s*\(|document\.cookie|XMLHttpRequest|(?:window|globalThis|self|top|parent)\s*(?:\.\s*fetch|\[)", re.I)

READ_ONLY = "const readOnly = (u, o) => (o && o.method && o.method.toUpperCase() !== 'GET' ? Promise.reject(new Error('A change can only read.')) : window.fetch(u));\n"


def _dir(store: Store) -> Path:
    return Path(store.data_dir) / "mine"


def every(store: Store) -> list[dict[str, Any]]:
    out = []
    for f in sorted(_dir(store).glob("*.json")) if _dir(store).is_dir() else []:
        try:
            v = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(v, dict) and v.get("state") in STATES:
            out.append(v)
    return sorted(out, key=lambda v: v["at"])


def one(store: Store, cid: str) -> dict[str, Any]:
    if not (v := next((v for v in every(store) if v["id"] == cid), None)):
        raise ApiError(404, "That change is not here any more.")
    return v


def _write(store: Store, v: dict[str, Any]) -> dict[str, Any]:
    d = _dir(store)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f".{v['id']}.tmp"
    tmp.write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(d / f"{v['id']}.json")
    return v


def draft(store: Store, say: str, css: str = "", js: str = "", replaces: str | None = None) -> dict[str, Any]:
    say, css, js = str(say or "").strip()[:300], str(css or ""), str(js or "")
    if not say:
        raise ApiError(400, "Say in one line what the change does.")
    if not css.strip() and not js.strip():
        raise ApiError(400, "A change needs css or js.")
    if max(len(css), len(js)) > MOST:
        raise ApiError(400, f"Keep a change under {MOST:,} characters.")
    if m := BARRED.search(js):
        raise ApiError(400, f"A change can't use {m[0].strip('( ')}.", "Use fetch with GET on this app's own /api addresses.")
    if replaces:
        one(store, replaces)
    return _write(store, {"id": "c" + secrets.token_hex(6), "say": say, "css": css, "js": js, "replaces": replaces, "state": "draft", "at": now_utc_iso()})


def move(store: Store, cid: str, to: str) -> dict[str, Any]:
    """try, keep or undo. One change is tried at a time. Keeping one that replaces another undoes the other."""
    v = one(store, cid)
    if to not in ("trying", "kept", "undone"):
        raise ApiError(400, "Try it, keep it or undo it.")
    if to == "kept" and v["state"] not in ("trying", "undone"):
        raise ApiError(409, "Try it first.")
    if to == "trying":
        for o in every(store):
            if o["state"] == "trying" and o["id"] != cid:
                _write(store, o | {"state": "undone"})
    if to == "kept" and v["replaces"] and (o := next((o for o in every(store) if o["id"] == v["replaces"]), None)):
        _write(store, o | {"state": "undone"})
    return _write(store, v | {"state": to})


def live(store: Store) -> list[dict[str, Any]]:
    """What the page wears now: everything kept, and the one being tried in place of what it replaces."""
    all_ = every(store)
    out = {v["replaces"] for v in all_ if v["state"] == "trying"}
    return [v for v in all_ if v["state"] in ("kept", "trying") and v["id"] not in out]


def css(store: Store) -> str:
    return "\n".join(f"/* {v['id']} */\n{v['css']}" for v in live(store) if v["css"].strip())


def js(store: Store, cid: str) -> str:
    """One change's script, on its own, so one that cannot even be read does not stop the others. The page hears about a failure and offers to undo it."""
    v = next((v for v in live(store) if v["id"] == cid), None)
    if not v or not v["js"].strip():
        return ""
    return "{ " + READ_ONLY + f"try {{ ((fetch) => {{\n{v['js']}\n}})(readOnly); }} catch (e) {{ window.dispatchEvent(new CustomEvent('mine-failed', {{ detail: {json.dumps(v['id'])} }})); }} }}"


SEEN: dict[str, dict[str, str]] = {}          # the pages they opened since the app started, as outlines, by record


def saw(store: Store, path: str, outline: str) -> None:
    SEEN.setdefault(str(store.data_dir), {})[path[:80]] = outline[:5000]


def seen(store: Store) -> dict[str, str]:
    return dict(list(SEEN.get(str(store.data_dir), {}).items())[-4:])


# What the tutor is told before it writes a change: where things are, so a change uses the app's own numbers and look
MAP = """Call change again with css and/or js. What the page is made of:
Pages: / (Today), /practice, /practice/TOPIC, /review, /progress, /words, /sources, /settings, /about, /set/ID (answering). It is one page: links do not reload it, and it redraws itself. So put a change back when it is missing (MutationObserver on document.body), give what you add an id, check location.pathname, and remove it on other pages.
Layout: .sidebar, main#main, h1 in main. `open` holds an outline of the pages they have opened, with the words on them: match the words they use to it, and take your selectors from there, never from a guess. The top of a page is just after the block that holds its h1 (h1.parentElement), so what you add lines up with the rest; never the first child of main.
Their numbers, by fetch(url).then(r => r.json()), GET only, never made up or asked for again: /api/state {days_left, profile:{exam,test_date,goal,hours}, exam:{name,types:[{id,name}]}}, /api/today {main:{title,why}, more:[...], week:{answered,right,days:[{date,answered}]}} where days is the last seven only, so a longer run reads "7 or more", /api/progress {answered (in all), recent:{days,answered}, misses_a_test:{mid,low,high}, topics:[{scope,name,section,answered,right,accuracy,open_misses}], weeks:[{start,answered,right}]}, /api/practice {cards:{total,due,new}, costs:[{scope,name,misses}]}, /api/review?state=due. A figure they do not hold is not known: say so to the student, do not guess it.
Look: use the app's own variables, never fixed colors: --paper --paper-raised --ink --ink-secondary --ink-muted --divider --hairline --accent --on-accent --accent-wash --missed --right --t-display --t-title --t-body --t-small --t-figure --radius-control. Flat, thin blue rules, no gradients or emoji. Fit a 390 px phone.
localStorage may hold a small preference. Nothing here may answer, save, delete, show an answer early, or call another site.
"""
