#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0

# Deliberately break the union kernel in a disposable copy. A compile error
# elsewhere (including a missing compiler) must not count as a rejection.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R src proofs specs "$work/"
sed -i 's/^    a | b$/    a \& b/' "$work/src/word.rt"
if cmp -s src/word.rt "$work/src/word.rt"; then
    echo "The mutation no longer matches the union implementation" >&2
    exit 1
fi
if XDG_CACHE_HOME="$work/cache" rattle-run --threads "${THREADS:-3}" --proved \
        --name rattle_roaringbitmap --build-only "$work" > "$work/log" 2>&1; then
    echo "The compiler accepted a broken union" >&2
    exit 1
fi
if ! grep -q 'word-union-returns' "$work/log" || ! grep -q 'bit_and' "$work/log"; then
    cat "$work/log" >&2
    exit 1
fi
echo "AnTT rejected AND in place of OR in word::union"
