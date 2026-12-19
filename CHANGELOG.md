# Changelog

## 0.1.0 · 2026-12-19

The first release of **rattle-roaringbitmap** implements in-memory sets of 32-bit integers in Rattle.

- Insert, remove, query and enumerate members. Compute unions, intersections and differences across sorted arrays and bitmap containers.
- At 4,097 members a container switches to a bitmap. At 4,096 it switches back. AnTT checks that the actual conversion loops preserve membership and that the resulting array is strictly increasing.
- Run `make check` to verify library proofs, exercise native code, compare against Rust's BTreeSet and check that two deliberately incorrect implementations fail their proofs.
- Run `make benchmark` to compare Rattle, roaring-rs and CRoaring on Census Income and synthetic sparse sets. The [report](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.1.0/bench/README.md) includes reproduction instructions, timing data and process memory measurements.

This is a research release for x86-64 Linux with AVX2. Proof coverage is partial. The directory, array search, cardinality tracking and public set operations still rely on tests for functional correctness. Portable serialization, run containers and 64-bit keys are outside this release.

[English guide](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.1.0/README.md) · [中文说明](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/blob/v0.1.0/README.zh-CN.md) · MIT OR Apache-2.0
