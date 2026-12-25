#!/usr/bin/env bash
# Applies Wren's non-patch changes to the Chromium tree in build/src, after
# Helium's patches and substitutions: the name and the app icon.
# Wren's code changes are quilt patches in patches/wren/.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
src="$root/build/src"
python3 "$root/wren/rename_to_wren.py" "$src"
mac="$src/chrome/app/theme/chromium/mac"
cp "$root/wren/icon/car/Assets.car" "$mac/Assets.car"
cp "$root/wren/icon/app.icns" "$mac/app.icns"
rm -rf "$mac/AppIcon.icon" && cp -R "$root/wren/icon/AppIcon.icon" "$mac/AppIcon.icon"
python3 "$root/wren/icon/make_logos.py" "$src"
python3 "$root/wren/setup_screen.py" "$src"
echo "wren: name, icon and logos applied"
