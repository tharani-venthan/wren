#!/usr/bin/env bash
# Sign the finished app for testing (no Apple licence yet), open it once
# without a window to see that it starts, and make the disk image.
#   package.sh <folder with Wren.app> <output folder>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
app="$1/Wren.app"; out="$2"; mkdir -p "$out"
version="$(python3 "$here/../helium-chromium/utils/helium_version.py" --print \
  --tree "$here/../helium-chromium" --platform-tree "$here/..")"
xattr -cr "$app"
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"

profile="$(mktemp -d)"
page='data:text/html,<title>x</title><p id=a></p><script>a.textContent="wren-"+(40+2)</script>'
"$app/Contents/MacOS/Wren" --headless --user-data-dir="$profile" --use-mock-keychain \
  --timeout=60000 --dump-dom "$page" > "$profile/dom.txt" 2> "$profile/log.txt" &
pid=$!
for _ in $(seq 90); do kill -0 $pid 2>/dev/null || break; sleep 1; done
if kill -0 $pid 2>/dev/null; then kill -9 $pid; echo "Wren did not finish loading a page"; tail -20 "$profile/log.txt"; exit 1; fi
grep -q 'wren-42' "$profile/dom.txt" || { echo "Wren did not run the page"; tail -20 "$profile/log.txt"; exit 1; }
echo "Wren starts and runs a page"

dmg="$out/Wren-$version-mac-${WREN_ARCH:-arm64}.dmg"
export WREN_APP="$app" WREN_DMG_SETTINGS="$here/dmg_settings.py"
python3 -m dmgbuild -s "$WREN_DMG_SETTINGS" "Wren" "$dmg"
hdiutil verify "$dmg"
(cd "$out" && shasum -a 256 "$(basename "$dmg")" | tee "$(basename "$dmg").sha256")
