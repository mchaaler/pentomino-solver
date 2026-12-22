//! `bitmask-mrv` in Rust: same tree as solvers/py_mrv.py, same code as solvers/nb_mrv.py.

use crate::{Out, MAX_DEPTH};

/// CSR table: covers[starts[b]..starts[b + 1]] = placements covering cell b, increasing.
fn placements_by_cell(masks: &[u64], ncells: usize) -> (Vec<usize>, Vec<usize>) {
    let mut starts = vec![0usize; ncells + 1];
    let mut covers = Vec::new();
    for b in 0..ncells {
        for (i, m) in masks.iter().enumerate() {
            if (m >> b) & 1 == 1 {
                covers.push(i);
            }
        }
        starts[b + 1] = covers.len();
    }
    (starts, covers)
}

/// Empty cell with the fewest candidates (smallest on ties), None if a cell has none.
fn most_constrained(
    masks: &[u64], pids: &[i32], starts: &[usize], covers: &[usize], ncells: usize, occ: u64, used: i64,
) -> Option<usize> {
    let mut best = None;
    let mut best_n = masks.len() + 1;
    for cell in 0..ncells {
        if (occ >> cell) & 1 == 1 {
            continue;
        }
        let mut n = 0;
        for &i in &covers[starts[cell]..starts[cell + 1]] {
            if masks[i] & occ != 0 || used & (1i64 << pids[i]) != 0 {
                continue;
            }
            n += 1;
            if n >= best_n {
                break; // cannot beat the current best: stop counting
            }
        }
        if n == 0 {
            return None;
        }
        if n < best_n {
            best = Some(cell);
            best_n = n;
        }
    }
    best
}

#[allow(clippy::too_many_arguments)]
pub fn search(
    masks: &[u64], pids: &[i32], ncells: usize, full: u64, init_occ: u64, init_used: i64, limit: u64,
    keep: usize, max_nodes: u64,
) -> Out {
    let mut out = Out { count: 0, nodes: 0, stop: 0, saved: Vec::new() };
    let mut occs = [0u64; MAX_DEPTH];
    let mut useds = [0i64; MAX_DEPTH];
    let mut cur = [0usize; MAX_DEPTH];
    let mut end = [0usize; MAX_DEPTH];
    let mut chosen = [0i32; MAX_DEPTH];

    if init_occ == full {
        out.count = 1;
        if keep > 0 {
            out.saved.push(Vec::new());
        }
        return out;
    }

    let (starts, covers) = placements_by_cell(masks, ncells);
    let Some(cell) = most_constrained(masks, pids, &starts, &covers, ncells, init_occ, init_used) else {
        return out;
    };
    occs[0] = init_occ;
    useds[0] = init_used;
    cur[0] = starts[cell];
    end[0] = starts[cell + 1];
    let mut depth: isize = 0;
    while depth >= 0 {
        let d = depth as usize;
        if cur[d] >= end[d] {
            depth -= 1;
            continue;
        }
        let i = covers[cur[d]];
        cur[d] += 1;
        let m = masks[i];
        let occ = occs[d];
        if m & occ != 0 {
            continue;
        }
        let pbit = 1i64 << pids[i];
        if useds[d] & pbit != 0 {
            continue;
        }
        if max_nodes > 0 && out.nodes >= max_nodes {
            out.stop = 2;
            break;
        }
        out.nodes += 1;
        chosen[d] = i as i32;
        let nocc = occ | m;
        if nocc == full {
            if out.saved.len() < keep {
                out.saved.push(chosen[..=d].to_vec());
            }
            out.count += 1;
            if limit > 0 && out.count >= limit {
                out.stop = 1;
                break;
            }
            continue;
        }
        let nused = useds[d] | pbit;
        let Some(cell) = most_constrained(masks, pids, &starts, &covers, ncells, nocc, nused) else {
            continue;
        };
        depth += 1;
        let nd = depth as usize;
        occs[nd] = nocc;
        useds[nd] = nused;
        cur[nd] = starts[cell];
        end[nd] = starts[cell + 1];
    }
    out
}
