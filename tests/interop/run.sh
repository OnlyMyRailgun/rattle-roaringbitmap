#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0
set -euo pipefail

if [[ $# != 1 || ( $1 != --reference-only && ( $1 != /* || ! -x $1 ) ) ]]; then
    echo "usage: $0 ABSOLUTE_RATTLE_EXECUTABLE | --reference-only" >&2
    exit 2
fi
if ! command -v javac >/dev/null || ! command -v java >/dev/null; then
    echo "Install a JDK (tested with 21) and add java and javac to PATH." >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
build=${INTEROP_BUILD_DIR:-"$root/build/interop"}
mkdir -p "$build/cargo"

fetch() {
    local target=$1 url=$2 sha=$3
    if [[ ! -f "$target" ]]; then
        curl -fsSL --retry 3 "$url" -o "$target.tmp"
        mv "$target.tmp" "$target"
    fi
    echo "$sha  $target" | sha256sum -c -
}

src=${CROARING_SOURCE_DIR:-"$root/build/bench"}
mkdir -p "$src"
release=https://github.com/RoaringBitmap/CRoaring/releases/download/v5.7.0
fetch "$src/roaring.c" "$release/roaring.c" 7b7473470c0ae857e19ab93282d822bb160ab1e70e4ff9c15be1f8bf159a0209
fetch "$src/roaring.h" "$release/roaring.h" fc0eb16eaef04388145276a43757e028c96365846fa2dbda159528a8d4a60782
gcc -std=c11 -I"$src" "$here/portable.c" "$src/roaring.c" -o "$build/croaring"

# Reuse the benchmark crate's exact manifest and lockfile with a different driver.
cp "$root"/bench/baselines/Cargo.{toml,lock} "$build/cargo/"
cp "$here/portable.rs" "$build/cargo/roaring.rs"
cargo build --locked --manifest-path "$build/cargo/Cargo.toml" --target-dir "$build/target"

jar=${ROARING_JAR:-"$build/RoaringBitmap-1.7.0.jar"}
maven=https://repo.maven.apache.org/maven2/org/roaringbitmap/RoaringBitmap/1.7.0
fetch "$jar" "$maven/RoaringBitmap-1.7.0.jar" 8aad2027092929c40274822f29cf6e459e89458b47884717641185123e862a0e
javac -cp "$jar" -d "$build" "$here/Portable.java"

spec=https://raw.githubusercontent.com/RoaringBitmap/RoaringFormatSpec/e7b5d62c8c0535b469a5831b392c3d8bc7c7dfba/testdata
fetch "$build/bitmapwithoutruns.bin" "$spec/bitmapwithoutruns.bin" d719ae2e0150a362ef7cf51c361527585891f01460b1a92bcfb6a7257282a442
fetch "$build/bitmapwithruns.bin" "$spec/bitmapwithruns.bin" 1f1909bfdd354fa2f0694fe88b8076833ca5383ad9fc3f68f2709c84a2ab70e3
python3 "$here/check.py" "$build" "$jar" "$1"
