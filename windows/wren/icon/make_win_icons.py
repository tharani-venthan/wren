#!/usr/bin/env python3
"""Write Wren's Windows app icon and Start menu tiles over Helium's.

Writes, under <chromium src>:
  chrome/app/theme/chromium/win/chromium.ico (16-256 px)
  chrome/app/theme/chromium/win/tiles/Logo.png and SmallLogo.png

Usage: make_win_icons.py <chromium src dir>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bird  # noqa: E402

SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]


def main() -> int:
    src = Path(sys.argv[1]).resolve()
    win = src / "chrome/app/theme/chromium/win"
    big = bird.tile(256, inset=0.04)
    big.save(win / "chromium.ico", sizes=[(s, s) for s in SIZES])
    tiles = win / "tiles"
    if tiles.is_dir():
        for name, size in (("Logo.png", 150), ("SmallLogo.png", 70)):
            bird.tile(size, inset=0.12).save(tiles / name)
    print("wren: Windows icon and tiles written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
