"""Measure the solvers for the documentation; writes docs/data/bench.json.

Run from the project root:  uv run python docs/scripts/bench.py            # every board (about 15 min)
                            uv run python docs/scripts/bench.py -w 6 7     # only 5x6 and 5x7

With --width, the results of the other boards are kept as they are in bench.json.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import date
from pathlib import Path

from pentomino_solver import Problem, Trace, get_solver
from pentomino_solver.solvers import REGISTRY
from pentomino_solver.trace import PLACE, REMOVE

OUT = Path(__file__).resolve().parents[1] / "data" / "bench.json"

# Board widths: every available solver enumerates all the solutions of each free board
WIDTHS = [6, 7, 8, 12]


def cpu_name() -> str:
    """Marketing name of the processor, with its base frequency when the system gives it.

    platform.processor() only returns the CPU family code on Windows
    ("Intel64 Family 6 Model 151 ..."), so read the name where the system stores it.
    The frequency is formatted for the French documentation ("à 3,00 GHz").
    """
    name, mhz = "", 0
    if sys.platform == "win32":
        import winreg

        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            name = winreg.QueryValueEx(key, "ProcessorNameString")[0]
            mhz = winreg.QueryValueEx(key, "~MHz")[0]  # base frequency, e.g. 2995
        except OSError:
            pass
    elif sys.platform == "linux":
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
                if line.startswith("model name"):
                    name = line.split(":", 1)[1]
                    break
            base = Path("/sys/devices/system/cpu/cpu0/cpufreq/base_frequency")
            if base.exists():
                mhz = int(base.read_text()) // 1000  # kHz -> MHz
        except (OSError, ValueError):
            pass
    name = " ".join(name.split()) or platform.processor() or platform.machine()
    if mhz and "GHz" not in name:  # some names already end with "@ 3.00GHz"
        ghz = round(mhz / 100) / 10  # nominal frequencies are multiples of 100 MHz
        name += f" à {ghz:.2f} GHz".replace(".", ",")
    return name


def available() -> list[str]:
    return [n for n, solver in REGISTRY.items() if solver.available()[0]]


def best_of(solver, problem, repeat):
    best = None
    for _ in range(repeat):
        r = solver.solve(problem, limit=None, keep=0)
        if best is None or r.seconds < best.seconds:
            best = r
    return best


def nodes_per_depth(name: str, width: int) -> list[int]:
    """Placements tried at each depth of the search tree (from a full trace)."""
    tr = Trace(max_events=None)
    get_solver(name).solve(Problem(width), limit=None, keep=0, trace=tr)
    depth, counts = 0, [0] * width
    for kind, _ in tr.events():
        if kind == PLACE:
            counts[depth] += 1
            depth += 1
        elif kind == REMOVE:
            depth -= 1
    return counts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Measure the solvers for the documentation.")
    parser.add_argument("-w", "--width", dest="widths", type=int, nargs="+", metavar="N",
                        choices=WIDTHS,
                        help="board widths to measure, among %(choices)s (default: all)")
    return parser.parse_args()


def kept_runs(widths: set[int], machine: str, python: str) -> list[dict]:
    """Results already in bench.json for the boards that are not measured this time."""
    if widths == set(WIDTHS) or not OUT.exists():
        return []
    old = json.loads(OUT.read_text(encoding="utf-8"))
    if (old["machine"], old["python"]) != (machine, python):
        sys.exit(f"{OUT.name} was measured on {old['machine']}, Python {old['python']}: "
                 "times would not be comparable, run the script without --width")
    return [r for r in old["runs"] if r["width"] not in widths]


def main() -> None:
    args = parse_args()
    widths = set(args.widths or WIDTHS)
    machine = f"{platform.system()} {platform.release()}, {cpu_name()}"
    python = sys.version.split()[0]
    today = date.today().isoformat()
    runs = kept_runs(widths, machine, python)  # checked before the long measurements
    for width in sorted(widths):
        for name in available():
            s = get_solver(name)
            s.warmup()
            r = best_of(s, Problem(width), 3 if s.kind in ("numba", "rust") else 1)  # compiled kernels: best of 3
            print(f"5x{width:<2} {name:20s} {r.count:6d} {r.nodes:10d} {r.seconds:9.3f}s", flush=True)
            runs.append({"width": width, "solver": name, "kind": s.kind, "date": today, "count": r.count,
                         "nodes": r.nodes, "effort_unit": s.effort_unit, "seconds": r.seconds,
                         **({"extra": r.extra} if r.extra else {})})
    runs.sort(key=lambda r: r["width"])  # stable: keeps the solver order within a board
    depth = {name: nodes_per_depth(name, 7) for name in ("bitmask", "bitmask-prune")}
    data = {
        "date": today,  # last run of the script; each result has its own date
        "machine": machine,
        "python": python,
        "runs": runs,
        "depth_5x7": depth,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")
    print(f"written {OUT}")


if __name__ == "__main__":
    main()
