#!/usr/bin/env bash
# Applies Wren's non-patch changes to the Windows Chromium tree in build/src,
# after Helium's patches and substitutions: the name, icons and logos.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
src="$root/build/src"
py="${PYTHON:-python3}"
"$py" "$root/wren/rename_to_wren.py" "$src"
"$py" "$root/wren/icon/make_win_icons.py" "$src"
"$py" "$root/wren/icon/make_logos.py" "$src"
"$py" "$root/wren/setup_screen.py" "$src"
echo "wren: name, icons and logos applied"
