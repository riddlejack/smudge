# /// script
# requires-python = ">=3.11"
# dependencies = ["tzdata; sys_platform == 'win32'"]
# ///
"""Starts the connector for another app over stdio: `uv run --script run.py`, or any Python 3.11 with no packages
(on Windows with tzdata: it has no time zones of its own).

The same file runs from three places: the copy the app keeps beside the student's records, the .mcpb bundle, and the plugin. When the
app has left a copy beside the records, that copy is used, so the connector is never older than the app that writes there.
"""
import json
import os
import sys
from pathlib import Path

lib = Path(__file__).resolve().parents[2]
sys.path = [p for p in sys.path if p and Path(p).resolve() != Path(__file__).resolve().parent]
brand = json.loads((lib / "smudge" / "brand.json").read_text(encoding="utf-8"))
key = f"{brand['slug'].upper()}_HOME"
if lib.name == "connector":
    os.environ[key] = str(lib.parent)
else:
    os.environ[f"{brand['slug'].upper()}_APP"] = str(lib)       # this copy may have the page; the one beside the records never does
home = Path(os.environ.get(key) or Path.home() / f".{brand['slug']}").expanduser()
beside = home / "connector"
sys.path.insert(0, str(beside if (beside / "smudge" / "mcp.py").is_file() else lib))
sys.dont_write_bytecode = True

from smudge.mcp import serve_stdio  # noqa: E402
from smudge.store import Store  # noqa: E402

sys.exit(serve_stdio(Store()))
