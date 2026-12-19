#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."
out=${1:?pass the output directory}
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R src proofs specs "$work/"
cp bench/rattle.rt "$work/src/main.rt"
XDG_CACHE_HOME="$work/cache" rattle-run --threads "${THREADS:-3}" --name rattle_roaringbitmap \
    --proved --release --build-only -o "$out/rattle" "$work" >/dev/null
