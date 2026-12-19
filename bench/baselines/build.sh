#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0
set -euo pipefail

if [[ $# != 1 || $1 != /* ]]; then
    echo "usage: $0 ABSOLUTE_BUILD_DIR" >&2
    exit 2
fi
out=$1
mkdir -p "$out"
cd "$(dirname "$0")"

# The official amalgamation is self-contained. For offline builds supply the
# two release files via CROARING_SOURCE_DIR and use a populated Cargo cache.
src=${CROARING_SOURCE_DIR:-"$out"}
release=https://github.com/RoaringBitmap/CRoaring/releases/download/v5.7.0
for file in roaring.c roaring.h; do
    if [[ ! -f "$src/$file" && -z ${CROARING_SOURCE_DIR:-} ]]; then
        curl -fsSL --retry 3 "$release/$file" -o "$src/$file.tmp"
        mv "$src/$file.tmp" "$src/$file"
    fi
done
(cd "$src" && sha256sum -c - <<'SUMS'
7b7473470c0ae857e19ab93282d822bb160ab1e70e4ff9c15be1f8bf159a0209  roaring.c
fc0eb16eaef04388145276a43757e028c96365846fa2dbda159528a8d4a60782  roaring.h
SUMS
)
gcc -std=c11 -O3 -DNDEBUG -march=x86-64-v3 -I"$src" \
    croaring.c "$src/roaring.c" -o "$out/croaring"
RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release --locked \
    --jobs 1 --target-dir "$out/target"
cp "$out/target/release/roaring-rs" "$out/roaring-rs"
