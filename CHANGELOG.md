# Changelog

## 0.3.0 · Unreleased

- Read and write the standard 32-bit Roaring portable format with `serialize`, `serialized_size`, `deserialize` and `deserialize_prefix`. Errors use the public `DecodeError` type.
- Add opt-in run compression, interval edits and set operations across array, bitmap and run containers. Use `run_container_count` alongside the existing two-value `container_counts`.
- Extend AnTT proofs to sparse lane compaction, duplicate suppression, the eight-lane merge network, run-to-bitmap conversion, header arithmetic and portable integer reads. Full API and codec correctness remain open.
- Add `make interop` for C, Rust and Java interoperability, plus native tests covering the entire 32-bit domain and five proof rejection cases.

## 0.2.0 · 2026-12-19

[PR #1](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/pull/1) speeds up set operations with AVX2 while keeping the public API and x86-64-v3 target unchanged.

- Sparse containers use an eight-lane comparison mask for intersection and difference, and a bitonic merge for union. Dense containers process four 64-bit words at a time.
- AnTT checks the sparse match mask and the membership result at all 65,536 positions of a dense container. The sparse merge, compaction, padding and outer directory still rely on tests for functional correctness.
- The differential suite now replays Rust `BTreeSet` fixtures in an optimized Rattle executable built with proof checking enabled. It covers all 256 selection masks, unequal tails and the 4,096/4,097 transition.

### Performance

Median time per operation in microseconds over 12 rounds on one Xeon Platinum 8592+ logical CPU. The sparse workload uses 128 pairs of 512-element containers with 50% overlap.

| Sparse operation | v0.1.0 | v0.2.0 | Speedup |
|---|---:|---:|---:|
| Union | 612.727 | 100.855 | 6.08× |
| Intersection | 601.421 | 49.095 | 12.25× |
| Difference | 609.556 | 49.620 | 12.28× |

Some one- and two-element inputs were slower. Census insertion took about 5% longer in this run. The [benchmark report](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.2.0/bench/SIMD.md) includes C and Rust comparisons, memory measurements and reproduction steps.

This research release requires x86-64 Linux with AVX2. Full public API correctness remains open.

[English guide](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.2.0/README.md) · [中文说明](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.2.0/README.zh-CN.md) · [All changes](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/compare/v0.1.0...v0.2.0) · MIT OR Apache-2.0

## 0.1.0 · 2026-12-19

The first release of **rattle-roaringbitmap** implements in-memory sets of 32-bit integers in Rattle.

- Insert, remove, query and enumerate members. Compute unions, intersections and differences across sorted arrays and bitmap containers.
- At 4,097 members a container switches to a bitmap. At 4,096 it switches back. AnTT checks that the actual conversion loops preserve membership and that the resulting array is strictly increasing.
- Run `make check` to verify library proofs, exercise native code, compare against Rust's BTreeSet and check that two deliberately incorrect implementations fail their proofs.
- Run `make benchmark` to compare Rattle, roaring-rs and CRoaring on Census Income and synthetic sparse sets. The [report](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.1.0/bench/README.md) includes reproduction instructions, timing data and process memory measurements.

This is a research release for x86-64 Linux with AVX2. Proof coverage is partial. The directory, array search, cardinality tracking and public set operations still rely on tests for functional correctness. Portable serialization, run containers and 64-bit keys are outside this release.

[English guide](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.1.0/README.md) · [中文说明](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.1.0/README.zh-CN.md) · MIT OR Apache-2.0
