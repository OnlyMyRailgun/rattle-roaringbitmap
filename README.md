<p align="center"><img src="docs/assets/mark.svg" width="84" alt=""></p>

<h1 align="center">rattle-roaringbitmap</h1>

<p align="center">
  <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml"><img src="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  · <a href="README.zh-CN.md">中文</a>
  · <a href="bench/README.md">Benchmarks</a>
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
| Public API | Tests cover the switch threshold, counts, directory merges, array search and mixed set operations. An end-to-end correctness proof remains open. | [Native checks](src/main.rt) · [Differential tests](tests/differential.rs) |

**Try breaking a proof.** Change OR to AND and the union contract no longer holds. This animation illustrates the mismatch on eight bits. Run `make rejection` to repeat the actual compiler check on a disposable copy. It also checks that writing every array member to bit zero breaks the packing proof.

![AnTT rejects replacing OR with AND because members present on only one side would disappear.](docs/assets/proof.gif)

## Benchmarks

Median microseconds across nine runs on one Xeon Platinum 8592+ CPU, lower is faster. Each row measures a complete workload. All three implementations receive the same inputs.

| Workload | Rattle | roaring-rs 0.12.0 | CRoaring 5.7.0 |
|---|---:|---:|---:|
| Census · insert 101,212 sorted values | 588.50 | 649.40 | 437.47 |
| Census · 100,000 lookups | 956.56 | 290.00 | 816.66 |
| Census · intersection | 5.75 | 1.85 | 1.22 |
| Sparse · difference | 606.89 | 54.84 | 23.44 |

Sparse difference took about 26× as long as CRoaring on this input. Profiling the sorted-array merge is a priority. See [all five operations, peak process memory and methodology](bench/README.md) or [download the raw samples](bench/samples.csv).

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
| `make check` | Library proofs and typing, native tests, five differential tests with 20,000 mixed operations, and two deliberate proof failures |
| `make release` | Proved native checks with O3 optimization |
| `make bench-smoke` | The proved Rattle benchmark driver on synthetic data, checked against Python sets |
| `make benchmark` | [Full three-way benchmark](bench/README.md#reproduce), with additional C and Rust build dependencies |

The [differential script](scripts/differential.sh) uses rustc to compare the Rust-compatible code with `BTreeSet`. It removes proof annotations in a temporary copy. The library, native tests and Rattle benchmark build directly from the original `.rt` files. For a source-built Rattle checkout, [BUILD.bazel](BUILD.bazel) exposes `//:rattle_roaringbitmap`. [MODULE.bazel](MODULE.bazel) expects upstream at `../rattle`.

This research release supports in-memory 32-bit sets. Run containers, portable serialization, 64-bit keys and explicit SIMD remain future work. Rattle is an unaudited research preview. Read its [threat model](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md) before relying on proofs.

## License

Choose either the [MIT License](LICENSE-MIT) or the [Apache License, Version 2.0](LICENSE-APACHE). The SPDX expression is `MIT OR Apache-2.0`.
