#!/usr/bin/env python3
"""Make Wren's macOS app icon from wren.svg (through bird.py).

Writes, in wren/icon/:
  AppIcon.icon/        Icon Composer icon (macOS 26): orange background, the
                       bird as a white layer.
  app.icns             the classic icon, for older macOS.
  car/Assets.car, car/AppIcon.icns, car/partial.plist
                       AppIcon.icon compiled by Xcode's actool.
apply_wren.sh copies these into the Chromium tree. Needs Xcode; run it by
hand after changing the bird or its colours, and commit what it writes.
"""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import bird

HERE = Path(__file__).resolve().parent


def srgb(c):
    return "srgb:" + ",".join(f"{v / 255:.5f}" for v in c) + ",1.00000"


def icon_composer():
    icon = HERE / "AppIcon.icon"
    assets = icon / "Assets"
    for old in assets.iterdir():
        old.unlink()
    # A 1024 canvas. Icon Composer draws layers a little smaller than the
    # classic icon's grid, so the bird is drawn larger to come out the same.
    bird.glyph(1024, bird.WHITE, frac=0.75).save(assets / "bird.png")
    spec = json.loads((icon / "icon.json").read_text())
    spec["fill-specializations"][0]["value"] = {
        "linear-gradient": [srgb(bird.TOP), srgb(bird.BOTTOM)]}
    layer = spec["groups"][0]["layers"][0]
    layer["image-name"] = "bird.png"
    layer["name"] = "bird"
    # Solid white, as on the classic icon, rather than frosted.
    spec["groups"][0]["translucency"] = {"enabled": False, "value": 0.5}
    (icon / "icon.json").write_text(json.dumps(spec, indent=2) + "\n")


def classic_icns():
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "app.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            bird.mac_tile(size).save(iconset / f"icon_{size}x{size}.png")
            bird.mac_tile(size * 2).save(iconset / f"icon_{size}x{size}@2x.png")
        subprocess.run(["iconutil", "-c", "icns", "-o", str(HERE / "app.icns"), str(iconset)],
                       check=True)


def compiled():
    car = HERE / "car"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["xcrun", "actool", str(HERE / "AppIcon.icon"), "--compile", tmp,
             "--platform", "macosx", "--minimum-deployment-target", "12.0",
             "--app-icon", "AppIcon", "--include-all-app-icons",
             "--output-partial-info-plist", str(car / "partial.plist"),
             "--output-format", "human-readable-text", "--notices", "--warnings", "--errors"],
            check=True)
        for name in ("Assets.car", "AppIcon.icns"):
            shutil.copy(Path(tmp) / name, car / name)


if __name__ == "__main__":
    icon_composer()
    classic_icns()
    compiled()
    print("wren: app icon written")
