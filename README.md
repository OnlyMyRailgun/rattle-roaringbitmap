<p align="center"><img src="docs/assets/mark.svg" width="84" alt=""></p>

<h1 align="center">rattle-roaringbitmap</h1>

<p align="center">
  <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml"><img src="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  · <a href="README.zh-CN.md">中文</a>
  · <a href="bench/SIMD.md">Benchmarks</a>
  · <a href="proofs/Lib.antt">Proofs</a>
  · <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/releases">Releases</a>
</p>

A 32-bit [Roaring bitmap](https://roaringbitmap.org/) in [Rattle](https://github.com/anthropics/rattle). **AnTT checks that switching between sorted arrays and dense bitmaps preserves every member.** Both conversion loops are part of the implementation used by the library.

## What happens at 4,097?

The high 16 bits of a value select a container. Inside it, a sorted array of 4,096 two-byte values occupies the same payload space as a dense bitmap of 1,024 eight-byte words. One more distinct member triggers a switch. Removing it switches the container back.

![In bucket 42, adding 3 moves the container from a sorted array to a bitmap. Removing 3 reverses the change. Member 5 survives both conversions.](docs/assets/containers.svg)

## Using the library

```rust
use rattle_roaringbitmap::RoaringBitmap;

let mut a = RoaringBitmap::new();
a.insert(42);
a.insert(65_536);
assert!(!a.insert(42));

let mut b = RoaringBitmap::new();
b.insert(42);
b.insert(u32::MAX);

assert_eq!(a.intersection(&b).to_vec(), vec![42u32]);
assert_eq!(a.difference(&b).to_vec(), vec![65_536u32]);
assert_eq!(a.union(&b).len(), 3);
```

`insert` and `remove` report whether membership changed. `contains`, `is_empty` and `len` query the set. A `u64` length can count the entire 32-bit domain. `container_counts()` returns the numbers of array and bitmap containers. Binary operations return new sets. `to_vec()` allocates space for all members in ascending order.

## What AnTT checks

| Scope | Guarantee | Evidence |
|---|---|---|
| Keys and dense operations | Splitting and rejoining keys, word indices, bit masks, boolean set operations and the effect of a single update on every bit | [Contracts](src/word.rt) · [Proofs](proofs/Lib.antt) |
| Array → bitmap | `pack` produces 1,024 words. Membership matches the input even when values repeat or arrive out of order. | [Loop invariants](proofs/Invariants.antt) |
| Bitmap → array | For a full container, `unpack` emits exactly the represented members, strictly increasing and without duplicates. | [Ordering lemmas](specs/Lib.antt) · [Loop proofs](proofs/Lib.antt) |
| Dense SIMD | Each result bit across all 1,024 words satisfies union, intersection or difference for valid dense inputs. | [Kernels](src/container/dense.rt) · [Proof](proofs/Dense.antt) |
| Sparse SIMD | Each lane of the eight-value comparison mask agrees with membership in the other block. Tests cover compaction, block advancement, union and tails. | [Kernels](src/container/sparse.rt) · [Proof](proofs/Sparse.antt) |
| Public API | Tests cover the switch threshold, counts, directory merges, array search and mixed set operations. An end-to-end correctness proof remains open. | [Native checks](src/main.rt) · [Differential tests](tests/differential.rs) |

**Try breaking a proof.** Change OR to AND and the union contract no longer holds. This animation illustrates the mismatch on eight bits. Run `make rejection` to repeat the actual compiler check on a disposable copy. It also checks that writing every array member to bit zero breaks the packing proof.

![AnTT rejects replacing OR with AND because members present on only one side would disappear.](docs/assets/proof.gif)

## Benchmarks

The optimized implementation and v0.1.0 ran on identical inputs in rotating order. Times are median microseconds over 12 rounds on one logical CPU of a Xeon Platinum 8592+. Lower is faster.

| Input | Operation | v0.1.0 | Rattle SIMD | Speedup |
|---|---|---:|---:|---:|
| Sparse | Union | 612.727 | 100.855 | 6.08× |
| Sparse | Intersection | 601.421 | 49.095 | 12.25× |
| Sparse | Difference | 609.556 | 49.620 | 12.28× |
| Census | Union | 5.067 | 3.097 | 1.64× |
| Census | Intersection | 5.795 | 2.208 | 2.62× |
| Census | Difference | 5.856 | 2.202 | 2.66× |

The sparse case uses 128 pairs of 512-element containers with 50% overlap. On sparse difference, CRoaring took 23.434 µs and roaring-rs took 54.967 µs. Very small sets can still be slower than v0.1.0. See the [full comparison, limitations and reproduction commands](bench/SIMD.md) and [raw samples](bench/simd-samples.csv).

## Run the checks

The tested setup uses x86-64 Linux with AVX2, Bash, Make, Python 3, rustc 1.93.1 and the community [rattleup bundle](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496) for upstream [3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). Use the compiler and prebuilt logic only if you trust the publisher. The SHA-256 of the tested `rattle-x86_64-linux.tar.gz` is `fd8940895869c128ae6f43b01366ef292168f139a247633582601b729179fcca`.

From the project root with the extracted bundle in a sibling directory, run

```sh
export RATTLE_HOME="$(realpath ../rattle-x86_64-linux)"
export PATH="$RATTLE_HOME/bin:$PATH"
make check
make release
make bench-smoke
```

[GitHub Actions](.github/workflows/ci.yml) runs those commands sequentially for pull requests and pushes to `main`. The two native builds share an output directory.

| Target | What runs |
|---|---|
| `make check` | Library proofs and typing, native tests, native differential checks including 20,000 mixed operations, and two deliberate proof failures |
| `make release` | Proved native checks with O3 optimization |
| `make bench-smoke` | The proved Rattle benchmark driver on synthetic data, checked against Python sets |
| `make benchmark` | [Full three-way benchmark](bench/README.md#reproduce), with additional C and Rust build dependencies |

The [Rust oracle](tests/differential.rs) records operations and expected results from `BTreeSet`. The [Rattle driver](tests/differential.rt) replays them in a proved O3 build of the library, checking exact members, sorted order, counts and return values. For a source-built Rattle checkout, [BUILD.bazel](BUILD.bazel) exposes `//:rattle_roaringbitmap`. [MODULE.bazel](MODULE.bazel) expects upstream at `../rattle`.

This research release supports in-memory 32-bit sets. Run containers, portable serialization and 64-bit keys remain future work. Rattle is an unaudited research preview. Read its [threat model](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md) before relying on proofs.

## License

Choose either the [MIT License](LICENSE-MIT) or the [Apache License, Version 2.0](LICENSE-APACHE). The SPDX expression is `MIT OR Apache-2.0`.
