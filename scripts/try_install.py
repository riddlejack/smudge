#!/usr/bin/env python3
"""A stranger's first minutes with the installed app: start it, practise, bring a file in, start it again, and ask from another app.

    uv tool install dist/*.whl && python scripts/try_install.py

Needs nothing from this repo but the name. It uses records of its own in a temporary folder and a free port.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import Request, urlopen

NAME = json.loads((Path(__file__).resolve().parent.parent / "src/smudge/brand.json").read_text(encoding="utf-8"))["slug"]
CSV = "Date,Topic,Result,My answer\n2026-12-01,Algebra,Wrong,B\n2026-12-01,Geometry,Right,A\n"


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(errors="replace")                                 # type: ignore[union-attr]
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONUTF8", f"{NAME.upper()}_HOME")}
    with tempfile.TemporaryDirectory(prefix="Jo Müller ", ignore_cleanup_errors=True) as d:         # a space and an accent, as in many a home folder
        home = Path(d).resolve() / "records"

        def start() -> tuple[subprocess.Popen, str]:
            at = time.monotonic()
            p = subprocess.Popen([NAME, "--data-dir", str(home), "serve", "--port", "0", "--no-open"], env=env, stdout=subprocess.PIPE, encoding="utf-8", errors="replace")
            url = re.search(r"http://127\.0\.0\.1:\d+/", p.stdout.readline())                       # type: ignore[union-attr]
            assert url, "it did not say where it is running"
            with urlopen(url[0], timeout=30) as r:
                assert b"<script" in r.read(), "the page is missing"
            print(f"started in {time.monotonic() - at:.1f} s")
            return p, url[0]

        def stop(p: subprocess.Popen) -> None:
            if os.name == "nt":                                         # what we started is a small starter there
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            p.terminate()
            p.wait(20)
            p.stdout.close()                                            # type: ignore[union-attr]

        def call(method: str, path: str, body: object = None) -> dict:
            data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
            kind = "application/octet-stream" if isinstance(body, bytes) else "application/json"
            with urlopen(Request(url + path, data, {"Content-Type": kind}, method=method), timeout=60) as r:
                return json.load(r)

        p, url = start()
        try:
            call("POST", "api/onboarding", {"exam": "gre", "stage": "own", "test_date": None, "timezone": "America/Chicago"})
            s = call("POST", "api/sets", call("GET", "api/today")["main"]["start"] | {"request": "a"})
            got = call("POST", f"api/sets/{s['id']}/answer", {"pos": 0, "given": "A", "seconds": 20, "request": "b"})
            assert got["reveal"]["key"], "no key after an answer"
            print("practised")
            draft = call("POST", "api/imports", {"name": "my log.csv", "text": CSV})
            assert call("POST", f"api/imports/{draft['id']}/save", {"mapping": draft["mapping"]})["added"] == 2, "the file did not go in"
            print("brought a file in")
            ais = {x["id"]: x for x in call("GET", "api/chat/providers")}
            print("tutor:", {k: "ready" if v["signed_in"] else "not signed in" if v["installed"] else "not on this computer" for k, v in ais.items()})
            steps = next(c["steps"] for c in call("GET", "api/connect")["clients"] if c["id"] == "chatgpt")
            line = next(x["command"] for x in steps if x.get("command"))
        finally:
            stop(p)

        p, url = start()                                                # the next day
        try:
            assert call("GET", "api/progress")["answered"] == 3, "the answers are gone"
        finally:
            stop(p)

        ask = [{"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "codex"}}},
               {"id": 2, "method": "tools/call", "params": {"name": "show", "arguments": {"topic": "geometry"}}}]
        r = subprocess.run(line if os.name == "nt" else shlex.split(line), input="".join(json.dumps({"jsonrpc": "2.0"} | m) + "\n" for m in ask),
                           env=env, cwd=d, capture_output=True, encoding="utf-8", timeout=120)
        out = [json.loads(x) for x in r.stdout.splitlines()]
        assert len(out) == 2 and not out[1].get("error") and not out[1]["result"].get("isError"), f"no question in another app: {r.stdout[-500:]} {r.stderr[-1500:]}"
        print("got a question in another app")
    return 0


if __name__ == "__main__":
    sys.exit(main())
