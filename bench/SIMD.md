# Set operations on x86-64 with AVX2

The [raw measurements](simd-samples.csv) compare the new code with a separate build of [v0.1.0](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/tree/v0.1.0), roaring-rs 0.12.0 and CRoaring 5.7.0. Both Rattle drivers used `--proved --release`. The public API and the benchmark workloads are unchanged.

## Measurements

Times are **median microseconds** per workload. Speedup is the v0.1.0 median divided by the optimized median. Each operation materializes its result. Insert builds the entire left set and lookup runs 100,000 membership queries.

| Input | Operation | v0.1.0 | Rattle SIMD | Speedup | roaring-rs | CRoaring |
|---|---|---:|---:|---:|---:|---:|
| Sparse | Union | 612.727 | 100.855 | 6.08× | 105.177 | 85.600 |
| Sparse | Intersection | 601.421 | 49.095 | 12.25× | 51.994 | 27.392 |
| Sparse | Difference | 609.556 | 49.620 | 12.28× | 54.967 | 23.434 |
| Sparse | Insert | 955.954 | 956.959 | 1.00× | 1,250.285 | 380.718 |
| Sparse | Contains | 4,015.960 | 4,020.900 | 1.00× | 2,376.776 | 2,681.230 |
| Census | Union | 5.067 | 3.097 | 1.64× | 2.643 | 1.644 |
| Census | Intersection | 5.795 | 2.208 | 2.62× | 1.846 | 1.199 |
| Census | Difference | 5.856 | 2.202 | 2.66× | 1.863 | 1.090 |
| Census | Insert | 570.043 | 598.463 | 0.95× | 664.727 | 439.242 |
| Census | Contains | 953.539 | 951.191 | 1.00× | 289.443 | 815.355 |

On sparse difference the gap to CRoaring narrowed from 26.0× to 2.12×. The Rattle result was slightly faster than roaring-rs on these three sparse operations. CRoaring led the three set operations on both datasets. This run also measured a 5% increase in Census insertion time. Neither insertion nor point lookup was optimized.

The sparse workload has 128 pairs of 512-element arrays with 50% overlap. A separate size sweep found overhead for some one- and two-element inputs. The speedups depend on overlap, size and host. Whole-process peak RSS rose from 2,824 to 2,906 KiB on sparse inputs and from 2,582 to 2,604 KiB on Census. These values include the runtime and input buffers.

## Code paths and evidence

- [Sparse arrays](../src/container/sparse.rt) use eight unsigned 16-bit lanes. Intersection and difference compare against a block of eight values and use a 4 KiB shuffle table to compact selected lanes. Union uses a bitonic merge network and carries the high half to the next block. Adjacent duplicates are removed across block boundaries. Padding with `u16::MAX` retains a real maximum value if either operand contained it.
- [Dense bitmaps](../src/container/dense.rt) use 256-bit operations on four words at once, followed by a separate population count. The optimized executable contains AVX2 word broadcasts, 128-bit comparisons and byte shuffles for the sparse path, and YMM bitwise operations for the dense path. The target stays x86-64-v3.
- [AnTT](../proofs/Dense.antt) checks the dense loop's membership contract over all 65,536 positions. The [sparse proof](../proofs/Sparse.antt) checks the eight-lane matching mask. The sparse merge, compaction, padding and directory logic are tested. Full API correctness is still open.
- The [native differential test](../tests/differential.rt) compares the actual optimized implementation with [Rust BTreeSet fixtures](../tests/differential.rs), including every eight-bit mask, short and unequal tails, boundary values, reversed operands and promotions.

## Reproduce

Start with the [Rattle setup](../README.md#run-the-checks). The comparison also requires GCC, Cargo, GNU time, curl and sha256sum. The first run downloads pinned CRoaring sources, Rust dependencies and the Census archive.

For a three-way comparison of the current checkout, roaring-rs and CRoaring, run `make benchmark` from the project root. It measures nine rounds by default.

To reproduce the **12-round table** above, use a Git checkout of v0.2.0 that includes the `v0.1.0` tag. Run the following commands from the repository root to build the old Rattle version separately and include it in the rotation.

```sh
mkdir -p build/reference
git archive v0.1.0 | tar -x -C build/reference
make -C build/reference bench-rattle
make bench-rattle
./bench/baselines/build.sh "$PWD/build/bench"
python3 bench/run.py build/bench --rounds 12 --factor 8 \
    --baseline build/reference/build/bench/rattle
```

The benchmark pins all processes to one logical CPU, discards one warm-up per driver and rotates the four drivers over 12 measured rounds. Each driver times eight builds, eight lookup passes and 256 evaluations of each binary operation per round. The [inputs](README.md#inputs) and [host](README.md#reproduce) match the original release report.

Each run writes `build/bench/samples.csv`. For each dataset, driver and operation, divide `elapsed_ns` by `repetitions` and 1,000, then take the median. The `baseline` rows identify the old binary. The runner checks summed cardinalities and hit counts on every measurement. CI checks the Rattle driver on synthetic sparse data without a timing threshold.
