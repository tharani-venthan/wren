#!/usr/bin/env python3
"""Put Wren's setup screen into the Chromium tree.

Wren draws its own setup: the launch, the questions and the preview window.
Its files live in wren/setup_screen and are copied over Helium's here, after
the patches and the other scripts. Helium's files that Wren doesn't replace
(the browser plumbing in src/lib/browser, most strings) are used as they are,
so after a Helium update run `svelte-check` in components/helium_onboarding.

Usage:
  setup_screen.py <chromium src dir>          copy Wren's files in
  setup_screen.py --save <chromium src dir>   copy edited files back here
"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / "setup_screen"
# Helium's pages that Wren's setup has no use for.
GONE = ["src/pages/Welcome.svelte", "src/components/BrowserImportGraphic.svelte"]


def main():
    args = sys.argv[1:]
    save = args[:1] == ["--save"]
    tree = Path(args[-1]) / "components/helium_onboarding"
    files = sorted(p.relative_to(HERE) for p in HERE.rglob("*") if p.is_file())
    for f in files:
        source, target = (tree / f, HERE / f) if save else (HERE / f, tree / f)
        # Left alone when it is the same, so a carried-on build doesn't redo it.
        if target.is_file() and target.read_bytes() == source.read_bytes():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    if not save:
        for f in GONE:
            (tree / f).unlink(missing_ok=True)
    print(f"wren: setup screen {'saved' if save else 'copied'} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
