#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0

# Build the common executable subset with rustc for comparison with BTreeSet.
# Only the native Rattle build reads the contracts and checks the proofs.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

for src in src/{lib,bitmap,container,word}.rt; do
    module=$(basename "$src" .rt)
    sed -e '/^#!\[dialect(Rust)\]$/d' \
        -e '/^#\[total\]$/d' \
        -e '/^ghost { .* };$/d' \
        -e '/^    ensures membership { .* }$/d' \
        -e '/^    panics_only_if { .* }$/d' \
        -e '/^    ensures { .* }$/d' "$src" > "$work/$module.rs"
done
rustc --edition=2021 --crate-type lib --crate-name rattle_roaringbitmap \
    -C opt-level=2 -C overflow-checks=yes "$work/lib.rs" --out-dir "$work"
rustc --edition=2021 --test tests/differential.rs \
    --extern "rattle_roaringbitmap=$work/librattle_roaringbitmap.rlib" \
    -C opt-level=2 -C overflow-checks=yes -o "$work/differential"
"$work/differential" "$@"
