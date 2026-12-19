# Benchmark report · v0.1.0

This report records the original release. See the [SIMD comparison](SIMD.md) for a fresh run of v0.1.0 alongside the optimized code.

These measurements compare the Rattle implementation with [roaring-rs 0.12.0](https://github.com/RoaringBitmap/roaring-rs/tree/v0.12.0) and [CRoaring 5.7.0](https://github.com/RoaringBitmap/CRoaring/releases/tag/v5.7.0). They describe two specific workloads on one shared Linux host.

## Results

Median elapsed time in **microseconds**, lower is faster. Insert builds A from empty, one value at a time. Lookup covers **100,000 queries**. Each set operation produces one new set, reads its length and releases it. Difference means A minus B.

| Dataset | Implementation | Insert A | Lookup | Union | Intersection | Difference | Peak RSS (KiB) |
|---|---|---:|---:|---:|---:|---:|---:|
| Census | Rattle | 588.500 | 956.563 | 5.240 | 5.752 | 5.906 | 2,580 |
| Census | roaring-rs | 649.402 | 290.002 | 2.627 | 1.848 | 1.860 | 7,508 |
| Census | CRoaring | 437.468 | 816.661 | 1.647 | 1.217 | 1.100 | 6,696 |
| Sparse | Rattle | 956.675 | 4,012.895 | 610.976 | 601.924 | 606.885 | 2,820 |
| Sparse | roaring-rs | 1,224.334 | 2,370.505 | 104.750 | 51.532 | 54.840 | 7,808 |
| Sparse | CRoaring | 384.425 | 2,678.457 | 85.661 | 27.249 | 23.437 | 7,860 |

Rattle inserted sorted values faster than roaring-rs here. CRoaring led insertion and all three set operations. The largest gap was sparse difference, where Rattle took about 26 times as long as CRoaring. This points to the [sorted array merge](../src/container.rt) as a candidate for profiling.

Peak RSS is the median of GNU time's maximum resident set sizes for whole processes. Each process includes the runtime, input buffers, both operands and temporary allocations. The three drivers load inputs differently. These numbers cannot isolate the memory used by one bitmap.

[Raw timings and checksums](samples.csv) contain one row per operation per measured process. Divide `elapsed_ns` by `repetitions` and 1,000, then take the median across rounds. Peak RSS is repeated across the five rows from a process.

## Reproduce

Use the [Rattle setup](../README.md#run-the-checks) plus GCC, Cargo, GNU time, curl and sha256sum. The first run downloads pinned C sources, Cargo dependencies and the Census archive. Run from the project root.

```sh
make benchmark
```

Results go to `build/bench/samples.csv`. To rerun existing binaries with more repetitions, use `python3 bench/run.py build/bench --rounds 15 --factor 16`. The Rattle-only `make bench-smoke` check uses synthetic data and needs no C or Rust benchmark dependencies.

* **Host.** Intel Xeon Platinum 8592+, Ubuntu 26.04 x86-64, Python 3.14.4. All drivers ran sequentially on CPU 0, the first CPU in the process affinity mask. Other workloads on the host may affect these numbers.
* **Compilers.** [Rattle](build-rattle.sh) at upstream `3237c1496` with `--proved --release`, Rust 1.93.1 with optimization level 3, GCC 15.2.0 with `-O3 -DNDEBUG`. The static CPU target was x86-64-v3. Library runtime dispatch was left enabled. The [baseline build](baselines/build.sh) checks CRoaring source digests and uses the locked Cargo dependencies.
* **Sampling.** One discarded run per implementation and dataset, then nine measured rounds. Each driver starts a fresh process per round. The first implementation rotates each round. Reading the file and preparing the two operands happen before the internal timers. A process times eight builds, eight passes over the queries and 256 repetitions of each binary operation. Each reported time covers one build, one pass or one operation.
* **Validation.** The [runner](run.py) checks every batch's summed cardinalities or hit counts against Python sets. This checks aggregate values. Separate [differential tests](../tests/differential.rs) compare exact sorted members on other cases. CI checks the Rattle driver’s aggregate results on the sparse workload. The three-way comparison runs on demand.

## Inputs

All drivers receive the same little-endian file with three `u32` lengths followed by the sorted values of A and B and a list of queries. Exactly half of the queries sample A and half sample B minus A, with replacement. Python shuffles the queries using a fixed seed. Both builds use ordinary inserts without a bulk loader.

| Dataset | A | B | A ∪ B | A ∩ B | A − B |
|---|---:|---:|---:|---:|---:|
| Census | 101,212 | 72,028 | 137,133 | 36,107 | 65,105 |
| Sparse | 65,536 | 65,536 | 98,304 | 32,768 | 32,768 |

**Census** uses `census-income.csv0.txt` and `census-income.csv33.txt` in the [Roaring real-world corpus](https://github.com/RoaringBitmap/real-roaring-datasets/tree/929d8088817840f43ffaa8592b49373b5a2d43b2). The runner checks the archive digest before reading it. **Sparse** uses 128 shared high keys and 512 lows per key on each side, with 256 lows in common. Its containers stay in array form.

| Generated file | SHA-256 |
|---|---|
| `census.bin` | `35459ebec3e2fa194fb0dc5ba7e06b0a859dfe161a5cdd8c87aea364c5b4871d` |
| `sparse.bin` | `583eb594a662d3e422c80069fcbd26b4d5354b2bc3c0178eb4647453c08db243` |
