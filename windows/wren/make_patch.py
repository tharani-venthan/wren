#!/usr/bin/env python3
"""Write a Wren patch for files changed in build/src.

Each file is diffed against its state after Helium's patches and the Wren
patches already in patches/series, so the new patch applies on top of them.
Unchanged Helium copies of files are kept in build/wren-orig (made before the
first Wren edit to each file); files that did not exist there are new.

Usage: make_patch.py <patch name> <file> [<file> ...]
  e.g. make_patch.py theme.patch chrome/browser/ui/color/wren_theme.cc
Then add "wren/<patch name>" to patches/series if it is not there.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build/src"
ORIG = ROOT / "build/wren-orig"


def earlier_patches(name):
    series = (ROOT / "patches/series").read_text().split()
    wren = [p for p in series if p.startswith("wren/")]
    target = f"wren/{name}"
    if target in wren:
        wren = wren[:wren.index(target)]
    return [ROOT / "patches" / p for p in wren]


def main():
    name, files = sys.argv[1], sys.argv[2:]
    base = Path(tempfile.mkdtemp())
    for f in files:
        if (ORIG / f).exists():
            (base / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ORIG / f, base / f)
    # Replay earlier Wren patches, but only the parts touching these files.
    for patch in earlier_patches(name):
        out = subprocess.run(
            ["patch", "-p1", "-s", "-f", "--dry-run", "-i", str(patch)],
            cwd=base, capture_output=True, text=True)
        touched = [line[6:].strip() for line in patch.read_text().splitlines()
                   if line.startswith("+++ b/")]
        if not any(t in files for t in touched):
            continue
        filtered = filter_patch(patch.read_text(), set(files))
        subprocess.run(["patch", "-p1", "-s", "-f"], input=filtered, text=True,
                       cwd=base, check=True)
    chunks = []
    for f in files:
        old = base / f
        label_old = f"a/{f}" if old.exists() else "/dev/null"
        diff = subprocess.run(
            ["diff", "-u", "--label", label_old, "--label", f"b/{f}",
             str(old) if old.exists() else "/dev/null", str(SRC / f)],
            capture_output=True, text=True)
        chunks.append(diff.stdout)
    (ROOT / "patches/wren" / name).write_text("".join(chunks))
    hunks = sum(c.count("\n@@") + c.startswith("@@") for c in chunks)
    print(f"patches/wren/{name}: {len(files)} files, {hunks} hunks")


def filter_patch(text, files):
    """Keeps only the per-file sections of a unified diff for `files`."""
    out, keep, lines = [], False, text.splitlines(keepends=True)
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("--- ") and i + 1 < len(lines) and \
                lines[i + 1].startswith("+++ "):
            keep = lines[i + 1][6:].strip() in files
        if keep:
            out.append(line)
        i += 1
    return "".join(out)


if __name__ == "__main__":
    main()
