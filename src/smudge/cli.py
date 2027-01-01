"""The command line. With no command it opens the app."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from smudge import brand
from smudge.contract import ContractError
from smudge.demo import seed_demo_store
from smudge.exams import ExamPackError, load_exam, shown, validate_exam_dir
from smudge.mcp import serve_stdio
from smudge.api.http import ApiError
from smudge.server import run_server
from smudge.store import Store, now_utc_iso


def _address(text: str) -> str:
    """An https address with nothing after the name and port."""
    u = urlsplit(text.strip().rstrip("/").lower())
    if u.scheme != "https" or not u.hostname or u.path or u.query or u.fragment or u.username:
        raise argparse.ArgumentTypeError("give it like https://my-mac.example.com:8450")
    return f"https://{u.netloc}"


def _make_store(data_dir: str | None) -> Store:
    return Store(Path(data_dir).expanduser() if data_dir else None)


def cmd_demo(args: argparse.Namespace) -> int:
    # Demo runs in an isolated temporary folder by default so it never touches personal records.
    if args.data_dir:
        demo_dir = Path(args.data_dir).expanduser().resolve()
        store = Store(demo_dir, db_name="demo.db")
        if not store.get_profile():
            seed_demo_store(store, exam_id=args.exam)
        return run_server(store, port=args.port, open_browser=not args.no_open, allow_demo_switch=True, also=args.also_at)

    with tempfile.TemporaryDirectory(prefix="smudge-demo-") as tmp:
        store = Store(Path(tmp), db_name="demo.db")
        seed_demo_store(store, exam_id=args.exam)
        return run_server(store, port=args.port, open_browser=not args.no_open, allow_demo_switch=True, also=args.also_at)


def local_zone() -> str:
    """This computer's zone by name, or UTC when it does not say."""
    from zoneinfo import available_timezones
    try:
        name = os.environ.get("TZ") or str(Path("/etc/localtime").resolve()).partition("zoneinfo/")[2]
    except OSError:
        name = ""
    return name if name in available_timezones() else "UTC"


def cmd_init(args: argparse.Namespace) -> int:
    store = _make_store(args.data_dir)
    prof = store.set_profile(
        exam_id=args.exam,
        display_name=args.name,
        target_score=args.target,
        test_date=args.test_date,
        hours_per_week=args.hours,
        tz_name=args.timezone or local_zone(),
        is_sample=False,
    )
    with store.connect() as con:              # set here means set: the app does not ask again
        con.execute("UPDATE profile SET stage = COALESCE(stage, 'starting'), onboarded_at = COALESCE(onboarded_at, ?)", (now_utc_iso(),))
    print(f"{brand.NAME} is set for the {prof['exam_id'].upper()}. Records are in {store.data_dir}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    store = _make_store(args.data_dir)
    return run_server(store, port=args.port, open_browser=not args.no_open, allow_demo_switch=False, also=args.also_at)


def cmd_import(args: argparse.Namespace) -> int:
    from smudge import importer, sets
    store = _make_store(args.data_dir)
    store.active_exam()
    path = Path(args.file).expanduser().resolve()
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        return 1
    with sets.opened(store) as rec:
        d = importer.draft(rec, path.name, path.read_bytes().decode("utf-8-sig", "replace"), args.source)
        if not args.dry_run:
            m = d["mapping"] | ({"correct_is": {"column": next((a["column"] for a in d["asks"] if a["kind"] == "key"), None), "as": args.correct_is}} if args.correct_is else {}) | ({"result": {"column": d["result"]["column"], "flip": args.results == "reversed"}} if args.results and d["result"] else {}) | ({"day_first": args.dates == "day-first", "dates_sure": True} if args.dates else {}) | ({"again": args.again == "new"} if args.again else {})
            d = importer.commit(rec, d["id"], m, keep=False)
            if d["asks"]:                                       # nothing is saved on a guess
                rec.con.execute("DELETE FROM imports WHERE id = ?", (d["id"],))
                for a in d["asks"]:
                    print(importer.question(a), {"key": "Add --correct-is key, or --correct-is mark.", "result": "Add --results as-read, or --results reversed.", "dates": "Add --dates month-first, or --dates day-first.", "repeat": "Add --again same, or --again new."}.get(a["kind"], ""), file=sys.stderr)
                return 1
            d = importer.commit(rec, d["id"], m, keep=True) | {"ready": d["ready"], "missed": d["missed"], "already": d["already"]}
        else:
            rec.con.execute("DELETE FROM imports WHERE id = ?", (d["id"],))
    print(json.dumps({k: d[k] for k in ("rows", "ready", "missed", "already", "added", "unclear", "left_out")} | {"columns": d["mapping"]["columns"]}, indent=2))
    return 1 if d["unclear"] else 0


def cmd_check_exam(args: argparse.Namespace) -> int:
    from smudge import moved
    target = Path(args.target)
    if target.is_dir():
        pack = validate_exam_dir(target)
    else:
        pack = load_exam(args.target)
    moved.read(pack)
    print(
        f"OK: {pack.id} ({pack.full_name}) — {len(pack.sections)} sections, "
        f"{len(pack.types)} question types, {len(pack.causes)} miss causes"
    )
    return 0


def cmd_connect(args: argparse.Namespace) -> int:
    from smudge.connect import __main__ as connect
    if args.data_dir:
        os.environ[brand.HOME_ENV] = args.data_dir
    return connect.run(args.rest)


def _site(text: str) -> str:
    """A site's address, or this computer's own while trying it out."""
    u = urlsplit(text.strip().rstrip("/").lower())
    if u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost") and not u.path:
        return f"http://{u.netloc}"
    return _address(text)


def cmd_tutor(args: argparse.Namespace) -> int:
    from smudge.chat import remote
    return remote.stay() if args.stay else remote.run(args.site, args.code)


def cmd_mcp(args: argparse.Namespace) -> int:
    store = _make_store(args.data_dir)
    return serve_stdio(store)


def cmd_status(args: argparse.Namespace) -> int:
    from smudge import sets
    store = _make_store(args.data_dir)
    if not store.get_profile():
        print(json.dumps({"started": False, "records": str(store.data_dir), "tests": sorted(shown())}, indent=2))
        return 0
    with sets.opened(store) as rec:
        p = rec.progress()
        out = {"started": True, "records": str(store.data_dir), "test": rec.pack.id, "answers": p["answered"], "misses_a_test": p["misses_a_test"], "answers_needed": p["need"],
               "costs_most": next((t["name"] for t in p["topics"] if t["misses_a_test"]), None), "open_misses": sum(rec.open_misses.values())}
    print(json.dumps(out, indent=2))
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    from smudge import db
    from smudge.server import Running
    from smudge.store import default_data_dir
    folder = Path(args.data_dir).expanduser() if args.data_dir else default_data_dir()
    path = brand.records(folder)
    if not path.exists() and not db.copies(path):
        print(f"There are no records in {folder}")
        return 1
    running = Running(folder)
    try:
        if not running.ours:
            print(f"{brand.NAME} is running. Stop it first, then try again.", file=sys.stderr)
            return 1
        aside, copy = db.restore(path)
    finally:
        running.close()
    print("\n".join(x for x in (f"The old file is kept at {aside}" if aside else "", f"Your record is back as it was on {copy.stem[-10:]}." if copy else "There was no daily copy, so the next start is a new record.") if x))
    return 0


def trouble(exc: Exception, folder: Path) -> str:
    """What to tell someone whose records cannot be opened."""
    from smudge import db
    path = brand.records(folder)
    if isinstance(exc, sqlite3.DatabaseError) and any(x in str(exc) for x in ("not a database", "malformed", "corrupt")):
        copy = next(iter(db.copies(path)), None)
        return (f"Your records file is damaged: {path}\nNothing was changed. Run `{brand.SLUG} restore` to "
                + (f"go back to the copy from {copy.stem[-10:]}." if copy else "set it aside and start a new record.") + " The damaged file is kept.")
    if "locked" in str(exc):
        return f"Another program is using your records: {path}\nClose it and try again."
    return f"{brand.NAME} cannot write to {folder}\nCheck that the disk is not full and that you may change that folder, or set {brand.HOME_ENV} to another one. ({exc})"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=brand.SLUG, description=f"{brand.TAGLINE} With no command it opens the app.")
    p.add_argument("--data-dir", help=f"Where records are kept (default: ~/{brand.HOME_DIR} or ${brand.HOME_ENV})")
    p.set_defaults(func=cmd_serve, port=8765, no_open=False, also_at=None)       # no command: open the app
    sub = p.add_subparsers(dest="command")

    p_demo = sub.add_parser("demo", help="Open the app as a made-up student")
    p_demo.add_argument("--exam", default="lsat", help="Exam id, such as lsat, gre, mcat or cpa-far")
    p_demo.add_argument("--port", type=int, default=8765)
    p_demo.add_argument("--no-open", action="store_true")
    p_demo.add_argument("--also-at", type=_address, metavar="ADDRESS", help="One more address to answer at, such as a private Tailscale link for your phone. Anyone who can open it can use your record and your tutor")
    p_demo.set_defaults(func=cmd_demo)

    p_init = sub.add_parser("init", help="Set your test without opening the app")
    p_init.add_argument("--exam", required=True, help="Exam id, such as lsat, gre, mcat or cpa-far")
    p_init.add_argument("--name", default="Student")
    p_init.add_argument("--target", default=None)
    p_init.add_argument("--test-date", default=None)
    p_init.add_argument("--hours", type=float, default=10.0)
    p_init.add_argument("--timezone", default=None, help="Default: this computer's")
    p_init.set_defaults(func=cmd_init)

    p_serve = sub.add_parser("serve", help="Open the app (the default)")
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.add_argument("--no-open", action="store_true")
    p_serve.add_argument("--also-at", type=_address, metavar="ADDRESS", help="One more address to answer at, such as a private Tailscale link for your phone. Anyone who can open it can use your record and your tutor")
    p_serve.set_defaults(func=cmd_serve)

    p_imp = sub.add_parser("import", help="Add results from a CSV file")
    p_imp.add_argument("file", help="Path to CSV file")
    p_imp.add_argument("--source", default=None, help="The site it came from")
    p_imp.add_argument("--dry-run", action="store_true")
    p_imp.add_argument("--results", choices=("as-read", "reversed"), help="Your answer, when it asks if it read right and wrong the right way round")
    p_imp.add_argument("--correct-is", choices=("key", "mark"), help="Your answer, when it asks if “Correct” is the right answer or says whether you were right")
    p_imp.add_argument("--dates", choices=("month-first", "day-first"), help="Your answer, when it asks how 01/12/2026 is meant")
    p_imp.add_argument("--again", choices=("same", "new"), help="Your answer, when a list looks like one brought in before")
    p_imp.set_defaults(func=cmd_import)

    p_ce = sub.add_parser("check-exam", help="Check a test definition by id or folder")
    p_ce.add_argument("target")
    p_ce.set_defaults(func=cmd_check_exam)

    p_con = sub.add_parser("connect", help="Use your record inside other apps, bring chats in, pull results from a prep site", add_help=False)
    p_con.add_argument("rest", nargs=argparse.REMAINDER)
    p_con.set_defaults(func=cmd_connect)

    p_tu = sub.add_parser("tutor", help="Let the app on the web use the Claude or ChatGPT plan you are signed in to on this computer")
    p_tu.add_argument("code", nargs="?", help="The code the page gives you")
    p_tu.add_argument("--for", dest="site", type=_site, metavar="SITE", help="The page's address. No other site may use it")
    p_tu.add_argument("--stay", action="store_true", help=argparse.SUPPRESS)
    p_tu.set_defaults(func=cmd_tutor)

    p_mcp = sub.add_parser("mcp", help="Serve your record to Claude, Codex or another MCP client")
    p_mcp.set_defaults(func=cmd_mcp)

    p_re = sub.add_parser("restore", help="Go back to the last daily copy of your records. The current file is kept")
    p_re.set_defaults(func=cmd_restore)

    p_st = sub.add_parser("status", help="Print a short summary of the record as JSON")
    p_st.set_defaults(func=cmd_status)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ApiError as exc:
        print(f"Error: {exc.message} {exc.fix or ''}".rstrip(), file=sys.stderr)
        return 1
    except (sqlite3.Error, PermissionError) as exc:
        from smudge.store import default_data_dir
        print(trouble(exc, Path(args.data_dir).expanduser() if args.data_dir else default_data_dir()), file=sys.stderr)
        return 1
    except (ContractError, ExamPackError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
