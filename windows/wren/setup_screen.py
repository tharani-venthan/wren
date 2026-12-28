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

import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / "setup_screen"
# Pages from Helium, and from Wren's earlier setup, that this one doesn't use.
GONE = [
    "src/pages/Welcome.svelte",
    "src/components/BrowserImportGraphic.svelte",
    "src/pages/Apps.svelte",
    "src/pages/ComingFrom.svelte",
    "src/pages/DataImport.svelte",
    "src/pages/DefaultBrowser.svelte",
    "src/pages/Finish.svelte",
    "src/pages/HeliumServices.svelte",
    "src/pages/Layout.svelte",
    "src/pages/Look.svelte",
    "src/pages/PasswordManager.svelte",
    "src/pages/SearchEngine.svelte",
    "src/pages/Style.svelte",
    "src/components/DefaultBrowserOption.svelte",
    "src/components/ImportPrompt.svelte",
]
# The build only looks at the folder src itself, not inside its folders, so a
# carried-on build would keep the old setup. This mark in index.html, which it
# does look at, changes whenever any of Wren's setup files does.
MARK = "<!-- wren setup "


def with_mark(page, files):
    mark = hashlib.sha256()
    for f in files:
        mark.update(f.as_posix().encode() + b"\0" + (HERE / f).read_bytes())
    return page + f"{MARK}{mark.hexdigest()[:16]} -->\n".encode()


def without_mark(page):
    return page.split(MARK.encode())[0]


def main():
    args = sys.argv[1:]
    save = args[:1] == ["--save"]
    tree = Path(args[-1]) / "components/helium_onboarding"
    files = sorted(p.relative_to(HERE) for p in HERE.rglob("*") if p.is_file())
    for f in files:
        source, target = (tree / f, HERE / f) if save else (HERE / f, tree / f)
        content = source.read_bytes()
        if f.as_posix() == "index.html":
            content = without_mark(content) if save else with_mark(content, files)
        # Left alone when it is the same, so a carried-on build doesn't redo it.
        if target.is_file() and target.read_bytes() == content:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    if not save:
        for f in GONE:
            (tree / f).unlink(missing_ok=True)
    print(f"wren: setup screen {'saved' if save else 'copied'} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
