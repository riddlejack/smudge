"""The .mcpb file the Claude app installs: this package without its page, plus a manifest. The app brings its own Python (type uv)."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Iterator

from smudge import brand, store

PACKAGE = Path(__file__).resolve().parent.parent
ENTRY = "smudge/connect/run.py"
SKIP = {"web", "__pycache__"}


def files() -> Iterator[tuple[str, Path]]:
    """What the connector needs. The page is left out: other apps draw the cards themselves."""
    for f in sorted(PACKAGE.rglob("*")):
        rel = f.relative_to(PACKAGE)
        if f.is_file() and not SKIP & set(rel.parts) and f.suffix != ".pyc":
            yield f"smudge/{rel.as_posix()}", f


def version() -> str:
    from smudge import __version__
    return __version__


def manifest(home: Path | None = None) -> dict:
    from smudge.mcp import TOOLS
    env = {brand.HOME_ENV: str(home)} if home and home != (Path.home() / brand.HOME_DIR).resolve() else {}
    return {
        "manifest_version": "0.4", "name": brand.SLUG, "display_name": brand.NAME, "version": version(),
        "description": "Practice questions with diagrams, in Claude. Answers are saved to your own record on this computer.",
        "author": {"name": brand.NAME, "url": brand.REPO}, "homepage": brand.REPO, "license": "MIT", "icon": "icon.png",
        "server": {"type": "uv", "entry_point": ENTRY,
                   "mcp_config": {"command": "uv", "args": ["run", "--directory", "${__dirname}", ENTRY]} | ({"env": env} if env else {})},
        "tools": [{"name": t["name"], "description": t["description"]} for t in TOOLS if "model" in t.get("_meta", {}).get("ui", {}).get("visibility", ["model"])],
        "compatibility": {"platforms": ["darwin", "win32", "linux"], "runtimes": {"python": ">=3.11"}},
    }


def build(home: Path | None = None) -> bytes:
    """Same input, same bytes."""
    out = io.BytesIO()
    project = f'''[project]\nname = "{brand.SLUG}-connector"\nversion = "{version()}"\nrequires-python = ">=3.11"\ndependencies = ["tzdata; sys_platform == 'win32'"]\n\n[tool.uv]\npackage = false\n'''
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        def put(name: str, data: bytes) -> None:
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
        put("manifest.json", json.dumps(manifest(home), indent=2).encode())
        put("pyproject.toml", project.encode())
        put("icon.png", (PACKAGE / "connect" / "icon.png").read_bytes())
        for name, f in files():
            if name != "smudge/connect/icon.png":
                put(name, f.read_bytes())
    return out.getvalue()


def beside(s: "store.Store") -> Path:
    """Where the app keeps its own copy of the connector: next to the records, so it survives a cleared cache and works offline."""
    return s.data_dir / "connector"


def refresh(s: "store.Store", create: bool = False) -> Path | None:
    """Write that copy, or bring it up to date. Does nothing when it is current, or when no app has been set up."""
    import hashlib
    import shutil
    to = beside(s)
    if not to.exists() and not create:
        return None
    if to in PACKAGE.parents:                   # running from the copy itself
        return to / ENTRY
    all_files = list(files())
    stamp = hashlib.sha256("\n".join(f"{n} {f.stat().st_size} {f.stat().st_mtime_ns}" for n, f in all_files).encode()).hexdigest()
    mark = to / "stamp"
    if not mark.is_file() or mark.read_text(encoding="utf-8") != stamp:
        for name, f in all_files:
            (to / name).parent.mkdir(parents=True, exist_ok=True)
            part = to / f"{name}.part"
            shutil.copyfile(f, part)
            part.replace(to / name)             # a connector starting right now reads a whole file, old or new
        keep = {n for n, _ in all_files}
        for f in list((to / "smudge").rglob("*")):
            if f.is_file() and f.relative_to(to).as_posix() not in keep:
                f.unlink()
        mark.write_text(stamp)
    return to / ENTRY
