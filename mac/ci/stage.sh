#!/usr/bin/env bash
# One GitHub job of the Mac build. A job may run for six hours, so the build is
# done in turns: each turn compiles until its time is up, and the next goes on.
#   stage.sh prepare | build | save | load
set -euo pipefail
_root_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$_root_dir"
source devutils/shared.sh
started="${WREN_JOB_START:?}"

case "$1" in
  prepare)
    prepare_sources
    rm -rf build/download_cache
    configure_build "${WREN_ARCH:-arm64}" ci
    ;;
  build)
    # 4 h 50 min from the start of the job; the rest is for saving.
    left=$(( started + 290*60 - $(date +%s) ))
    try="${WREN_TRY_MINUTES:-0}"
    [ "$try" = 0 ] || left=$(( try*60 ))
    [ "$left" -ge 60 ] || { echo "no time left to build"; exit 1; }
    code=0
    gtimeout -k 5m -s TERM "${left}s" devutils/shared.sh build || code=$?
    if [ "$code" -eq 0 ]; then echo "status=finished" >> "$GITHUB_OUTPUT"
    elif [ "$try" != 0 ] && { [ "$code" -eq 124 ] || [ "$code" -eq 137 ]; }; then echo "practice run done"
    elif [ "$code" -eq 124 ] || [ "$code" -eq 137 ]; then echo "status=running" >> "$GITHUB_OUTPUT"
    else exit "$code"; fi
    ;;
  save)
    mkdir -p "$RUNNER_TEMP/save"
    # pax keeps exact file times; without them the next turn starts over.
    tar --format=pax -C build -cf - src | zstd -q -6 -T0 -o "$RUNNER_TEMP/save/src.tar.zst"
    ls -lh "$RUNNER_TEMP/save"; df -h /
    ;;
  load)
    mkdir -p build
    zstd -dc "$RUNNER_TEMP/save/src.tar.zst" | tar -C build -xf -
    rm "$RUNNER_TEMP/save/src.tar.zst"
    (cd build/src && third_party/siso/cipd/siso fs export -C out/Default) > "$RUNNER_TEMP/state.json"
    python3 ci/restore_times.py "$RUNNER_TEMP/state.json"
    rm "$RUNNER_TEMP/state.json"
    # Changes made since that build started go on now, so only they are rebuilt.
    python3 wren/overlay.py build/src
    python3 wren/setup_screen.py build/src
    ;;
esac
