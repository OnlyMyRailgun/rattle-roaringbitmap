#!/usr/bin/env bash
# SPDX-License-Identifier: MIT OR Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."
exec ./scripts/build-driver.sh bench/rattle.rt "${1:?pass the output directory}/rattle"
