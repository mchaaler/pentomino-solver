//! Pentomino search kernels in Rust: bitmask here, the others in their modules.
//! Same algorithms as the Numba kernels (same search but another data structure for memo.rs).
//! Input: the arrays "compiled" on the Python side (placements as u64 masks, CSR by cell).

use pyo3::prelude::*;

mod dlx;
mod memo;
mod mrv;

const MAX_DEPTH: usize = 14;

#[inline]
fn regions_ok(mut free: u64, not_row0: u64, not_row4: u64) -> bool {
    while free != 0 {
        let mut reg = free & free.wrapping_neg(); // lowest bit
        loop {
            let nb = (reg | (reg << 5) | (reg >> 5) | ((reg >> 1) & not_row4) | ((reg << 1) & not_row0)) & free;
            if nb == reg {
                break;
            }
            reg = nb;
        }
        if reg.count_ones() % 5 != 0 {
            return false;
        }
        free &= !reg;
    }
    true
}

struct Out {
    count: u64,
    nodes: u64,
    stop: u8, // 0 exhaustive, 1 limit, 2 cap
    saved: Vec<Vec<i32>>,
}

#[allow(clippy::too_many_arguments)]
fn search(
    masks: &[u64], pids: &[i32], offsets: &[i32], full: u64, init_occ: u64, init_used: i64,
    not_row0: u64, not_row4: u64, limit: u64, keep: usize, max_nodes: u64, prune: bool,
) -> Out {
    let mut out = Out { count: 0, nodes: 0, stop: 0, saved: Vec::new() };
    if init_occ == full {
        out.count = 1;
        if keep > 0 {
            out.saved.push(Vec::new());
        }
        return out;
    }
    let mut occs = [0u64; MAX_DEPTH];
    let mut useds = [0i64; MAX_DEPTH];
    let mut cells = [0usize; MAX_DEPTH];
    let mut cur = [0usize; MAX_DEPTH];
    let mut end = [0usize; MAX_DEPTH];
    let mut chosen = [0i32; MAX_DEPTH];

    occs[0] = init_occ;
    useds[0] = init_used;
    let mut cell = 0usize;
    while (init_occ >> cell) & 1 == 1 {
        cell += 1;
    }
    cells[0] = cell;
    cur[0] = offsets[cell] as usize;
    end[0] = offsets[cell + 1] as usize;
    let mut depth: isize = 0;

    while depth >= 0 {
        let d = depth as usize;
        if cur[d] >= end[d] {
            depth -= 1;
            continue;
        }
        let i = cur[d];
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
        if prune && !regions_ok(full & !nocc, not_row0, not_row4) {
            continue;
        }
        let mut c = cells[d] + 1;
        while (nocc >> c) & 1 == 1 {
            c += 1;
        }
        depth += 1;
        let nd = depth as usize;
        occs[nd] = nocc;
        useds[nd] = useds[d] | pbit;
        cells[nd] = c;
        cur[nd] = offsets[c] as usize;
        end[nd] = offsets[c + 1] as usize;
    }
    out
}

/// solve(masks, pids, offsets, full, init_occ, init_used, not_row0, not_row4,
///       limit, keep, max_nodes, prune) -> (count, nodes, stop, solutions)
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn solve(
    masks: Vec<u64>, pids: Vec<i32>, offsets: Vec<i32>, full: u64, init_occ: u64, init_used: i64,
    not_row0: u64, not_row4: u64, limit: u64, keep: usize, max_nodes: u64, prune: bool,
) -> (u64, u64, u8, Vec<Vec<i32>>) {
    let o = search(
        &masks, &pids, &offsets, full, init_occ, init_used, not_row0, not_row4, limit, keep,
        max_nodes, prune,
    );
    (o.count, o.nodes, o.stop, o.saved)
}

/// solve_mrv(masks, pids, ncells, full, init_occ, init_used, limit, keep, max_nodes)
///       -> (count, nodes, stop, solutions)
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn solve_mrv(
    masks: Vec<u64>, pids: Vec<i32>, ncells: usize, full: u64, init_occ: u64, init_used: i64, limit: u64,
    keep: usize, max_nodes: u64,
) -> (u64, u64, u8, Vec<Vec<i32>>) {
    let o = mrv::search(&masks, &pids, ncells, full, init_occ, init_used, limit, keep, max_nodes);
    (o.count, o.nodes, o.stop, o.saved)
}

/// solve_dlx(masks, pids, ncells, init_occ, init_used, limit, keep, max_nodes)
///       -> (count, nodes, stop, solutions)
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn solve_dlx(
    masks: Vec<u64>, pids: Vec<i32>, ncells: usize, init_occ: u64, init_used: i64, limit: u64, keep: usize,
    max_nodes: u64,
) -> (u64, u64, u8, Vec<Vec<i32>>) {
    let o = dlx::search(&masks, &pids, ncells, init_occ, init_used, limit, keep, max_nodes);
    (o.count, o.nodes, o.stop, o.saved)
}

/// solve_memo(masks, pids, offsets, full, init_occ, init_used, limit, keep, max_nodes)
///       -> (count, nodes, stop, solutions, states, hits)
#[pyfunction]
#[allow(clippy::too_many_arguments, clippy::type_complexity)]
fn solve_memo(
    masks: Vec<u64>, pids: Vec<i32>, offsets: Vec<i32>, full: u64, init_occ: u64, init_used: u16,
    limit: u64, keep: usize, max_nodes: u64,
) -> (u64, u64, u8, Vec<Vec<i32>>, usize, u64) {
    let mut s = memo::Memo::new(&masks, &pids, &offsets, full, limit, keep, max_nodes);
    s.run(init_occ, init_used);
    let states = s.states();
    (s.found, s.nodes, s.stop, s.saved, states, s.hits)
}

#[pymodule]
fn pentomino_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(solve, m)?)?;
    m.add_function(wrap_pyfunction!(solve_mrv, m)?)?;
    m.add_function(wrap_pyfunction!(solve_dlx, m)?)?;
    m.add_function(wrap_pyfunction!(solve_memo, m)?)?;
    Ok(())
}
