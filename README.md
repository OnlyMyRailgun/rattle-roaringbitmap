<p align="center"><img src="docs/assets/mark.svg" width="84" alt=""></p>

<h1 align="center">rattle-roaringbitmap</h1>

<p align="center">
  <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml"><img src="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  · <a href="README.zh-CN.md">中文</a>
  · <a href="https://onlymyrailgun.github.io/rattle-roaringbitmap/">Website</a>
  · <a href="https://onlymyrailgun.github.io/rattle-roaringbitmap/article.html">Article</a>
  · <a href="#benchmarks">Benchmarks</a>
  · <a href="#using-the-library">Usage</a>
  · <a href="#portable-storage">Portable format</a>
  · <a href="#what-antt-checks">Proofs</a>
  · <a href="#run-the-checks">Setup</a>
  · <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/releases">Releases</a>
</p>

An in-memory set of unsigned 32-bit integers built with [Rattle](https://github.com/anthropics/rattle). It uses [Roaring bitmaps](https://roaringbitmap.org/) to store sparse and dense ranges and AVX2 to compute unions, intersections and differences.

**Switching between sorted arrays and bitmaps preserves every member.** [AnTT](https://github.com/anthropics/rattle/tree/main/antt) checks this property on both conversion loops, along with [selected SIMD operations](#what-antt-checks).

Research software for **x86-64 Linux with AVX2**. The **v0.3.0 development branch** adds [portable serialization and run containers](docs/portable.md). 64-bit keys are outside this release.

## Benchmarks

On the sparse workload, **Rattle v0.2.0 was slightly faster than Rust’s [roaring-rs 0.12.0](https://github.com/RoaringBitmap/roaring-rs/tree/v0.12.0)** on union, intersection and difference. The C library [CRoaring 5.7.0](https://github.com/RoaringBitmap/CRoaring/releases/tag/v5.7.0) led all three on both datasets. The Rust library had the fastest lookups.

All four binaries ran on identical inputs in rotating order on one logical CPU of a Xeon Platinum 8592+. Times are **median microseconds over 12 rounds**. Lower is faster. Bold marks the fastest time in each row. Speedup is the ratio of the two Rattle times (v0.1.0 ÷ v0.2.0).

| Workload | Rattle v0.2.0 | Rust | C | Rattle v0.1.0 | Speedup |
|---|---:|---:|---:|---:|---:|
| Sparse · union | 100.855 | 105.177 | **85.600** | 612.727 | 6.08× |
| Sparse · intersection | 49.095 | 51.994 | **27.392** | 601.421 | 12.25× |
| Sparse · difference | 49.620 | 54.967 | **23.434** | 609.556 | 12.28× |
| Sparse · insert | 956.959 | 1,250.285 | **380.718** | 955.954 | 1.00× |
| Sparse · lookup | 4,020.900 | **2,376.776** | 2,681.230 | 4,015.960 | 1.00× |
| Census · union | 3.097 | 2.643 | **1.644** | 5.067 | 1.64× |
| Census · intersection | 2.208 | 1.846 | **1.199** | 5.795 | 2.62× |
| Census · difference | 2.202 | 1.863 | **1.090** | 5.856 | 2.66× |
| Census · insert | 598.463 | 664.727 | **439.242** | 570.043 | 0.95× |
| Census · lookup | 951.191 | **289.443** | 815.355 | 953.539 | 1.00× |

- **Sparse** uses 128 pairs of 512-element containers with 50% overlap. **Census** uses two sets from the [Census Income corpus](bench/README.md#inputs).
- Insert builds a set from 65,536 sorted values for Sparse and 101,212 for Census. Lookup covers 100,000 queries with 50% hits. Each binary operation builds and releases one result. Difference is A minus B.
- Sparse difference fell from 609.556 to 49.620 µs, a **12.28× speedup**. Census insertion took about 5% longer. A separate size sweep also found slowdowns for some one- and two-element inputs.

[Reproduce the 12-round comparison](bench/SIMD.md#reproduce) · [480 raw measurements](bench/simd-samples.csv) · [Memory use and limitations](bench/SIMD.md#measurements)

## Using the library

This `.rt` program uses Rattle’s Rust dialect. In this Bazel workspace, add [`//:rattle_roaringbitmap`](BUILD.bazel) to your target’s `deps`. [MODULE.bazel](MODULE.bazel) expects the upstream Rattle checkout at `../rattle`.

With the prebuilt toolchain, follow [setup](#run-the-checks) and run `make native` to try the [included examples](src/main.rt).

```rust
#![dialect(Rust)]
use rattle_roaringbitmap::RoaringBitmap;

fn main() {
    let mut a = RoaringBitmap::new();
    a.insert(42);
    a.insert(65_536);
    assert!(!a.insert(42));

    let mut b = RoaringBitmap::new();
    b.insert(42);
    b.insert(u32::MAX);

    assert_eq!(a.intersection(&b).to_vec(), vec![42u32]);
    assert_eq!(a.difference(&b).to_vec(), vec![65_536u32]);
    assert_eq!(a.union(&b).to_vec(), vec![42u32, 65_536, u32::MAX]);
}
```

`insert` and `remove` return whether the set changed. Use `contains`, `is_empty` and `len` to query it. The length is a `u64` so it can count the entire 32-bit domain. Set operations return new bitmaps. `to_vec()` allocates an array of all members in ascending order.

## What happens at 4,097?

With default insertion, the high 16 bits select a container. The low 16 bits identify a member within it. In one container, 4,096 two-byte values take 8 KiB of payload, the same as a bitmap of 1,024 eight-byte words. Inserting the 4,097th distinct value switches that container to a bitmap. Removing it switches back to an array. `container_counts()` returns the number of array containers followed by the number of bitmap containers.

![In bucket 42, inserting 3 switches the array to a bitmap. Removing 3 reverses the change. Member 5 survives both conversions.](docs/assets/containers.svg)

## Portable storage

Call `run_optimize()` to compress consecutive values, then `serialize()` to write a [portable Roaring record](docs/portable.md). One complete 16-bit block shrinks from 8,208 bytes to 15. An alternating sequence stays at 8,208 bytes. The choice depends on the distribution of values. `container_counts()` still counts just arrays and bitmaps. Use `run_container_count()` for the third representation.

```rust
let mut ids = RoaringBitmap::new();
for x in 0u32..65_536 {
    ids.insert(x);
}
assert!(ids.run_optimize());
let bytes = ids.serialize();
assert_eq!(bytes.len(), 15);
let restored = RoaringBitmap::deserialize(&bytes).unwrap();
assert_eq!(restored.len(), 65_536);
```

Use `deserialize_prefix` to read concatenated records. The [interop tests](tests/interop/check.py) exchange portable records with CRoaring, roaring-rs and Java RoaringBitmap.

## What AnTT checks

| Code | Machine-checked property | Evidence |
|---|---|---|
| Keys and words | Splitting and rejoining keys, indices, masks and the effect of a single update on every bit | [Contracts](src/word.rt) · [Proofs](proofs/Lib.antt) |
| Array → bitmap | `pack` produces 1,024 words and preserves membership even for unsorted or repeated values | [Loop invariants](proofs/Invariants.antt) |
| Bitmap → array | `unpack` reads the 1,024 words and emits exactly the represented values in strictly increasing order | [Ordering lemmas](specs/Lib.antt) · [Loop proofs](proofs/Lib.antt) |
| Dense SIMD | For two valid bitmap containers, all 65,536 output bits follow the selected set operation | [Code](src/container/dense.rt) · [Proof](proofs/Dense.antt) |
| Sparse SIMD | Each of the eight mask bits says whether the corresponding value appears in the other block | [Code](src/container/sparse.rt) · [Proof](proofs/Sparse.antt) |
| Sparse output | The shuffle retains the selected prefix in order. The emitter drops adjacent duplicates. The eight-lane merge network preserves sorted order and multiplicities for sorted inputs. | [Compaction](proofs/Compact.antt) · [Merge](proofs/Merge.antt) |
| Runs and portable data | Interval-to-bitmap membership, the offset rule, header size and little-endian reads | [Runs](proofs/Runs.antt) · [Reads](proofs/Portable.antt) |

An end-to-end proof of the public API remains open. [Native tests](src/main.rt) and [differential tests](tests/differential.rt) cover the switch threshold, counts, directory merges, block advancement, tails, mixed operations, run edits and the complete portable codec. Rattle is an unaudited research preview with [known limitations](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md).

**Try breaking a proof.** Run `make rejection`. The test changes OR to AND in a temporary copy, then checks that AnTT rejects the broken union. It also checks that writing every array member to bit zero breaks the packing proof.

![AND drops values present on only one side, so AnTT rejects this implementation of union.](docs/assets/proof.gif)

## Run the checks

Use Bash, Make and Python 3 on x86-64 Linux with AVX2. The differential test also uses rustc (tested with 1.93.1). The [CI workflow](.github/workflows/ci.yml) uses a community [rattleup bundle](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496) for [Rattle 3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). Use it only if you trust the publisher.

<details>
<summary>Verify and extract the prebuilt toolchain</summary>

Download `rattle-x86_64-linux.tar.gz` from the linked release into the parent directory of this checkout. From that parent directory, run

```sh
echo 'fd8940895869c128ae6f43b01366ef292168f139a247633582601b729179fcca  rattle-x86_64-linux.tar.gz' | sha256sum -c - &&
  tar -xzf rattle-x86_64-linux.tar.gz
```

</details>

With the extracted `rattle-x86_64-linux` directory alongside this repository, run these commands sequentially from the project root.

```sh
export RATTLE_HOME="$(realpath ../rattle-x86_64-linux)"
export PATH="$RATTLE_HOME/bin:$PATH"
make check
make release
make bench-smoke
```

| Target | What runs |
|---|---|
| `make native` | Build and run the [native checks](src/main.rt) with proof checking enabled |
| `make check` | Library proofs and typing, native checks, differential tests including 20,000 mixed operations, and five deliberate proof failures |
| `make release` | Repeat the native checks with O3 optimization |
| `make bench-smoke` | Compare the Rattle benchmark’s summed cardinalities and hit counts with Python sets on synthetic sparse data |
| `make interop` | [Exchange portable records](docs/portable.md#reproduce-the-checks) with C, Rust and Java, including the official reference files |
| `make benchmark` | Run Rattle, Rust and C for nine rounds by default. See [benchmark requirements](bench/SIMD.md#reproduce) for the extra dependencies. |

The [Rust oracle](tests/differential.rs) uses `BTreeSet` to generate expected results. The [Rattle driver](tests/differential.rt) replays operations in an optimized build with proof checking enabled and compares the exact members, order, counts and return values.

To reproduce the table above, use a v0.2.0 Git checkout that includes the `v0.1.0` tag and follow the [four-binary instructions](bench/SIMD.md#reproduce).

## License

Choose either the [MIT License](LICENSE-MIT) or the [Apache License, Version 2.0](LICENSE-APACHE). The SPDX expression is `MIT OR Apache-2.0`.
