#!/usr/bin/env python3
"""Lay Wren's newest file changes over a build that carries on from saved work.

Such a build has the patches it started with and nothing newer. The files in
wren/overlay are whole copies of the files changed since, taken from the
working tree after every patch and rename. Each is put in only if it differs,
so only those are built again. A build from nothing doesn't use them:
patches/series holds the same changes.

Usage:
  overlay.py <chromium src dir>                      lay the files over the tree
  overlay.py --take <chromium src dir> <file> [...]  copy files in from a tree
"""

import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / "overlay"


def number(path):
    """Wren's own last number (revision.txt), also when the build started with an older one."""
    want = b"HELIUM_PLATFORM=" + (HERE.parents[1] / "revision.txt").read_text().strip().encode()
    if not path.is_file():
        return
    now = path.read_bytes()
    new = re.sub(rb"HELIUM_PLATFORM=\d+", want, now)
    if new != now:
        path.write_bytes(new)
        print(f"wren: {want.decode()}")


def main():
    args = sys.argv[1:]
    if args[:1] == ["--take"]:
        tree = Path(args[1])
        for f in args[2:]:
            (HERE / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(tree / f, HERE / f)
        print(f"wren: took {len(args) - 2} files")
        return 0
    tree = Path(args[0])
    files = sorted(p.relative_to(HERE) for p in HERE.rglob("*") if p.is_file()) if HERE.is_dir() else []
    changed = []
    for f in files:
        target = tree / f
        if target.is_file() and target.read_bytes() == (HERE / f).read_bytes():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / f, target)
        changed.append(str(f))
    print(f"wren: {len(changed)} of {len(files)} newer files laid over the tree")
    number(tree / "chrome" / "VERSION")
    for f in changed:
        print(f"  {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
