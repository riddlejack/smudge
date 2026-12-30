"""smudge connect steps                  how to use this inside each app on this computer
smudge connect bundle FILE.mcpb       the file the Claude app installs
smudge connect chats FILE.zip         what is in a chat export (saves nothing). Add ids, or "study", to save those
smudge connect site check FOLDER      run a prep site connector and show what it would add (saves nothing)
smudge connect site pull FOLDER       run it and add what is new"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from smudge.connect import bundle, chats, clients, sites
from smudge.contract import ContractError
from smudge.store import Store


def main(a: list[str]) -> int:
    if a[:1] == ["steps"]:
        for c in clients.clients(Store()):
            print(f"\n{c['name']}: {'set up' if c['connected'] else 'on this computer' if c['installed'] else 'not found on this computer'}")
            for s in c["steps"]:
                print(f"  {s['text']}" + (f"\n    {s['command']}" if s.get("command") else "") + ("\n    smudge connect bundle ~/Downloads/smudge.mcpb" if s.get("file") else ""))
        return 0
    if a[:1] == ["bundle"] and len(a) == 2:
        out = Path(a[1]).expanduser()
        out.write_bytes(bundle.build(Store().data_dir))
        print(f"Wrote {out}. Open it, and Claude asks to install it.")
        return 0
    if a[:1] == ["chats"] and len(a) > 1:
        s, f = Store(), Path(a[1]).expanduser()
        x = chats.read(s, f.name, f.read_bytes())
        picked = [c["id"] for c in x["chats"] if c["study"]] if a[2:] == ["study"] else a[2:]
        print(json.dumps(chats.keep(s, x["id"], picked) if picked else x, indent=1, ensure_ascii=False))
        return 0
    if a[:1] == ["site"] and len(a) == 3 and a[1] in ("check", "pull"):
        site, s = sites.load(Path(a[2]).expanduser()), Store()
        if a[1] == "pull":
            out = sites.pull(s, site)
        else:
            good, bad = sites.run(site, site["exams"][0])
            out = {"results": len(good), "first": good[:3], "unclear": bad}
        print(json.dumps(out, indent=1, ensure_ascii=False))
        return 1 if out["unclear"] else 0
    print(__doc__)
    return 2


def run(a: list[str]) -> int:
    try:
        return main(a)
    except (ContractError, chats.ExportError, OSError) as e:
        print(f"{e} {getattr(e, 'fix', '')}".strip(), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
