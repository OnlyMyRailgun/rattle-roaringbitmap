#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Rust builds only the independent oracle. Replay it in the optimized Rattle build.
rustc --edition=2021 -C opt-level=2 -C overflow-checks=yes tests/differential.rs -o "$work/oracle"
"$work/oracle" > "$work/cases"
./scripts/build-driver.sh tests/differential.rt "$work/replay"
"$work/replay" "$work/cases"
