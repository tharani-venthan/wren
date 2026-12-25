#!/usr/bin/env bash
# Prepare a Wren for Windows source tree on a macOS host (cross build).
# Usage: mac_cross/prepare.sh <stage>
#   fetch    download and unpack base + win-x64 + mac-arm64 (host tools)
#   prune    remove prebuilt binaries
#   patch    apply helium-chromium, helium-windows and Wren patches
#   subs     domain/name substitution, translations, version, resources
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
main="$root/helium-chromium"
src="$root/build/src"
cache="$root/build/download_cache"
mac_platform="$HOME/wren-build/wren-0227"
py="${PYTHON:-python3}"

stage="${1:?stage}"

case "$stage" in
  fetch)
    mkdir -p "$src"
    # Windows target dependencies first, then macOS host tools on top.
    dl=("$main/downloads.ini" "$root/downloads.x64.ini" "$main/deps.ini")
    "$py" "$main/utils/downloads.py" retrieve -i "${dl[@]}" -c "$cache"
    "$py" "$main/utils/downloads.py" unpack -i "${dl[@]}" -c "$cache" "$src"
    "$py" "$main/utils/downloads.py" retrieve -i "$mac_platform/downloads.arm64.ini" -c "$cache"
    "$py" "$main/utils/downloads.py" unpack -i "$mac_platform/downloads.arm64.ini" -c "$cache" "$src"
    # WinSparkle sources only (NSIS and PortableGit are Windows host tools).
    "$py" - "$root" "$cache" "$src" <<'EOF'
import configparser, sys, pathlib
root, cache, src = map(pathlib.Path, sys.argv[1:])
out = root / 'build' / 'winsparkle.ini'
keep = configparser.ConfigParser(interpolation=None)
raw = configparser.RawConfigParser()
raw.read(root / 'downloads.ini')
keep['winsparkle'] = dict(raw['winsparkle'])
keep['winsparkle']['extractor'] = 'zip'
with open(out, 'w') as f:
    keep.write(f)
EOF
    "$py" "$main/utils/downloads.py" retrieve -i "$root/build/winsparkle.ini" -c "$cache"
    "$py" "$main/utils/downloads.py" unpack -i "$root/build/winsparkle.ini" -c "$cache" "$src"
    ;;
  prune)
    "$py" "$main/utils/prune_binaries.py" --keep-build-dependencies "$src" "$main/pruning.list"
    # A macOS host cannot run midl.exe or mc.exe to regenerate these, so put
    # Chromium's checked-in outputs back.
    v="$(cat "$main/chromium_version.txt")"
    tar -xf "$cache/chromium-$v-base.tar.zst" -C "$src" --strip-components 1 \
      --include "chromium-$v/third_party/win_build_output/*" \
      --include "chromium-$v/third_party/dawn/third_party/directx-shader-compiler/win_build_output/*"
    ;;
  patch)
    "$py" "$main/utils/patches.py" apply "$src" "$main/patches" "$root/patches"
    ;;
  subs)
    "$py" "$main/utils/domain_substitution.py" apply -r "$main/domain_regex.list" -f "$main/domain_substitution.list" "$src"
    "$py" "$main/utils/name_substitution.py" --sub -t "$src"
    "$py" "$main/utils/i18n_apply.py" -t "$src"
    "$py" "$main/utils/helium_version.py" --tree "$main" --platform-tree "$root" --chromium-tree "$src"
    "$py" "$main/utils/generate_resources.py" "$root/resources/generate_resources.txt" "$root/resources"
    "$py" "$main/utils/replace_resources.py" "$root/resources/platform_resources.txt" "$root/resources" "$src"
    "$py" "$main/utils/generate_resources.py" "$main/resources/generate_resources.txt" "$main/resources"
    "$py" "$main/utils/replace_resources.py" "$main/resources/helium_resources.txt" "$main/resources" "$src"
    ;;
  *) echo "unknown stage $stage" >&2; exit 2 ;;
esac
