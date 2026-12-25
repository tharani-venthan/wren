#!/usr/bin/env python3
"""Zip a Mac-hosted Windows cross build into a portable folder.

Uses FILES.cfg like Helium's package.py, plus the files a cross build needs
that FILES.cfg leaves out (cross builds use snapshot_blob.bin rather than
v8_context_snapshot.bin).
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build/src"
OUT = SRC / "out/Default"
sys.path.insert(0, str(ROOT / "helium-chromium/utils"))
import filescfg  # noqa: E402

EXCLUDE = ("mini_installer.exe", "mini_installer_exe_version.rc", "setup.exe")
EXTRA = ("snapshot_blob.bin",
         "resources/accessibility/reading_mode_gdocs_helper_manifest.json")


def main():
    version = (SRC / "chrome/VERSION").read_text().split()
    v = ".".join(x.split("=")[1] for x in version[:4])
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT.parent / "release")
    dest.mkdir(parents=True, exist_ok=True)
    out_zip = dest / f"wren_{v}_x64-windows-test.zip"
    files = filescfg.filescfg_generator(
        SRC / "chrome/tools/build/win/FILES.cfg", OUT, "64bit", EXCLUDE)
    filescfg.create_archive(files, tuple(), OUT, out_zip, None)
    top = out_zip.stem + "/"
    with zipfile.ZipFile(out_zip, "a", zipfile.ZIP_DEFLATED) as z:
        have = set(z.namelist())
        for name in EXTRA:
            if top + name not in have and (OUT / name).exists():
                z.write(OUT / name, top + name)
    print(out_zip)


if __name__ == "__main__":
    main()
