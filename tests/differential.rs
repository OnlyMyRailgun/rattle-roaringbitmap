// SPDX-License-Identifier: MIT OR Apache-2.0

//! Compare the Rust-compatible library source with an independent ordered set.

use rattle_roaringbitmap::RoaringBitmap;
use std::collections::BTreeSet;
use std::ops::Range;

fn check(bits: &RoaringBitmap, set: &BTreeSet<u32>) {
    assert_eq!(bits.len(), set.len() as u64);
    assert_eq!(bits.is_empty(), set.is_empty());
    let mut sizes = std::collections::BTreeMap::new();
    for x in set {
        *sizes.entry(x >> 16).or_insert(0usize) += 1;
    }
    let arrays = sizes.values().filter(|&&n| n <= 4096).count();
    assert_eq!(bits.container_counts(), (arrays, sizes.len() - arrays));
    let values = bits.to_vec();
    assert_eq!(values.len(), set.len());
    for (i, (actual, expected)) in values.iter().zip(set).enumerate() {
        assert_eq!(actual, expected, "sorted output at index {i}");
        assert!(bits.contains(*expected), "missing {expected:#010x}");
    }
}

struct Pair {
    bits: RoaringBitmap,
    set: BTreeSet<u32>,
}

impl Pair {
    fn new() -> Self {
        Self {
            bits: RoaringBitmap::new(),
            set: BTreeSet::new(),
        }
    }

    fn insert(&mut self, x: u32) {
        assert_eq!(self.bits.insert(x), self.set.insert(x), "insert {x:#010x}");
        assert!(self.bits.contains(x), "after inserting {x:#010x}");
    }

    fn remove(&mut self, x: u32) {
        assert_eq!(self.bits.remove(x), self.set.remove(&x), "remove {x:#010x}");
        assert!(!self.bits.contains(x), "after removing {x:#010x}");
    }

    fn from_blocks(blocks: &[(u16, Range<u32>)]) -> Self {
        let mut pair = Self::new();
        for (key, lows) in blocks {
            for low in lows.clone() {
                pair.insert((u32::from(*key) << 16) | low);
            }
        }
        pair
    }

    fn check_ops(&self, other: &Self) {
        check(
            &self.bits.union(&other.bits),
            &self.set.union(&other.set).copied().collect(),
        );
        check(
            &self.bits.intersection(&other.bits),
            &self.set.intersection(&other.set).copied().collect(),
        );
        check(
            &self.bits.difference(&other.bits),
            &self.set.difference(&other.set).copied().collect(),
        );
        check(&self.bits, &self.set);
        check(&other.bits, &other.set);
    }
}

#[test]
fn word_and_key_boundaries() {
    let mut pair = Pair::new();
    let values = [
        65536,
        u32::MAX,
        0,
        63,
        0x8000_0000,
        64,
        65535,
        0x7fff_ffff,
        1,
        65,
        65537,
    ];
    for x in values {
        pair.remove(x);
        pair.insert(x);
        pair.insert(x);
        check(&pair.bits, &pair.set);
    }
    for x in values {
        pair.remove(x);
        pair.remove(x);
        check(&pair.bits, &pair.set);
    }
}

#[test]
fn repeat_promotions_and_demotions() {
    // Multiplication by an odd number permutes the low 16 bits.
    let value = |i: u32| 0x1234_0000 | ((i * 40503) & 0xffff);
    let mut pair = Pair::new();
    for i in 0..4096 {
        pair.insert(value(i));
    }
    pair.insert(value(0));
    check(&pair.bits, &pair.set);
    for i in 4096..4104 {
        pair.insert(value(i));
        pair.insert(value(i));
        check(&pair.bits, &pair.set);
        pair.remove(value(i));
        check(&pair.bits, &pair.set);
    }
    for i in (0..4096).rev() {
        pair.remove(value(i));
    }
    check(&pair.bits, &pair.set);
}

#[test]
fn full_last_block() {
    // A full block has one more element than a u16 can count.
    let mut full = Pair::from_blocks(&[(0xffff, 0..65536)]);
    check(&full.bits, &full.set);
    for x in [u32::MAX, 0xffff_0000, 0xffff_003f, 0xffff_0040] {
        full.remove(x);
        full.remove(x);
    }
    check(&full.bits, &full.set);
}

#[test]
fn set_algebra_across_container_types() {
    // Keys 1 and 2 produce unions of 4096 and 4097 elements. Keys 3 and 4
    // produce intersections of 4096 and 4097. Key 5 mixes sparse and dense.
    let a = Pair::from_blocks(&[
        (0, 0..1),
        (1, 0..2048),
        (2, 0..4096),
        (3, 0..8192),
        (4, 0..8192),
        (5, 63..66),
    ]);
    let b = Pair::from_blocks(&[
        (1, 2048..4096),
        (2, 4096..4097),
        (3, 4096..12288),
        (4, 4095..12287),
        (5, 64..4161),
        (0xffff, 65535..65536),
    ]);
    let empty = Pair::new();
    a.check_ops(&b);
    b.check_ops(&a);
    a.check_ops(&a);
    a.check_ops(&empty);
    empty.check_ops(&a);
}

#[test]
fn deterministic_mixed_workload() {
    let mut state = 0x3141_5926u32;
    let mut next = || {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        state
    };
    let mut a = Pair::new();
    let mut b = Pair::new();
    for step in 1..=20_000 {
        let pair = if next() & 1 == 0 { &mut a } else { &mut b };
        let x = match next() % 8 {
            0 => next(),
            1 => 0xffff_0000 | (next() & 0xffff),
            2..=4 => 0x8000_0000 | (next() & 0x07ff),
            _ => next() & 0x00ff,
        };
        match next() % 5 {
            0 | 1 => pair.insert(x),
            2 | 3 => pair.remove(x),
            _ => assert_eq!(pair.bits.contains(x), pair.set.contains(&x), "step {step}"),
        }
        if step % 1000 == 0 {
            check(&a.bits, &a.set);
            check(&b.bits, &b.set);
        }
    }
    a.check_ops(&b);
    b.check_ops(&a);
}
