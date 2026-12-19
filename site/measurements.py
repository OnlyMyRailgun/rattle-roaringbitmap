#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Validate the published SIMD benchmark and compute per-workload medians."""

import csv
import json
from pathlib import Path
from statistics import median

DRIVERS = ("rattle", "roaring-rs", "croaring", "baseline")
REPETITIONS = {"insert": 8, "contains": 8, "union": 256, "intersection": 256, "difference": 256}
# Cardinalities from bench/README.md. Exactly half of the 100,000 queries hit.
EXPECTED = {
    "census": dict(insert=101212, contains=50000, union=137133, intersection=36107, difference=65105),
    "sparse": dict(insert=65536, contains=50000, union=98304, intersection=32768, difference=32768),
}


def load_samples(csv_path: Path) -> dict:
    """Return median microseconds indexed by case, operation and driver."""
    groups = {(case, op, driver): {} for case in EXPECTED for op in REPETITIONS for driver in DRIVERS}
    with csv_path.open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        for row in rows:
            where = f"{csv_path}:{rows.line_num}"
            try:
                key = row["case"], row["op"], row["driver"]
                times = groups[key]
                case, op, _ = key
                run = int(row["round"])
                reps = int(row["repetitions"])
                total = int(row["sum"])
                elapsed = int(row["elapsed_ns"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{where}: invalid measurement") from exc
            if not 1 <= run <= 12 or run in times:
                raise ValueError(f"{where}: invalid or duplicate round {run} for {key}")
            if reps != REPETITIONS[op] or elapsed <= 0:
                raise ValueError(f"{where}: invalid repetitions or elapsed time")
            if total != EXPECTED[case][op] * reps:
                raise ValueError(f"{where}: wrong checksum for {key}")
            times[run] = elapsed / reps / 1000

    result = {}
    # The 40 groups must each contain 12 distinct rounds, giving exactly 480 rows.
    for (case, op, driver), times in groups.items():
        if len(times) != 12:
            raise ValueError(f"{csv_path}: expected 12 rounds for {case}/{op}/{driver}, got {len(times)}")
        result.setdefault(case, {}).setdefault(op, {})[driver] = round(median(times.values()), 3)
    return result


if __name__ == "__main__":
    samples = Path(__file__).resolve().parents[1] / "bench" / "simd-samples.csv"
    print(json.dumps(load_samples(samples), indent=2))
