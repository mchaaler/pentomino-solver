//! Memoized counting in Rust: same algorithm as solvers/py_memo.py (same nodes, same solutions).
//!
//! The number of completions of each state (occ, used) is cached; a state whose exploration was
//! interrupted (limit or cap) is never cached, since its count is only a lower bound.

use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};

/// Fast hasher for the states: the default one (SipHash) resists hostile keys, which is useless here.
#[derive(Default)]
struct StateHasher(u64);

impl StateHasher {
    #[inline]
    fn mix(&mut self, x: u64) {
        // 64x64 -> 128 bit product, folded: spreads every input bit over the whole hash
        let p = u128::from(self.0 ^ x ^ 0x9E37_79B9_7F4A_7C15) * 0xD6E8_FEB8_6659_FD93_u128;
        self.0 = (p as u64) ^ ((p >> 64) as u64);
    }
}

impl Hasher for StateHasher {
    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.mix(u64::from(b));
        }
    }

    #[inline]
    fn write_u64(&mut self, x: u64) {
        self.mix(x);
    }

    #[inline]
    fn write_u16(&mut self, x: u16) {
        self.mix(u64::from(x));
    }

    fn finish(&self) -> u64 {
        self.0
    }
}

type Cache = HashMap<(u64, u16), u64, BuildHasherDefault<StateHasher>>;

pub struct Memo<'a> {
    masks: &'a [u64],
    pids: &'a [i32],
    offsets: &'a [i32],
    full: u64,
    limit: u64,     // 0: no limit
    keep: usize,
    max_nodes: u64, // 0: no cap
    cache: Cache,   // (occ, used) -> number of completions
    chosen: Vec<i32>,
    pub saved: Vec<Vec<i32>>,
    pub found: u64,
    pub nodes: u64,
    pub hits: u64,
    pub stop: u8, // 0 exhaustive, 1 limit, 2 cap
}

impl<'a> Memo<'a> {
    pub fn new(
        masks: &'a [u64], pids: &'a [i32], offsets: &'a [i32], full: u64, limit: u64, keep: usize,
        max_nodes: u64,
    ) -> Self {
        let keep = if limit > 0 { keep.min(limit as usize) } else { keep };
        Memo {
            masks, pids, offsets, full, limit, keep, max_nodes,
            cache: Cache::default(), chosen: Vec::new(), saved: Vec::new(),
            found: 0, nodes: 0, hits: 0, stop: 0,
        }
    }

    pub fn states(&self) -> usize {
        self.cache.len()
    }

    pub fn run(&mut self, init_occ: u64, init_used: u16) {
        if init_occ == self.full {
            self.found = 1;
            if self.keep > 0 {
                self.saved.push(Vec::new());
            }
            return;
        }
        self.completions(init_occ, init_used, 0);
        if self.limit > 0 {
            self.found = self.found.min(self.limit); // a cache hit can jump over the limit
        }
    }

    /// Append to `saved` the completions of a cached state, in enumeration order.
    fn rebuild(&mut self, occ: u64, used: u16, mut cell: usize) {
        while (occ >> cell) & 1 == 1 {
            cell += 1;
        }
        for i in self.offsets[cell] as usize..self.offsets[cell + 1] as usize {
            let m = self.masks[i];
            let pbit = 1u16 << self.pids[i];
            if m & occ != 0 || used & pbit != 0 {
                continue;
            }
            let (nocc, nused) = (occ | m, used | pbit);
            self.chosen.push(i as i32);
            if nocc == self.full {
                self.saved.push(self.chosen.clone());
            } else if self.cache[&(nocc, nused)] > 0 {
                self.rebuild(nocc, nused, cell + 1);
            }
            self.chosen.pop();
            if self.saved.len() >= self.keep {
                return;
            }
        }
    }

    /// Completions of the state; cached only if its exploration was not interrupted.
    /// Recursive, but never deeper than the number of pieces (12).
    fn completions(&mut self, occ: u64, used: u16, mut cell: usize) -> u64 {
        while (occ >> cell) & 1 == 1 {
            cell += 1;
        }
        let mut total = 0;
        for i in self.offsets[cell] as usize..self.offsets[cell + 1] as usize {
            let m = self.masks[i];
            if m & occ != 0 {
                continue;
            }
            let pbit = 1u16 << self.pids[i];
            if used & pbit != 0 {
                continue;
            }
            if self.max_nodes > 0 && self.nodes >= self.max_nodes {
                self.stop = 2;
                return total;
            }
            self.nodes += 1;
            self.chosen.push(i as i32);
            let (nocc, nused) = (occ | m, used | pbit);
            let c;
            if nocc == self.full {
                c = 1;
                self.found += 1;
                if self.saved.len() < self.keep {
                    self.saved.push(self.chosen.clone());
                }
            } else if let Some(&cached) = self.cache.get(&(nocc, nused)) {
                c = cached;
                self.hits += 1;
                self.found += c;
                if c > 0 && self.saved.len() < self.keep {
                    self.rebuild(nocc, nused, cell + 1);
                }
            } else {
                c = self.completions(nocc, nused, cell + 1);
            }
            self.chosen.pop();
            total += c;
            if self.limit > 0 && self.found >= self.limit {
                self.stop = 1;
            }
            if self.stop != 0 {
                return total;
            }
        }
        self.cache.insert((occ, used), total);
        total
    }
}
