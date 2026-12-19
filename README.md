# rattle-roaringbitmap

[![CI](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml)

A 32-bit [Roaring bitmap](https://roaringbitmap.org/) in [Rattle](https://github.com/anthropics/rattle), with machine-checked AnTT proofs for the dense bit operations. [中文说明](README.zh-CN.md)

A bitmap stores unsigned integers in ascending order without duplicates. The high 16 bits select a container. Up to 4,096 low values fit in a sorted array of `u16`. Adding the 4,097th value switches that container to 1,024 `u64` words. Removing a value switches it back at 4,096. Empty containers disappear.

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

`insert` and `remove` report whether membership changed. `contains`, `is_empty` and `len` query the set. The length is a `u64` so the full 32-bit domain fits. `container_counts()` returns the number of array and bitmap containers, in that order. Binary operations return new sets. `to_vec()` allocates space for every member.

## Run the checks

[GitHub Actions](.github/workflows/ci.yml) runs `make check` and then `make release` on pull requests and pushes to `main`. You can also start a run from the Actions tab.

The tested setup uses x86-64 Linux with AVX2, Bash, Make, Python 3, rustc 1.93.1, and the community [rattleup bundle](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496) for upstream [3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). The bundle contains a compiler and prebuilt logic. Use it only if you trust its publisher. The SHA-256 of the tested `rattle-x86_64-linux.tar.gz` was `fd8940895869c128ae6f43b01366ef292168f139a247633582601b729179fcca`.

From the project root, with the extracted bundle next to this directory, run

```sh
export RATTLE_HOME="$(realpath ../rattle-x86_64-linux)"
export PATH="$RATTLE_HOME/bin:$PATH"
make check
make release
```

| Target | What runs |
| --- | --- |
| `make library` | Rattle's interface, bodies, theorem and typing steps on [src/lib.rt](src/lib.rt) with the bundle's dependency lists |
| `make native` | A proved build of [src/main.rt](src/main.rt) and native assertions, including all 65,536 positions of the highest block |
| `make differential` | Five deterministic tests against Rust's `BTreeSet`, including 20,000 mixed operations and repeated container switches |
| `make rejection` | Replaces OR with AND in a temporary copy and checks that the proof of union fails for the expected reason |
| `make release` | The same proved native checks with O3 optimization |

`make check` runs the first four targets. Set `THREADS=2` to change the default of three compiler threads. Run the two native targets sequentially because the runner reuses their build directory.

Only the differential tests need rustc. [Their script](scripts/differential.sh) copies the Rust-compatible source into a temporary directory and removes the dialect marker and proof annotations. This lets the test oracle use Rust's standard library. The original `.rt` files go directly to Rattle for the library and native builds.

For a source-built Rattle checkout, [BUILD.bazel](BUILD.bazel) exposes `//:rattle_roaringbitmap`. [MODULE.bazel](MODULE.bazel) expects the upstream repository at `../rattle`. The Make targets use the prebuilt bundle independently of Bazel.

## What the proofs cover

* [src/word.rt](src/word.rt) specifies splitting and rejoining keys, word indices, masks, membership, and the effect of each word operation on every bit. The contracts for `has`, `set` and `clear` refer to the actual word slice. They allow a panic only for a slice shorter than 1,024 words. On return, setting or clearing one value preserves membership of every other value.
* [proofs/Lib.antt](proofs/Lib.antt) discharges those implementation obligations with AnTT lemmas and the standard tactics.
* [specs/Lib.antt](specs/Lib.antt) proves the set laws in a mathematical model and shows that packing an array and unpacking a bitmap preserve membership over the 16-bit domain.

The directory merge, array search, cardinality bookkeeping and conversion loops are tested. The proof connecting the complete public API to the model remains open. This release covers in-memory array and bitmap containers. Run containers, portable serialization, 64-bit keys and explicit SIMD are outside the current scope.

Rattle is an unaudited research preview. Its [threat model](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md) documents the trusted components and known limitations. Use this project for experiments.

## License

You may use this project under either the [MIT License](LICENSE-MIT) or the [Apache License, Version 2.0](LICENSE-APACHE), at your option.

SPDX expression `MIT OR Apache-2.0`
