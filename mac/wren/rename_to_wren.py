#!/usr/bin/env python3
"""Rename the browser from Helium to Wren in user-visible strings and branding.

Runs on the patched Chromium tree after Helium's own name substitution, which
has already turned Chrome/Chromium into Helium. Only user-facing text is
touched: string resources (.grd, .grdp, .xtb), the BRANDING file and the
macOS Info.plist template. Code identifiers, prefs and URLs keep Helium's
names so Helium's patches keep applying on every Chromium update.

Usage: rename_to_wren.py <chromium src dir>
"""

import os
import re
import sys
from pathlib import Path

NAME = "Wren"
COMPANY = "Wren"
BUNDLE_ID = "app.wren.browser"

SKIP_DIRS = {".pc", "out", ".git", "testdata", "third_party"}
STRING_EXTS = {".grd", ".grdp", ".xtb"}

# "Helium" as a word, not inside identifiers such as IDS_HELIUM or HeliumFoo.
# "The Helium Authors" stays: Wren is built on their code and credits them.
WORD = re.compile(r"(?<![A-Za-z_])Helium(?![A-Za-z_])(?! Authors)")
# Undo the copyright credit an earlier version of this script renamed.
CREDIT = re.compile(r"The Wren Authors")


def rename_strings(src: Path) -> int:
    changed = 0
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if Path(name).suffix not in STRING_EXTS:
                continue
            path = Path(root) / name
            text = path.read_text(encoding="utf-8", errors="surrogateescape")
            new = CREDIT.sub("The Helium Authors", WORD.sub(NAME, text))
            # Wren's own pages are wren:// (see wren/wren-scheme.patch).
            new = new.replace("helium://", "wren://")
            if new != text:
                path.write_text(new, encoding="utf-8", errors="surrogateescape",
                                newline="\n")
                changed += 1
    return changed


def rename_branding(src: Path) -> None:
    branding = src / "chrome/app/theme/chromium/BRANDING"
    lines = []
    for line in branding.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key in ("COMPANY_FULLNAME", "COMPANY_SHORTNAME"):
            value = COMPANY
        elif key in ("PRODUCT_FULLNAME", "PRODUCT_SHORTNAME",
                     "PRODUCT_INSTALLER_FULLNAME",
                     "PRODUCT_INSTALLER_SHORTNAME"):
            value = NAME
        elif key == "MAC_BUNDLE_ID":
            value = BUNDLE_ID
        elif key == "MAC_CREATOR_CODE":
            value = "Wren"
        # Other keys (COPYRIGHT, MAC_TEAM_ID) keep Helium's values: the
        # copyright line credits the people whose code Wren is built on.
        lines.append(f"{key}={value}" if _ or value else key)
    branding.write_text("\n".join(lines) + "\n",
                        encoding="utf-8", newline="\n")


def main() -> int:
    src = Path(sys.argv[1]).resolve()
    count = rename_strings(src)
    rename_branding(src)
    print(f"wren: renamed strings in {count} files; branding updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
