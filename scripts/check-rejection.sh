#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0

# Each mutation must fail in its own proof. A missing compiler or syntax
# error should never count as a successful negative test.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R src proofs specs "$work/"

check_rejection() {
    local name=$1 change=$2 rule=$3 witness=$4
    sed "$change" src/word.rt > "$work/src/word.rt"
    if cmp -s src/word.rt "$work/src/word.rt"; then
        echo "The mutation no longer matches $name" >&2
        exit 1
    fi
    if XDG_CACHE_HOME="$work/cache" rattle-run --threads "${THREADS:-3}" --proved \
            --name rattle_roaringbitmap --build-only "$work" > "$work/log" 2>&1; then
        echo "The compiler accepted a broken $name" >&2
        exit 1
    fi
    if ! grep -Fq "$rule" "$work/log" || ! grep -Fq "$witness" "$work/log"; then
        cat "$work/log" >&2
        exit 1
    fi
    echo "AnTT rejected the mutation in $name"
}

check_rejection word::union 's/^    a | b$/    a \& b/' 'word-union-returns' 'bit_and'
check_rejection word::pack 's/^        set(&mut words, x);$/        set(\&mut words, 0);/' \
    'k.set.ensures.membership' 'in_array'
