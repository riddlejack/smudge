"""The app as plain files for a web host: python3 tools/browser/build.py OUT_FOLDER [exam ...]

Copies the built page (web/), the Python code with only the exams named (those a new student is offered), and Pyodide's own files, so the page loads nothing from other sites. Publishes nothing.
The host has to send index.html for an address with no file, as Cloudflare Pages does when there is no 404.html."""
import hashlib
import json
import re
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC, HERE = ROOT / "src/smudge", Path(__file__).resolve().parent
VERSION = "v314.0.8"
FROM = f"https://cdn.jsdelivr.net/pyodide/{VERSION}/full/"
CORE = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
PDF = ("https://files.pythonhosted.org/packages/7d/20/0311a18007bf108e23c35ebe4701c580183bc3a870111be162bf917117cd/pypdfium2-5.16.1-py3-none-pyemscripten_2026_0_wasm32.whl",
       "6ab3e96d6b0607ac50c10a02a28bdd1ed40480fc94c14077aa08b1a6300597aa")      # reads a LawHub report; fetched by the page only when someone brings a PDF
CACHE = Path.home() / ".cache" / "testprep-pyodide" / VERSION


def fetched(name: str, sha: str | None = None) -> Path:
    f = CACHE / name.rpartition("/")[2]
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_bytes(urllib.request.urlopen(name if "://" in name else FROM + name, timeout=120).read())
    if sha and hashlib.sha256(f.read_bytes()).hexdigest() != sha:
        f.unlink()
        raise SystemExit(f"{name} is not the file Pyodide lists. Run this again.")
    return f


def main() -> None:
    out, exams = Path(sys.argv[1]).resolve(), sys.argv[2:] or json.loads((SRC / "data/shown.json").read_text())
    if out.exists() and not (out / "bridge-build").exists():
        raise SystemExit(f"{out} is there and was not made by this.")
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(SRC / "web", out)
    (out / "bridge-build").touch()
    shutil.copy(HERE / "licences.txt", out / "licences" / "browser.txt")
    slug = json.loads((SRC / "brand.json").read_text())["slug"]
    lock = json.loads(fetched("pyodide-lock.json").read_text())["packages"]
    need = [n for n in ("sqlite3", "tzdata", "ssl") if n in lock]              # some versions have these built in
    want, line = set(), list(need)
    while line:
        if (n := line.pop()) not in want:
            want.add(n)
            line += lock[n]["depends"]
    files = [fetched(n) for n in CORE] + [fetched(lock[n]["file_name"], lock[n]["sha256"]) for n in want] + [fetched(*PDF)]
    made = out / "making"
    made.mkdir()
    with zipfile.ZipFile(made / "app.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(SRC.rglob("*")):
            p = f.relative_to(SRC).parts
            if f.is_file() and p[0] != "web" and "__pycache__" not in p and not (p[:1] == ("data",) and p[1] in ("bank", "exams") and p[2].split(".")[0] not in exams):
                z.write(f, Path("smudge", *p))
    (made / "bridge.py").write_text((HERE / "bridge.py").read_text())
    page = (out / "index.html").read_text()
    v = "run-" + hashlib.sha256((made / "app.zip").read_bytes() + (made / "bridge.py").read_bytes() + (HERE / "boot.js").read_bytes() + page.encode() + VERSION.encode()).hexdigest()[:10]       # a new name for new files, so no browser mixes two versions
    made.rename(out / v)
    for f in files:
        shutil.copy(f, out / v / f.name)
    entry = re.search(r'<script type="module"[^>]*src="([^"]+)"></script>', page)
    boot = (HERE / "boot.js").read_text().replace("__FILES__", v).replace("__SLUG__", slug).replace("__ENTRY__", entry[1]).replace("'__NEED__'", json.dumps(need)).replace("__PDF__", PDF[0].rpartition("/")[2])
    (out / v / "boot.js").write_text(boot)
    page = page.replace(entry[0], f'<script type="module" src="/{v}/boot.js"></script>')
    page = page.replace('<div id="root">', '<p id="boot" role="status" style="font:17px/1.5 system-ui;padding:32px 24px">Getting your practice ready. The first visit takes a little longer.</p><div id="root">', 1)
    (out / "index.html").write_text(page)
    (out / "bridge-build").write_text(v)
    print(out, f"{sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) / 1e6:.1f} MB,", v)


main()
