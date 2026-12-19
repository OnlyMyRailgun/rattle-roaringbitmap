// SPDX-License-Identifier: MIT OR Apache-2.0

use roaring::RoaringBitmap;
use std::fs::File;
use std::hint::black_box;
use std::io::{BufReader, Read};
use std::time::Instant;

fn read_u32(input: &mut impl Read) -> u32 {
    let mut bytes = [0u8; 4];
    input.read_exact(&mut bytes).expect("truncated input");
    u32::from_le_bytes(bytes)
}

fn build(values: &[u32]) -> RoaringBitmap {
    let mut bitmap = RoaringBitmap::new();
    for &x in values {
        bitmap.insert(x);
    }
    bitmap
}

fn cardinality(bitmap: RoaringBitmap) -> u64 {
    black_box(&bitmap).len()
}

fn bench(name: &str, count: u32, operation: impl Fn() -> u64) {
    let mut sum = 0;
    let start = Instant::now();
    for _ in 0..count {
        sum += black_box(operation());
    }
    let ns = start.elapsed().as_nanos();
    println!("{name} {ns} {sum}");
}

fn main() {
    let mut args = std::env::args_os().skip(1);
    let file = File::open(args.next().expect("input path")).expect("open input");
    let factor: u32 = args
        .next()
        .expect("factor")
        .to_str()
        .unwrap()
        .parse()
        .expect("integer factor");
    assert!(factor > 0 && factor <= u32::MAX / 32 && args.next().is_none());
    let size = file.metadata().unwrap().len();
    let mut input = BufReader::new(file);
    let [na, nb, nq] = [(); 3].map(|_| read_u32(&mut input));
    assert_eq!(size, 12 + 4 * (na as u64 + nb as u64 + nq as u64));
    let [a, b, queries] =
        [na, nb, nq].map(|n| (0..n).map(|_| read_u32(&mut input)).collect::<Vec<_>>());

    let left = build(&a);
    let right = build(&b);
    bench("insert", factor, || cardinality(build(black_box(&a))));
    bench("contains", factor, || {
        let set = black_box(&left);
        black_box(&queries)
            .iter()
            .filter(|&&x| set.contains(x))
            .count() as u64
    });
    bench("union", 32 * factor, || {
        cardinality(black_box(&left) | black_box(&right))
    });
    bench("intersection", 32 * factor, || {
        cardinality(black_box(&left) & black_box(&right))
    });
    bench("difference", 32 * factor, || {
        cardinality(black_box(&left) - black_box(&right))
    });
}
