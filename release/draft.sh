#!/usr/bin/env bash
# Puts the three finished apps on a download page. The page is a draft: nobody
# else can see it until `publish.sh` is run. Runs on the owner's computer, as
# the keys that sign Wren are kept there and nowhere else.
#   draft.sh <version name> <title> <Mac build> <Windows build> <Android build>
#   draft.sh v0.1.0-test2 "Wren test version 2" 123 456 789
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tag="$1"; title="$2"
export GH_REPO=tharani-venthan/wren
keys="${WREN_KEYS:-$HOME/wren-build/keys}"
work="${WREN_RELEASES:-$HOME/wren-build/releases}/$tag"
sdk="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
tools="$(ls -d "$sdk"/build-tools/* | sort -V | tail -1)"
[ ! -e "$work" ] || { echo "$work is there already"; exit 1; }
mkdir -p "$work/get" "$work/files"
gh run download "$3" --dir "$work/get" --name Wren-mac &
gh run download "$4" --dir "$work/get" --name Wren-windows &
gh run download "$5" --dir "$work/get" --pattern 'Wren-*-android' &
wait
find "$work/get" -type f \( -name '*.dmg' -o -name '*-setup.exe' -o -name '*-update.exe' \) -exec mv {} "$work/files/" \;
apk="$(find "$work/get" -type f -name '*.apk')"
"$tools/apksigner" sign --ks "$keys/wren-android.keystore" --ks-key-alias wren \
  --ks-pass "file:$keys/wren-android-password.txt" --v4-signing-enabled false \
  --out "$work/files/$(basename "$apk")" "$apk"
"$tools/apksigner" verify --print-certs "$work/files/$(basename "$apk")" | grep 'SHA-256 digest'
cd "$work/files"
[ "$(ls | wc -l | tr -d ' ')" = 4 ] || { ls; echo "expected four files"; exit 1; }
shasum -a 256 ./* | sed 's#\./##' | tee "$work/sha256.txt"
gh release create "$tag" --draft --prerelease --target "$(git -C "$here" rev-parse origin/main)" \
  --title "$title" --notes-file "$here/notes.md" ./* "$work/sha256.txt"
echo "Draft made. Look at it, then: $here/publish.sh $tag"
