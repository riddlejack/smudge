#!/usr/bin/env python3
"""Give the app another name, everywhere in this repository.

    python3 tools/rename.py "New Name"            say what would change; writes nothing
    python3 tools/rename.py "New Name" --write    change it, build the page and run the checks

The name today is read from brand.json, so this works a second time too. The command, the package and the records folder use the
name in small letters without spaces; --slug picks another. It never commits, never touches anyone's records, and at the end lists
what lives outside this repository.
"""
from __future__ import annotations

import argparse
import json
import keyword
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILT = ("web/", "connect/card.html")        # made by the page's build, inside the package


def run(*cmd: str, cwd: Path = ROOT, env: dict[str, str] | None = None, quiet: bool = False) -> str:
    r = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=quiet)
    if r.returncode:
        sys.exit(f"\nStopped at: {' '.join(cmd)}\n{(r.stderr or '')[-2000:] if quiet else ''}"
                 "To go back: git restore --staged --worktree . (this also drops any other edit you have not committed)")
    return r.stdout or ""


def tracked() -> list[str]:
    return [f for f in run("git", "ls-files", "-z", quiet=True).split("\0") if f]


def rules(old: dict[str, str], new: dict[str, str]) -> list[tuple[re.Pattern[str], str]]:
    joined_old, joined_new = old["name"].replace(" ", ""), new["name"].replace(" ", "")
    return [
        (re.compile(re.escape(old["repo"].removeprefix("https://github.com/")) + r"\b"), new["repo"].removeprefix("https://github.com/")),
        (re.compile(rf"\b{re.escape(joined_old)}(?=[A-Za-z0-9_])"), joined_new),     # class names
        (re.compile(rf"\b{re.escape(old['name'])}\b"), new["name"]),
        (re.compile(re.escape(old["slug"].upper())), new["slug"].upper()),
        (re.compile(re.escape(old["slug"])), new["slug"]),
    ]


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("name", help='as people read it, for example "New Name"')
    p.add_argument("--slug", help="the command and package name; small letters and digits")
    p.add_argument("--repo", help="owner/name on GitHub (default: the same owner, and the slug)")
    p.add_argument("--write", action="store_true", help="make the change")
    p.add_argument("--no-build", action="store_true", help="skip the page build and the checks")
    a = p.parse_args()

    package = next(ROOT.glob("src/*/brand.json")).parent
    brand = json.loads((package / "brand.json").read_text(encoding="utf-8"))
    old = {k: brand[k] for k in ("name", "slug", "repo")}
    name = " ".join(a.name.split())
    slug = a.slug or re.sub(r"[^a-z0-9]", "", name.lower())
    owner = old["repo"].split("/")[-2]
    new = {"name": name, "slug": slug, "repo": f"https://github.com/{a.repo or f'{owner}/{slug}'}"}

    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 ]*", name):
        sys.exit("Use letters, digits and spaces in the name. Anything else breaks a file name or a command somewhere.")
    if not re.fullmatch(r"[a-z][a-z0-9]{1,39}", slug) or keyword.iskeyword(slug) or slug in sys.stdlib_module_names:
        sys.exit(f"{slug!r} cannot be a Python package. Pick another with --slug: small letters and digits, not a word Python uses.")
    if slug == old["slug"] and name == old["name"]:
        sys.exit("That is the name it has now.")

    built = tuple(f"src/{old['slug']}/{b}" for b in BUILT)
    changes, edits, taken, binary = rules(old, new), {}, [], []
    for f in tracked():
        path = ROOT / f
        if f.startswith(built) or path.is_symlink() or not path.is_file():
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            binary.append(f)
            continue
        if slug != old["slug"] and re.search(rf"\b{slug}\b", text, re.I) and old["slug"] not in slug:
            taken.append(f)
        after, n = text, 0
        for pattern, to in changes:
            after, k = pattern.subn(to, after)
            n += k
        if after != text:
            edits[f] = (after, n)

    print(f"{old['name']} -> {name}\n{old['slug']} -> {slug}\n{old['repo']} -> {new['repo']}\n")
    packs = [f for f in edits if "/data/bank/" in f]
    print(f"{sum(n for _, n in edits.values())} places in {len(edits)} files, {len(packs)} of them question packs:")
    for f, (_, n) in sorted(edits.items(), key=lambda e: (-e[1][1], e[0])):
        if f not in packs:
            print(f"  {n:4}  {f}")
    print(f"\nFolder: src/{old['slug']} -> src/{slug}\nBuilt again: {', '.join(built)}")
    pictures = [f for f in binary if f.startswith("docs/")]
    if pictures:
        print(f"Look at these yourself, a picture may show the old name: {', '.join(pictures)}")
    if taken:
        print(f"\nCareful: {slug!r} is already a word in {len(taken)} files ({', '.join(taken[:5])}). After this the two cannot be told apart.")

    if a.write:
        loose = [line[3:] for line in run("git", "status", "--porcelain", quiet=True).splitlines()]
        if loose:
            sys.exit(f"\nNothing was changed. Commit these first, so nothing is missed and this can be undone: {', '.join(loose[:8])}")
        for f, (after, _) in edits.items():
            (ROOT / f).write_bytes(after.encode("utf-8"))
        if slug != old["slug"]:
            run("git", "mv", f"src/{old['slug']}", f"src/{slug}")
            mark = ROOT / "src" / slug / "brand.json"      # so records kept under the old name still open
            b = json.loads(mark.read_text(encoding="utf-8"))
            b["was"] = [old["slug"], *(w for w in brand.get("was", []) if w not in (slug, old["slug"]))]
            mark.write_text(json.dumps(b, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if not a.no_build:
            check(slug)
        left = [f for f in tracked() if (ROOT / f).is_file() and not (a.no_build and f.startswith(tuple(f"src/{slug}/{b}" for b in BUILT)))
                and old["slug"] not in slug and old["slug"].encode() in (ROOT / f).read_bytes().lower()]
        print(f"\nDone. {'Still has the old name: ' + ', '.join(left) if left else 'The old name is nowhere in the repository.'}")
        print("Look it over, then: git add -A && git commit" + (". The page still has to be built: run this without --no-build." if a.no_build else ""))
    else:
        print("\nNothing was changed. Add --write to do it.")

    o, home = old["slug"], "~"
    print(f"""
Not in this repository, so not done here:
  GitHub     rename the repository to {new['repo'].split('/')[-1]}, and its description
  Installed  uv tool uninstall {o}
  Claude     claude mcp remove --scope user {o}      then connect again from Sources
  Codex      codex mcp remove {o}                    then connect again from Sources
  Records    nothing to do: a record in {home}/.{o} is opened where it is""")


def check(slug: str) -> None:
    import os
    import tempfile
    web = ROOT / "web"
    if not (web / "node_modules").is_dir():
        run("npm", "ci", cwd=web)
    run("npm", "run", "build", cwd=web)
    run("npx", "vite", "build", "-c", "card/vite.config.ts", cwd=web)
    with tempfile.TemporaryDirectory() as home:
        env = os.environ | {"PYTHONPATH": str(ROOT / "src"), f"{slug.upper()}_HOME": home}
        run(sys.executable, "scripts/check_leaks.py", env=env)
        run(sys.executable, "-m", f"{slug}.bank", "check", env=env)
        run(sys.executable, "-m", "unittest", "discover", "-s", "tests", env=env)
    run("npm", "test", cwd=web)


if __name__ == "__main__":
    main()
