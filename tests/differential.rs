// SPDX-License-Identifier: MIT OR Apache-2.0

//! Generate little-endian u32 records for the native Rattle test driver.
//! Two header words count set handles and records. Each record starts with
//! its operation and set handle. Snapshots include every member in order.

use std::collections::{BTreeMap, BTreeSet};
use std::io::{self, Write};
use std::ops::Range;

#[derive(Default)]
struct Cases {
    sets: Vec<BTreeSet<u32>>,
    records: u32,
    data: Vec<u8>,
}

fn snapshot(out: &mut Vec<u8>, set: &BTreeSet<u32>) {
    let mut sizes = BTreeMap::new();
    for x in set {
        *sizes.entry(x >> 16).or_insert(0usize) += 1;
    }
    let arrays = sizes.values().filter(|&&n| n <= 4096).count();
    for n in [set.len(), arrays, sizes.len() - arrays] {
        out.extend((n as u32).to_le_bytes());
    }
    for x in set {
        out.extend(x.to_le_bytes());
    }
}

impl Cases {
    fn empty(&mut self) -> usize {
        self.sets.push(BTreeSet::new());
        self.sets.len() - 1
    }

    fn record(&mut self, words: &[u32]) {
        self.records += 1;
        for x in words {
            self.data.extend(x.to_le_bytes());
        }
    }

    fn insert(&mut self, id: usize, x: u32) {
        let ok = self.sets[id].insert(x);
        self.record(&[0, id as u32, x, ok as u32, self.sets[id].len() as u32]);
    }

    fn remove(&mut self, id: usize, x: u32) {
        let ok = self.sets[id].remove(&x);
        self.record(&[1, id as u32, x, ok as u32, self.sets[id].len() as u32]);
    }

    fn contains(&mut self, id: usize, x: u32) {
        let set = &self.sets[id];
        self.record(&[2, id as u32, x, set.contains(&x) as u32, set.len() as u32]);
    }

    fn optimize(&mut self, id: usize, expected_runs: u32) {
        self.record(&[5, id as u32, expected_runs]);
        self.check(id);
    }

    fn check(&mut self, id: usize) {
        self.record(&[3, id as u32]);
        snapshot(&mut self.data, &self.sets[id]);
    }

    fn check_ops(&mut self, a: usize, b: usize) {
        self.record(&[4, a as u32, b as u32]);
        let (left, right) = (&self.sets[a], &self.sets[b]);
        snapshot(&mut self.data, &(left | right));
        snapshot(&mut self.data, &(left & right));
        snapshot(&mut self.data, &(left - right));
        self.check(a);
        self.check(b);
    }

    fn blocks(&mut self, blocks: &[(u16, Range<u32>)]) -> usize {
        let id = self.empty();
        for (key, lows) in blocks {
            for low in lows.clone() {
                self.insert(id, (u32::from(*key) << 16) | low);
            }
        }
        id
    }
}

fn word_and_key_boundaries(c: &mut Cases) {
    let id = c.empty();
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
        c.remove(id, x);
        c.insert(id, x);
        c.insert(id, x);
        c.check(id);
    }
    for x in values {
        c.remove(id, x);
        c.remove(id, x);
        c.check(id);
    }
}

fn repeat_promotions_and_demotions(c: &mut Cases) {
    // Multiplication by an odd number permutes the low 16 bits.
    let value = |i: u32| 0x1234_0000 | ((i * 40503) & 0xffff);
    let id = c.empty();
    for i in 0..4096 {
        c.insert(id, value(i));
    }
    c.insert(id, value(0));
    c.check(id);
    for i in 4096..4104 {
        c.insert(id, value(i));
        c.insert(id, value(i));
        c.check(id);
        c.remove(id, value(i));
        c.check(id);
    }
    for i in (0..4096).rev() {
        c.remove(id, value(i));
    }
    c.check(id);
}

fn full_last_block(c: &mut Cases) {
    // A full block has one more element than a u16 can count.
    let id = c.blocks(&[(0xffff, 0..65536)]);
    c.check(id);
    for x in [u32::MAX, 0xffff_0000, 0xffff_003f, 0xffff_0040] {
        c.remove(id, x);
        c.remove(id, x);
    }
    c.check(id);
}

fn set_algebra_across_container_types(c: &mut Cases) {
    // Keys 1 and 2 produce unions of 4096 and 4097 elements. Keys 3 and 4
    // produce intersections of 4096 and 4097. Key 5 mixes sparse and dense.
    let a = c.blocks(&[
        (0, 0..1),
        (1, 0..2048),
        (2, 0..4096),
        (3, 0..8192),
        (4, 0..8192),
        (5, 63..66),
    ]);
    let b = c.blocks(&[
        (1, 2048..4096),
        (2, 4096..4097),
        (3, 4096..12288),
        (4, 4095..12287),
        (5, 64..4161),
        (0xffff, 65535..65536),
    ]);
    let empty = c.empty();
    c.check_ops(a, b);
    c.check_ops(b, a);
    c.check_ops(a, a);
    c.check_ops(a, empty);
    c.check_ops(empty, a);
}

fn deterministic_mixed_workload(c: &mut Cases) {
    let mut state = 0x3141_5926u32;
    let mut next = || {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        state
    };
    let a = c.empty();
    let b = c.empty();
    for step in 1..=20_000 {
        let id = if next() & 1 == 0 { a } else { b };
        let x = match next() % 8 {
            0 => next(),
            1 => 0xffff_0000 | (next() & 0xffff),
            2..=4 => 0x8000_0000 | (next() & 0x07ff),
            _ => next() & 0x00ff,
        };
        match next() % 5 {
            0 | 1 => c.insert(id, x),
            2 | 3 => c.remove(id, x),
            _ => c.contains(id, x),
        }
        if step % 1000 == 0 {
            c.check(a);
            c.check(b);
        }
    }
    c.check_ops(a, b);
    c.check_ops(b, a);
}

fn sparse_lane_boundaries(c: &mut Cases) {
    fn sparse(c: &mut Cases, lows: impl IntoIterator<Item = u32>) -> usize {
        let id = c.empty();
        for low in lows {
            c.insert(id, 0xffff_0000 + low);
        }
        id
    }

    for n in [7u32, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 257, 4096] {
        // Straddle the u16 sign bit. Omitting one value shifts matches across
        // successive vector boundaries, while alternating values never match.
        let lows = (0..n).map(|i| 32768 - n + 2 * i);
        let a = sparse(c, lows.clone());
        let shorter = sparse(c, lows.clone().skip(1));
        let alternating = sparse(c, lows.map(|x| x + 1));
        c.check_ops(a, a);
        for b in [shorter, alternating] {
            c.check_ops(a, b);
            c.check_ops(b, a);
        }
    }

    // Disjoint ranges and skewed sizes, including a match at u32::MAX.
    let first = sparse(c, 0..33);
    let last = sparse(c, 65503..65536);
    let spread = sparse(c, (0..4096).map(|i| 16 * i + 15));
    c.check_ops(first, last);
    c.check_ops(last, first);
    c.check_ops(last, spread);
    c.check_ops(spread, last);
}

// Exercise every byte shuffle mask in each half of a two-block filter.
fn sparse_masks(c: &mut Cases) {
    for mask in 0u32..256 {
        let a = c.empty();
        let b = c.empty();
        for i in 0..16 {
            let x = 0xffff_0000 + i * 2;
            c.insert(a, x);
            c.insert(b, x + ((mask >> (i % 8)) & 1));
        }
        // Keep even the all-match mask out of the identical-array shortcut.
        c.insert(a, 0xffff_0020);
        c.insert(b, 0xffff_0021);
        c.check_ops(a, b);
    }
}

// Include unequal tails, with and without an actual u16::MAX in the result.
fn sparse_tails(c: &mut Cases) {
    for na in 1..32 {
        for nb in 1..32 {
            let a = c.empty();
            let b = c.empty();
            for i in 0..na {
                c.insert(a, 65535 - (5 * i + na % 2));
            }
            for i in 0..nb {
                c.insert(b, 65535 - (3 * i + nb % 2));
            }
            c.check_ops(a, b);
        }
    }
}

// Check irregular matches across block boundaries and through a promotion.
fn sparse_overlap(c: &mut Cases) {
    for n in [15u32, 17, 33, 127, 512, 1025, 2731, 4096] {
        let a = c.empty();
        let b = c.empty();
        // Distinct low values in a pseudorandom order, with half shared.
        let low = |i: u32| 0xabcd_0000 | ((i * 40503) & 0xffff);
        for i in 0..n {
            c.insert(a, low(i));
            c.insert(b, low(i + n / 2));
        }
        c.check_ops(a, b);
        c.check_ops(b, a);
    }
}

// Compare runs in both operand positions against ordered sets. Include
// boundaries between words, disjoint spans, nesting and coincident edges.
fn run_containers(c: &mut Cases) {
    let full = c.blocks(&[(0, 0..65536)]);
    let split = c.blocks(&[(0, 0..63), (0, 64..128), (0, 65000..65536)]);
    let middle = c.blocks(&[(0, 5..63), (0, 80..1024), (0, 1025..65000)]);
    let array = c.blocks(&[(0, 60..68), (0, 1000..1008), (0, 65530..65536)]);
    let even = c.empty();
    for x in (0..65536).step_by(2) {
        c.insert(even, x);
    }
    c.optimize(even, 0);
    for a in [full, split, middle] {
        c.optimize(a, 1);
        c.optimize(a, 1);
    }
    for a in [full, split, middle] {
        for b in [full, split, middle, array, even] {
            c.check_ops(a, b);
            c.check_ops(b, a);
        }
    }
    for x in [0, 63, 64, 1024, 65535] {
        c.insert(split, x);
        c.remove(split, x);
        c.remove(split, x);
        c.check(split);
    }
    // Split a long run until it no longer fits in 8192 bytes.
    for x in (1..4096).step_by(2) {
        c.remove(full, x);
    }
    c.optimize(full, 0);
    c.check_ops(full, split);
}

fn main() {
    let mut c = Cases::default();
    word_and_key_boundaries(&mut c);
    repeat_promotions_and_demotions(&mut c);
    full_last_block(&mut c);
    set_algebra_across_container_types(&mut c);
    deterministic_mixed_workload(&mut c);
    sparse_lane_boundaries(&mut c);
    sparse_masks(&mut c);
    sparse_tails(&mut c);
    sparse_overlap(&mut c);
    run_containers(&mut c);

    let mut out = io::stdout().lock();
    out.write_all(&(c.sets.len() as u32).to_le_bytes()).unwrap();
    out.write_all(&c.records.to_le_bytes()).unwrap();
    out.write_all(&c.data).unwrap();
}
