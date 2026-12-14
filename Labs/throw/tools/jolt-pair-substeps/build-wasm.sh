#!/bin/bash
# Builds the lab's jolt.mjs (jolt-physics 1.1.1, wasm-compat, single threaded) with pair substeps:
# JoltPhysics.js at its 1.1.1 commit + joltjs/joltjs-binding.patch, on Jolt 6f8bc72 (1.1.1's Jolt) + jolt/pair-substeps-minilab.patch.
# Needs an Emscripten 6.0.13 environment (the version that built 1.1.1): `source <emsdk>/emsdk_env.sh` first.
#   tools/jolt-pair-substeps/build-wasm.sh [out-dir]      -> <out-dir>/jolt.mjs (then copy it to vendor/jolt.mjs)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$(mkdir -p "${1:-$HERE/build}" && cd "${1:-$HERE/build}" && pwd)
[ -n "${EMSDK:-}" ] || { echo "source emsdk_env.sh (Emscripten 6.0.13) first" >&2; exit 1; }
git clone -q https://github.com/jrouwe/JoltPhysics.js "$OUT/joltjs" && git -C "$OUT/joltjs" checkout -q cccf9d568e8cbae1569ba8e1a24de731591ba0a8
git clone -q https://github.com/jrouwe/JoltPhysics "$OUT/jolt" && git -C "$OUT/jolt" checkout -q 6f8bc72fd5fc6a58a52a7fbfe49ca7b5170b4990
patch -s -p1 -d "$OUT/jolt" < "$HERE/jolt/pair-substeps-minilab.patch"
patch -s -p1 -d "$OUT/joltjs" < "$HERE/joltjs/joltjs-binding.patch"
cp "$HERE/jolt/PairPromotion.h" "$OUT/joltjs/"
cmake -S "$OUT/joltjs" -B "$OUT/build" -DCMAKE_BUILD_TYPE=Distribution -DBUILD_WASM_COMPAT_ONLY=ON -DFETCHCONTENT_SOURCE_DIR_JOLTPHYSICS="$OUT/jolt"
cmake --build "$OUT/build" --target jolt-wasm-compat -j"$(nproc)"
cp "$OUT/joltjs/dist/jolt-physics.wasm-compat.js" "$OUT/jolt.mjs"
sha256sum "$OUT/jolt.mjs"
