//! `dlx` in Rust: same tree as solvers/py_dlx.py, same code as solvers/nb_dlx.py.
//!
//! Same arrays as in Python, in lower case (l, r, u, d, c, s, row), but the recursion becomes an
//! explicit stack: `cols` is the column covered at each level, `rows` the node of the row being
//! tried (the header before the first one).

use crate::{Out, MAX_DEPTH};

const N_PIECES: usize = 12;

struct Links {
    l: Vec<u32>,
    r: Vec<u32>,
    u: Vec<u32>,
    d: Vec<u32>,
    c: Vec<u32>,
    s: Vec<u32>,
    row: Vec<i32>,
}

impl Links {
    /// Links of the exact cover matrix: a primary column per empty cell, a secondary one per piece.
    fn build(masks: &[u64], pids: &[i32], ncells: usize, init_occ: u64, init_used: i64) -> Links {
        let mut col_of_cell = vec![0usize; ncells];
        let mut n_prim = 0;
        for (b, col) in col_of_cell.iter_mut().enumerate() {
            if (init_occ >> b) & 1 == 0 {
                n_prim += 1;
                *col = n_prim; // 0 = root header
            }
        }
        let mut col_of_piece = [0usize; N_PIECES];
        let mut n_cols = n_prim + 1;
        for (p, col) in col_of_piece.iter_mut().enumerate() {
            if (init_used >> p) & 1 == 0 {
                *col = n_cols;
                n_cols += 1;
            }
        }

        let size = n_cols + 6 * masks.len(); // 5 cells and 1 piece per placement
        let ids: Vec<u32> = (0..size as u32).collect();
        let mut k = Links {
            l: ids.clone(),
            r: ids.clone(),
            u: ids.clone(),
            d: ids.clone(),
            c: ids,
            s: vec![0; n_cols],
            row: vec![-1; size],
        };
        // ring of the primary columns only
        for j in 0..=n_prim {
            k.l[j] = if j > 0 { j - 1 } else { n_prim } as u32;
            k.r[j] = if j < n_prim { j + 1 } else { 0 } as u32;
        }

        let mut x = n_cols;
        for i in 0..masks.len() {
            let first = x;
            for b in 0..=ncells {
                // the cells, then the piece
                let col = if b < ncells {
                    if (masks[i] >> b) & 1 == 0 {
                        continue;
                    }
                    col_of_cell[b]
                } else {
                    col_of_piece[pids[i] as usize]
                };
                k.c[x] = col as u32;
                k.row[x] = i as i32;
                let up = k.u[col] as usize;
                k.u[x] = up as u32;
                k.d[x] = col as u32;
                k.d[up] = x as u32;
                k.u[col] = x as u32;
                k.s[col] += 1;
                let last = k.l[first] as usize;
                k.l[x] = last as u32;
                k.r[x] = first as u32;
                k.r[last] = x as u32;
                k.l[first] = x as u32;
                x += 1;
            }
        }
        k
    }

    fn cover(&mut self, c: usize) {
        let (lc, rc) = (self.l[c], self.r[c]);
        self.l[rc as usize] = lc;
        self.r[lc as usize] = rc;
        let mut i = self.d[c] as usize;
        while i != c {
            let mut j = self.r[i] as usize;
            while j != i {
                let (uj, dj) = (self.u[j], self.d[j]);
                self.u[dj as usize] = uj;
                self.d[uj as usize] = dj;
                self.s[self.c[j] as usize] -= 1;
                j = self.r[j] as usize;
            }
            i = self.d[i] as usize;
        }
    }

    fn uncover(&mut self, c: usize) {
        let mut i = self.u[c] as usize;
        while i != c {
            let mut j = self.l[i] as usize;
            while j != i {
                self.s[self.c[j] as usize] += 1;
                let (uj, dj) = (self.u[j], self.d[j]);
                self.u[dj as usize] = j as u32;
                self.d[uj as usize] = j as u32;
                j = self.l[j] as usize;
            }
            i = self.u[i] as usize;
        }
        let (lc, rc) = (self.l[c], self.r[c]);
        self.l[rc as usize] = c as u32;
        self.r[lc as usize] = c as u32;
    }

    /// Primary column with the fewest rows (first one on ties).
    fn smallest_column(&self) -> usize {
        let mut c = self.r[0] as usize;
        let mut j = self.r[c] as usize;
        while j != 0 {
            if self.s[j] < self.s[c] {
                c = j;
            }
            j = self.r[j] as usize;
        }
        c
    }
}

#[allow(clippy::too_many_arguments)]
pub fn search(
    masks: &[u64], pids: &[i32], ncells: usize, init_occ: u64, init_used: i64, limit: u64, keep: usize,
    max_nodes: u64,
) -> Out {
    let mut out = Out { count: 0, nodes: 0, stop: 0, saved: Vec::new() };
    let mut cols = [0usize; MAX_DEPTH];
    let mut rows = [0usize; MAX_DEPTH];

    let mut k = Links::build(masks, pids, ncells, init_occ, init_used);
    if k.r[0] == 0 {
        out.count = 1;
        if keep > 0 {
            out.saved.push(Vec::new());
        }
        return out;
    }

    let c = k.smallest_column();
    if k.s[c] == 0 {
        return out;
    }
    k.cover(c);
    cols[0] = c;
    rows[0] = c;
    let mut depth: isize = 0;
    while depth >= 0 {
        let d = depth as usize;
        let c = cols[d];
        let mut r = rows[d];
        if r != c {
            // take back the previous row
            let mut j = k.l[r] as usize;
            while j != r {
                k.uncover(k.c[j] as usize);
                j = k.l[j] as usize;
            }
        }
        r = k.d[r] as usize;
        if r == c {
            k.uncover(c);
            depth -= 1;
            continue;
        }
        if max_nodes > 0 && out.nodes >= max_nodes {
            out.stop = 2;
            break;
        }
        out.nodes += 1;
        rows[d] = r;
        let mut j = k.r[r] as usize;
        while j != r {
            k.cover(k.c[j] as usize);
            j = k.r[j] as usize;
        }
        if k.r[0] == 0 {
            if out.saved.len() < keep {
                out.saved.push(rows[..=d].iter().map(|&x| k.row[x]).collect());
            }
            out.count += 1;
            if limit > 0 && out.count >= limit {
                out.stop = 1;
                break;
            }
            continue;
        }
        let c = k.smallest_column();
        if k.s[c] == 0 {
            continue;
        }
        k.cover(c);
        depth += 1;
        cols[depth as usize] = c;
        rows[depth as usize] = c;
    }
    out
}
