# Portable Roaring bitmaps

The v0.3.0 development branch implements the [32-bit Roaring portable format](https://github.com/RoaringBitmap/RoaringFormatSpec/blob/e7b5d62c8c0535b469a5831b392c3d8bc7c7dfba/README.md#standard-32-bit-roaring-bitmap). Values are unsigned. All integers in the stream use little-endian byte order.

## API

| Method on `RoaringBitmap` | Behavior |
|---|---|
| `serialized_size(&self) -> usize` | Exact size of the next record in bytes, including flags, descriptors and offsets |
| `serialize(&self) -> Vec<u8>` | Encode the current representation without changing it |
| `deserialize(data: &[u8]) -> Result<Self, DecodeError>` | Read exactly one record and reject extra bytes |
| `deserialize_prefix(data: &[u8]) -> Result<(Self, usize), DecodeError>` | Read one record at the start of the slice and return its consumed byte count |
| `run_optimize(&mut self) -> bool` | Convert eligible array and bitmap containers to runs. Returns whether anything changed. |
| `remove_run_compression(&mut self) -> bool` | Convert all runs back to arrays or bitmaps. Returns whether anything changed. |
| `container_counts(&self) -> (usize, usize)` | Existing pair of array and bitmap counts, excluding runs |
| `run_container_count(&self) -> usize` | Number of run containers |

```rust
#![dialect(Rust)]
use rattle_roaringbitmap::RoaringBitmap;

fn main() {
    let mut ids = RoaringBitmap::new();
    for x in 0u32..65_536 {
        ids.insert(x);
    }
    assert_eq!(ids.serialized_size(), 8_208);
    assert!(ids.run_optimize());
    let bytes = ids.serialize();
    assert_eq!(bytes.len(), 15);
    let restored = RoaringBitmap::deserialize(&bytes).unwrap();
    assert_eq!(restored.len(), 65_536);
    assert!(restored.contains(65_535));
}
```

Use `deserialize_prefix` on a slice of concatenated records. Advance the slice by the returned length before the next call. An empty set has an eight-byte encoding. An empty input slice raises `DecodeError::Truncated`.

## Choosing storage

Ordinary insertion starts with arrays and switches to a bitmap above 4,096 distinct low values per key. Run compression is opt-in. A run stores a contiguous range by its inclusive endpoints. For example, all 65,536 low values need only one pair of endpoints. The portable payload stores the start followed by the length minus one.

`run_optimize` replaces a container if its run payload (2 + 4 × number of runs) is strictly smaller than both the array (2 × cardinality) and the bitmap (8,192 bytes). Ties keep ordinary storage. When an edit fragments a run container, it falls back to ordinary storage under the same rule. Run operations can return a different representation. Call `run_optimize` again after a batch of edits when compact storage matters.

The optimization compares container payloads. The first run in a bitmap also changes the global header, so compare `serialized_size()` before and after if total record size matters. [Run operations](../src/container/runs.rt) use interval boundaries for two run inputs. For mixed operations the implementation converts arrays to runs or runs to bitmap words.

| Input | Before optimization | After optimization |
|---|---:|---:|
| One complete 16-bit block | 8,208 bytes | 15 bytes |
| Every other low value in a block | 8,208 bytes | 8,208 bytes |
| [Official Java sample](https://github.com/RoaringBitmap/RoaringFormatSpec/tree/e7b5d62c8c0535b469a5831b392c3d8bc7c7dfba/testdata) with 200,100 members | 72,616 bytes | 48,056 bytes |

## Reading and validation

The [codec](../src/bitmap/portable.rt) accepts both cookies, including a run-aware header with all flags clear. The array/bitmap format always includes offsets. The run-aware format includes offsets for four or more containers. The decoder checks offsets against the actual position of each payload and validates key order, cardinality, array order and run bounds. Adjacent intervals are merged. Readers accept more than 2,047 runs and normalize inefficient representations. Re-encoding a valid input can therefore change its bytes while preserving its set.

`DecodeError` distinguishes `Truncated`, `InvalidCookie`, `TooManyContainers`, `InvalidKeyOrder`, `InvalidOffset`, `InvalidArray`, `InvalidRun`, `CardinalityMismatch` and `TrailingBytes`. The decoder materializes the containers in memory. A compact record can describe the entire 32-bit domain. Calling `to_vec()` on that set would require 16 GiB just for the member values.

AnTT checks the offset-table rule, the header size, the little-endian reads and the [conversion from intervals to bitmap words](../proofs/Runs.antt). The complete decoder, encoder, run selection and interval edits still rely on tests for functional correctness. Rattle is a research preview. Use trusted data in an experimental setting.

## Reproduce the checks

After [setting up Rattle](../README.md#run-the-checks), run `make check` for the offline tests. The [native suite](../src/portable_tests.rt) covers the specification’s worked example, truncated inputs, invalid records, adjacent and oversized run lists, and a compressed record with all 2³² members.

For cross-language testing, install GCC, Cargo with Rust 1.90 or newer, a JDK (tested with 21), curl and sha256sum. Run from the repository root.

```sh
make interop
```

The [harness](../tests/interop/run.sh) builds a proof-checked Rattle executable, CRoaring 5.7.0, roaring-rs 0.12.0 and Java RoaringBitmap 1.7.0. It verifies the downloaded files using fixed SHA-256 digests and the Rust dependencies using Cargo.lock. The drivers exchange seven inputs with and without run optimization in both directions between Rattle and each reference library, giving 84 comparisons. The test compares every member, header, offset and record length. It also reads both official Java fixtures with all four drivers and checks that Rattle reproduces both files byte for byte.
