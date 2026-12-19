#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0
# Build a proof-checked optimized executable with the same modules and
# contracts as the library, replacing only the native test entry point.
set -euo pipefail
cd "$(dirname "$0")/.."
entry=${1:?pass a driver source path}
output=${2:?pass the executable path}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$(dirname "$output")"
cp -R src proofs specs "$work/"
cp "$entry" "$work/src/main.rt"
XDG_CACHE_HOME="$work/cache" rattle-run --threads "${THREADS:-3}" --name rattle_roaringbitmap \
    --proved --release --build-only -o "$output" "$work" >/dev/null
