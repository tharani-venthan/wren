#!/usr/bin/env python3
"""Make Wren's Windows installer on a Mac from the cross build.

Chromium's create_installer_archive.py needs 7-Zip for Windows, so this lays
out the same archive (from chrome.release) and packs it with macOS's bsdtar.
Usage: make_installer.py [output folder]
"""
import configparser
import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build/src"
OUT = SRC / "out/Default"
STAGE = ROOT / "build/installer_stage"
# Cross builds load snapshot_blob.bin rather than v8_context_snapshot.bin.
EXTRA = ("snapshot_blob.bin",)
sys.path.insert(0, str(SRC / "chrome/tools/build/win"))
sys.path.insert(0, str(ROOT / "helium-chromium/utils"))
import helium_version  # noqa: E402


def any_case(pattern):
    return glob.glob("".join(
        f"[{c.lower()}{c.upper()}]" if c.isalpha() else c for c in pattern))


def stage(version):
    shutil.rmtree(STAGE, ignore_errors=True)
    config = configparser.ConfigParser(
        {"ChromeDir": "Helium-bin", "VersionDir": f"Helium-bin/{version}"})
    config.read(SRC / "chrome/installer/mini_installer/chrome.release")
    count = 0
    for section in ("GENERAL", "HIDPI", "FFMPEG"):
        for name, where in config.items(section):
            if name in ("chromedir", "versiondir"):
                continue
            to = STAGE / where.replace("\\", "/")
            for f in any_case(str(OUT / name.replace("\\", "/"))):
                to.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, to)
                count += 1
    for name in EXTRA:
        if (OUT / name).exists():
            shutil.copy2(OUT / name, STAGE / f"Helium-bin/{version}")
            count += 1
    app = STAGE / "Helium-bin"
    needed = [app / "chrome.exe"] + [app / version / n for n in (
        "chrome.dll", "chrome_elf.dll", "resources.pak", "icudtl.dat",
        "Locales/en-US.pak", f"{version}.manifest", "snapshot_blob.bin")]
    missing = [str(p.relative_to(STAGE)) for p in needed if not p.exists()]
    if missing:
        sys.exit(f"missing from the build: {', '.join(missing)}")
    return count


def pack(archive, folder, item, options):
    archive.unlink(missing_ok=True)
    subprocess.run(["/usr/bin/bsdtar", "--no-mac-metadata", "--format", "7zip", "--options",
                    options, "-cf", str(archive), "-C", str(folder), item],
                   check=True, env={**os.environ, "COPYFILE_DISABLE": "1"})


def main():
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT.parent / "release")
    dest.mkdir(parents=True, exist_ok=True)
    parts = helium_version.get_version_parts(ROOT / "helium-chromium", ROOT)
    wren = ".".join(parts[f"HELIUM_{k}"] for k in
                    ("MAJOR", "MINOR", "PATCH", "PLATFORM"))
    from create_installer_archive import BuildVersion
    here = os.getcwd()
    os.chdir(OUT)
    version = BuildVersion()
    os.chdir(here)
    print(f"Wren {wren}, folder {version}: {stage(version)} files")
    pack(STAGE / "helium.7z", STAGE, "Helium-bin", "7zip:compression=store")
    pack(STAGE / "helium.packed.7z", STAGE, "helium.7z",
         "7zip:compression=lzma1,7zip:compression-level=9")
    exe = dest / f"Wren-{wren}-windows-x64-setup.exe"
    subprocess.run(
        ["makensis", "-V2", "-NOCD", f"-DVERSION={wren}", "-DARCH=x64",
         f"-DSETUP_EXE={OUT / 'setup.exe'}",
         f"-DHELIUM_7Z={STAGE / 'helium.packed.7z'}",
         f"-DICON_FILE={SRC / 'chrome/app/theme/chromium/win/chromium.ico'}",
         f"-DOUTPUT_FILE={exe}", f"-DLICENSE_FILE={ROOT / 'LICENSE'}",
         str(ROOT / "installer/helium.nsi")], check=True)
    shutil.rmtree(STAGE)
    print(exe, f"{exe.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
