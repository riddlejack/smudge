"""The first minutes from inside another app: pick the test in the chat, and open the app's page without a terminal.

Someone who installs only the plugin has no app running and no page to pick a test on. Without this they are stuck at "No test is chosen yet".
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any
from urllib.request import urlopen

from smudge import brand
from smudge.api.http import ApiError
from smudge.store import now_utc_iso

APP_ENV = f"{brand.SLUG.upper()}_APP"           # set by run.py: the folder the plugin or the app itself was started from


def _names(rows: list[dict[str, Any]]) -> str:
    """The ones we have questions for come first, since only those can be practised right away."""
    some, none = [r for r in rows if r["questions"]], [r for r in rows if not r["questions"]]
    said = ["With questions: " + ", ".join(f"{r['name']} [{r['id']}]" for r in some) + "."] if some else []
    return " ".join(said + (["Outline only, no questions of ours yet: " + ", ".join(f"{r['name']} [{r['id']}]" for r in none) + "."] if none else []))


def find(store: Any, said: Any) -> dict[str, Any]:
    """'LSAT', 'series 7' or 'cpa-far' -> its row. More than one match is a question back, never a guess."""
    from smudge.api.exams import rows
    all_, t = rows(store), _plain(said)
    if not t:
        raise ApiError(400, "No test is chosen yet.", f"Ask which test they are taking, then call start with it. {_names(all_)}")

    def words(r: dict[str, Any]) -> list[str]:
        return [_plain(x) for x in (r["id"], r["name"], r["full_name"], *(r["aliases"] or []))]
    hits = [r for r in all_ if t in words(r)[:3]] or [r for r in all_ if t in words(r)] or [r for r in all_ if any(f" {t} " in f" {w} " for w in words(r))]
    if len(hits) == 1:
        return hits[0]
    if hits:
        raise ApiError(400, f"{said} is more than one test here.", f"Ask which. {_names(hits)}")
    raise ApiError(404, f"There is no test called {said}.", _names(all_))


def _plain(x: Any) -> str:
    return " ".join(str(x or "").lower().replace("-", " ").split())


def choose(store: Any, exam: Any, test_date: Any = None) -> str:
    """Set the first test. A record that has one is never changed from a chat."""
    from smudge.cli import local_zone
    now = store.get_profile()
    if now and (now.get("onboarded_at") or now.get("is_sample")):
        name = store.active_exam().name
        return f"The test here is the {name}." if not exam or find(store, exam)["id"] == now["exam_id"] else f"The test here is the {name}. To change it, they open the app and pick another in Settings."
    pack = find(store, exam)
    try:
        day = date.fromisoformat(str(test_date)).isoformat() if test_date else None
    except ValueError:
        raise ApiError(400, "That date is not readable.", "Send it as 2027-02-12, or leave it out.") from None
    store.set_profile(pack["id"], test_date=day, tz_name=local_zone())
    with store.connect() as con:
        con.execute("UPDATE profile SET stage = 'starting', onboarded_at = ?", (now_utc_iso(),))
    first = "Call show for a first question." if pack["questions"] else "We have no questions of our own for it yet, only its outline. They can log answers from elsewhere, or have their AI write some in the app."
    return f"The {pack['name']} is set{f', for {day}' if day else ', with no test date yet'}. {first}"


def _answers(folder: Path) -> str | None:
    try:
        url = json.loads((folder / "running.json").read_text(encoding="utf-8"))["url"]
        with urlopen(url + "api/health", timeout=2) as r:
            return url if r.status == 200 else None
    except (OSError, ValueError, KeyError):
        return None


def page(store: Any, wait: float = 30) -> str:
    """Open the app's page, starting the app first when it is not running. It outlives the chat that asked for it."""
    lib = next((p for p in (Path(os.environ.get(APP_ENV) or "."), Path(__file__).resolve().parents[2]) if (p / "smudge" / "web" / "index.html").is_file()), None)
    if not lib:
        raise ApiError(409, "This copy has no page of its own.", f"Practice works here in the chat. For the page, they install the app: {brand.REPO}")
    folder = Path(store.data_dir)
    was = _answers(folder)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONHOME"} | {"PYTHONPATH": str(lib), "PYTHONDONTWRITEBYTECODE": "1"}
    apart: dict[str, Any] = {"creationflags": 0x00000208} if os.name == "nt" else {"start_new_session": True}      # detached, in its own group
    with open(folder / "app.log", "ab") as log:
        p = subprocess.Popen([sys.executable, "-m", "smudge.cli", "--data-dir", str(folder), "serve"], env=env, cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **apart)
    end = time.monotonic() + wait
    while time.monotonic() < end:
        url = _answers(folder)
        if url:
            return f"The app is open at {url}" + ("" if was else f" It keeps running after this chat, until the computer restarts. To stop it sooner, end process {p.pid}.")
        if p.poll() not in (None, 0):
            break
        time.sleep(.25)
    raise ApiError(500, "The app did not start.", f"What it said is in {folder / 'app.log'}")


def start(store: Any, a: dict[str, Any]) -> dict[str, Any]:
    said = choose(store, a.get("exam"), a.get("test_date")) if a.get("exam") or not a.get("page") else ""
    return {"text": " ".join(x for x in (said, page(store) if a.get("page") else "") if x)}
