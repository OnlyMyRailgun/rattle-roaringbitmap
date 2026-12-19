#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Run fresh processes on the same inputs. Timings come from inside each driver."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import random
import shutil
import statistics
import struct
import subprocess
import sys
import zipfile

DATA = "https://raw.githubusercontent.com/RoaringBitmap/real-roaring-datasets/929d8088817840f43ffaa8592b49373b5a2d43b2/census-income.zip"
SHA256 = "dee51384493553b393d0fb50d0d6db9d41c7292dbc54b6a34fd3cfd5413a2326"
DRIVERS = ["rattle", "roaring-rs", "croaring"]
OPS = ["insert", "contains", "union", "intersection", "difference"]


def census(archive):
    if not archive.exists():
        tmp = archive.with_suffix(".tmp")
        subprocess.run(["curl", "-fsSL", "--retry", "3", DATA, "-o", tmp], check=True)
        tmp.replace(archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError(f"Wrong SHA-256 for {archive}")
    with zipfile.ZipFile(archive) as z:
        return [list(map(int, z.read(f"census-income.csv{i}.txt").split(b",")))
                for i in (0, 33)]


def sparse():
    rng = random.Random(321)
    left, right = [], []
    for key in range(128):
        lows = rng.sample(range(65536), 768)
        prefix = (key * 509) << 16
        left.extend(prefix | x for x in sorted(lows[:512]))
        right.extend(prefix | x for x in sorted(lows[256:]))
    return left, right


def prepare(path, left, right):
    a, b = set(left), set(right)
    if sorted(a) != left or sorted(b) != right:
        raise ValueError("Expected distinct, sorted keys")
    # Misses use keys from the same data distribution as hits.
    rng = random.Random(2026)
    queries = rng.choices(left, k=50000) + rng.choices(sorted(b - a), k=50000)
    rng.shuffle(queries)
    groups = [left, right, queries]
    with path.open("wb") as f:
        f.write(struct.pack("<3I", *map(len, groups)))
        for group in groups:
            f.write(struct.pack(f"<{len(group)}I", *group))
    print(f"{path.stem}: A={len(a)}, B={len(b)}, Q={len(queries)}, "
          f"SHA-256 {hashlib.sha256(path.read_bytes()).hexdigest()}", flush=True)
    return dict(zip(OPS, (len(a), sum(x in a for x in queries),
                          len(a | b), len(a & b), len(a - b))))


def measure(driver, path, factor, oracle, timer):
    cmd = [driver, path, str(factor)]
    rss = path.with_suffix(".rss")
    if timer:
        cmd = [timer, "-f", "%M", "-o", rss, *cmd]
    lines = subprocess.check_output(cmd, text=True).splitlines()
    if [line.split()[0] for line in lines] != OPS:
        raise RuntimeError(f"Unexpected output from {driver}: {lines}")
    result = {}
    for line in lines:
        op, ns, total = line.split()
        reps = factor if op in ("insert", "contains") else 32 * factor
        if int(total) != oracle[op] * reps or int(ns) <= 0:
            raise RuntimeError(f"{driver.name} {path.stem}: {line}, expected sum {oracle[op] * reps}")
        result[op] = (int(ns), reps, int(total))
    return result, int(rss.read_text()) if timer else 0


def benchmark(out, rounds, factor, baseline=None):
    drivers = {name: out / name for name in DRIVERS}
    if baseline:
        drivers["baseline"] = baseline.resolve()
    order = list(drivers)
    timer = shutil.which("time")
    if not timer:
        sys.exit("Install GNU time to measure peak RSS.")
    samples = []
    for case, inputs in [("census", census(out / "census-income.zip")), ("sparse", sparse())]:
        path = out / (case + ".bin")
        oracle = prepare(path, *inputs)
        for i in range(rounds + 1):
            # Discard a warm-up run and rotate starting order between rounds.
            k = i % len(order)
            for name in order[k:] + order[:k]:
                results, rss = measure(drivers[name], path, factor, oracle, timer)
                if i:
                    for op, (ns, reps, total) in results.items():
                        samples.append((case, i, name, op, ns, reps, total, rss))
        print("median per workload (microseconds), median peak process RSS (KiB)")
        print(f"{'driver':12}", *(f"{op:>12}" for op in OPS), "     RSS")
        for name in drivers:
            rows = [s for s in samples if s[0] == case and s[2] == name]
            times = [statistics.median(s[4] / s[5] / 1000 for s in rows if s[3] == op)
                     for op in OPS]
            print(f"{name:12}", *(f"{t:12.3f}" for t in times),
                  f"{statistics.median(s[7] for s in rows):8.0f}", flush=True)
    with (out / "samples.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("case round driver op elapsed_ns repetitions sum peak_rss_kib".split())
        writer.writerows(samples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="directory holding the compiled drivers")
    parser.add_argument("--rounds", type=int, default=9)
    parser.add_argument("--factor", type=int, default=8)
    parser.add_argument("--baseline", type=Path, help="include an older compiled driver in the rotation")
    parser.add_argument("--smoke", action="store_true", help="only check Rattle on synthetic input")
    args = parser.parse_args()
    if args.rounds < 1 or not 1 <= args.factor <= 10000:
        parser.error("rounds must be positive and factor must be in 1..10000")
    out = args.out.resolve()
    if args.smoke:
        path = out / "sparse.bin"
        measure(out / "rattle", path, 1, prepare(path, *sparse()), None)
        print("Rattle benchmark checksums passed")
    else:
        cpu = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpu})
        print(f"CPU {cpu}, {args.rounds} measured rounds, factor {args.factor}")
        benchmark(out, args.rounds, args.factor, args.baseline)
