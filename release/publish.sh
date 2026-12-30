#!/usr/bin/env bash
# Publishes the page that draft.sh made, then tells every Wren about it.
#   publish.sh <version name>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tag="$1"
export GH_REPO=tharani-venthan/wren
keys="${WREN_KEYS:-$HOME/wren-build/keys}"
work="${WREN_RELEASES:-$HOME/wren-build/releases}/$tag"
sdk="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
tools="$(ls -d "$sdk"/build-tools/* | sort -V | tail -1)"
url="https://github.com/$GH_REPO/releases/download/$tag"
code="$("$tools/aapt2" dump badging "$work"/files/*.apk | sed -n "s/^package:.* versionCode='\([0-9]*\)'.*/\1/p")"

lists="$work/lists"
if git -C "$here" ls-remote --exit-code --heads origin updates > /dev/null; then
  git clone -q --depth 1 --branch updates "https://github.com/$GH_REPO" "$lists"
else
  git init -q -b updates "$lists"; git -C "$lists" remote add origin "https://github.com/$GH_REPO"
fi
node "$here/lists.mjs" --dir "$work/files" --url "$url" --key "$keys/wren-update-signing-key.txt" \
  --out "$lists" --android-code "$code" --notes "https://github.com/$GH_REPO/releases/tag/$tag"

gh release edit "$tag" --draft=false
# The lists go out only once every file can be downloaded by anyone.
for file in "$work"/files/*; do
  size="$(curl -fsSIL "$url/$(basename "$file")" | tr -d '\r' | awk 'tolower($1)=="content-length:"{n=$2} END{print n}')"
  [ "$size" = "$(stat -f %z "$file")" ] || { echo "$(basename "$file") can't be downloaded yet; run the rest again"; exit 1; }
done
git -C "$lists" add -A
git -C "$lists" -c user.name=Wren -c user.email=229564658+tharani-venthan@users.noreply.github.com commit -qm "$tag"
git -C "$lists" push -q origin updates
echo "Published. Wren finds it within a day."
