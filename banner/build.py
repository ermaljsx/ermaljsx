"""Build the animated profile banner.

The banner shows a small quadratic assignment problem. Ten products sit in ten
storage slots, and items that are often ordered together should sit close.

    minimise   sum over pairs i < j of  flow[i, j] * dist[slot(i), slot(j)]

    flow[i, j]   how often products i and j appear in the same order (synthetic)
    dist[a, b]   walking distance between slots a and b (Manhattan)

1. Draw a synthetic instance from a fixed seed.
2. Improve a random layout with the best pairwise swap, until no swap helps.
3. Cost all 10! layouts to know the true optimum, and ask CP-SAT to prove it too.
4. Write run.json and four SVG files. Every number drawn comes from run.json.

The default seed is one where the swap search ends at the optimum. That is not
always the case, so the "no shorter layout" line is drawn only when it is true.

    python banner/build.py          solve, then draw (needs numpy and ortools)
    python banner/build.py --draw   redraw from run.json (needs numpy)
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
ROWS, COLS = 2, 5
N = ROWS * COLS
FAMILY_SIZES = (4, 3, 3)
DRAWN_FLOW = 5  # only strong links are drawn, all links count in the cost


# --------------------------------------------------------------------- model


def make_instance(seed: int) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray]:
    """Return product names, flow matrix, distance matrix and a random start layout."""
    rng = np.random.default_rng(seed)
    family = np.repeat(np.arange(len(FAMILY_SIZES)), FAMILY_SIZES)
    names = [f"{'ABC'[f]}{k + 1}" for f, size in enumerate(FAMILY_SIZES) for k in range(size)]
    same = family[:, None] == family[None, :]
    flow = np.where(same, rng.integers(DRAWN_FLOW, 10, (N, N)), rng.integers(0, 3, (N, N)))
    flow = np.triu(flow, 1)
    flow = flow + flow.T
    slots = np.array([(r, c) for r in range(ROWS) for c in range(COLS)])
    dist = np.abs(slots[:, None, :] - slots[None, :, :]).sum(axis=-1)
    return names, flow, dist, rng.permutation(N)


def cost(flow: np.ndarray, dist: np.ndarray, slot_of: np.ndarray) -> int:
    """Travel of one layout, where slot_of[i] is the slot of product i."""
    return int((flow * dist[np.ix_(slot_of, slot_of)]).sum() // 2)


def swap_search(flow: np.ndarray, dist: np.ndarray, start: np.ndarray) -> list[dict]:
    """Best-improvement pairwise swaps. Ties go to the first pair, so runs repeat."""
    slot_of = start.copy()
    steps = [{"swap": None, "slot_of": slot_of.tolist(), "cost": cost(flow, dist, slot_of)}]
    while True:
        best = None
        for i, j in itertools.combinations(range(N), 2):
            trial = slot_of.copy()
            trial[[i, j]] = trial[[j, i]]
            value = cost(flow, dist, trial)
            if value < steps[-1]["cost"] and (best is None or value < best[0]):
                best = (value, i, j, trial)
        if best is None:
            return steps
        value, i, j, slot_of = best
        steps.append({"swap": [i, j], "slot_of": slot_of.tolist(), "cost": value})


def all_layouts(n: int) -> np.ndarray:
    """Every permutation of 0..n-1, one per row."""
    rows = np.zeros((1, 1), dtype=np.int8)
    for k in range(1, n):
        rows = np.concatenate([np.insert(rows, pos, k, axis=1) for pos in range(k + 1)])
    return rows


def enumerate_optimum(flow: np.ndarray, dist: np.ndarray) -> tuple[int, int, int]:
    """Return (best cost, number of layouts reaching it, number of layouts checked)."""
    layouts = all_layouts(N)
    total = np.zeros(len(layouts), dtype=np.int32)
    for i, j in itertools.combinations(range(N), 2):
        total += (flow[i, j] * dist)[layouts[:, i], layouts[:, j]].astype(np.int32)
    best = int(total.min())
    return best, int((total == best).sum()), len(layouts)


def prove_with_cp_sat(flow: np.ndarray, dist: np.ndarray, seconds: float = 45) -> dict:
    """Independent check: solve the same model with CP-SAT and report its bound."""
    from ortools.sat.python import cp_model

    model = cp_model.CpModel()
    row = [model.new_int_var(0, ROWS - 1, "") for _ in range(N)]
    col = [model.new_int_var(0, COLS - 1, "") for _ in range(N)]
    model.add_all_different([COLS * row[i] + col[i] for i in range(N)])
    terms = []
    for i, j in itertools.combinations(range(N), 2):
        if flow[i, j]:
            dr = model.new_int_var(0, ROWS - 1, "")
            dc = model.new_int_var(0, COLS - 1, "")
            model.add_abs_equality(dr, row[i] - row[j])
            model.add_abs_equality(dc, col[i] - col[j])
            model.add(dr + dc >= 1)
            terms.append(int(flow[i, j]) * (dr + dc))
    model.minimize(sum(terms))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_workers = 4
    status = solver.solve(model)
    return {
        "status": solver.status_name(status),
        "objective": int(solver.objective_value),
        "bound": int(solver.best_objective_bound),
    }


def solve(seed: int) -> dict:
    names, flow, dist, start = make_instance(seed)
    steps = swap_search(flow, dist, start)
    best, ties, checked = enumerate_optimum(flow, dist)
    return {
        "seed": seed,
        "products": names,
        "flow": flow.tolist(),
        "steps": steps,
        "best_cost": best,
        "layouts_with_best_cost": ties,
        "layouts_checked": checked,
        "cp_sat": prove_with_cp_sat(flow, dist),
    }


# ------------------------------------------------------------------- drawing

WIDTH, HEIGHT = 1200, 330
TILE_W, TILE_H, GAP_X, AISLE = 86, 62, 26, 58
GRID_X, GRID_Y = 604, 32
GRID_W = COLS * TILE_W + (COLS - 1) * GAP_X
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

# Okabe-Ito colours. Product families also carry a letter, so colour is never alone.
THEMES = {
    "light": {
        "panel": "#f6f8fa", "border": "#d0d7de", "text": "#1f2328", "muted": "#59636e",
        "slot": "#ffffff", "bar": "#0072B2", "link": 0.6,
        "family": {"A": ("#0072B2", "#ffffff"), "B": ("#E69F00", "#1f2328"), "C": ("#009E73", "#0b1f18")},
    },
    "dark": {
        "panel": "#0d1117", "border": "#30363d", "text": "#f0f6fc", "muted": "#9198a1",
        "slot": "#161b22", "bar": "#56B4E9", "link": 0.8,
        "family": {"A": ("#56B4E9", "#06202e"), "B": ("#E69F00", "#1f2328"), "C": ("#009E73", "#06170f")},
    },
}

HOLD_START, MOVE, PAUSE, HOLD_END, RESET = 1.4, 0.9, 0.45, 4.6, 1.1
EASE_IN, EASE_OUT, EASE = "0.5 0 1 1", "0 0 0.5 1", "0.4 0 0.2 1"


def slot_centre(slot: int) -> tuple[float, float]:
    r, c = divmod(slot, COLS)
    return GRID_X + c * (TILE_W + GAP_X) + TILE_W / 2, GRID_Y + r * (TILE_H + AISLE) + TILE_H / 2


def num(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def timeline(run: dict) -> tuple[float, list[float], list[list[tuple[float, float, float, str]]]]:
    """Total time, end time of each swap, and per product its key frames (t, x, y, easing)."""
    steps = run["steps"]
    frames = [[(0.0, *slot_centre(s), EASE)] for s in steps[0]["slot_of"]]
    t, ends = HOLD_START, []
    for before, after in zip(steps, steps[1:]):
        i, j = after["swap"]
        (xi, yi), (xj, yj) = slot_centre(before["slot_of"][i]), slot_centre(before["slot_of"][j])
        length = math.hypot(xj - xi, yj - yi)
        ox, oy = -(yj - yi) / length * 20, (xj - xi) / length * 20
        mx, my = (xi + xj) / 2, (yi + yj) / 2
        for p, (x0, y0), (x1, y1), side in ((i, (xi, yi), (xj, yj), 1), (j, (xj, yj), (xi, yi), -1)):
            frames[p] += [
                (t, x0, y0, EASE),
                (t + MOVE / 2, mx + side * ox, my + side * oy, EASE_IN),
                (t + MOVE, x1, y1, EASE_OUT),
            ]
        ends.append(t + MOVE)
        t += MOVE + PAUSE
    t += HOLD_END
    for p, slot in enumerate(steps[-1]["slot_of"]):
        frames[p].append((t, *slot_centre(slot), EASE))
        frames[p].append((t + RESET, *slot_centre(steps[0]["slot_of"][p]), EASE))
    return t + RESET, ends, frames


def animate(kind: str, values: list[str], frames: list[tuple], total: float) -> str:
    times = ";".join(f"{f[0] / total:.4f}".rstrip("0").rstrip(".") or "0" for f in frames)
    splines = ";".join(f[3] for f in frames[1:])
    return (
        f'<{kind} values="{";".join(values)}" keyTimes="{times}" calcMode="spline" '
        f'keySplines="{splines}" dur="{num(total)}s" repeatCount="indefinite"/>'
    )


def stepped(index: int, ends: list[float], total: float) -> str:
    """Show an element only while layout number `index` is on screen."""
    shown_from = 0.0 if index == 0 else ends[index - 1]
    shown_to = total if index == len(ends) else ends[index]
    # The last layout stays until the reset starts, then the first one returns.
    if index == len(ends):
        shown_to = total - RESET
    keys = sorted({0.0, shown_from, shown_to, *([total - RESET] if index == 0 else [])})
    values = []
    for k in keys:
        on = shown_from <= k < shown_to or (index == 0 and k >= total - RESET)
        values.append("1" if on else "0")
    times = ";".join(f"{k / total:.4f}" for k in keys)
    return (
        f'<animate attributeName="opacity" values="{";".join(values)}" keyTimes="{times}" '
        f'calcMode="discrete" dur="{num(total)}s" repeatCount="indefinite"/>'
    )


def draw(run: dict, theme: str, moving: bool) -> str:
    c, steps, names = THEMES[theme], run["steps"], run["products"]
    total, ends, frames = timeline(run)
    first, last, swaps = steps[0]["cost"], steps[-1]["cost"], len(steps) - 1
    proven = last == run["best_cost"] == run["cp_sat"]["bound"]
    shown = steps[0] if moving else steps[-1]
    centre = [slot_centre(s) for s in shown["slot_of"]]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        f'aria-labelledby="t d" font-family="{FONT}">',
        "<title id=\"t\">Ermal Belul, operations research scientist</title>",
        f'<desc id="d">Ten products move between storage slots in {swaps} swaps. Travel between items '
        f"ordered together falls from {first} to {last}.</desc>",
        f'<rect x="1" y="1" width="{WIDTH - 2}" height="{HEIGHT - 2}" rx="14" fill="{c["panel"]}" '
        f'stroke="{c["border"]}" stroke-width="1.5"/>',
        f'<text x="48" y="118" font-size="56" font-weight="700" fill="{c["text"]}">Ermal Belul</text>',
        f'<text x="50" y="164" font-size="25" fill="{c["text"]}">Operations research scientist, PhD</text>',
        f'<text x="50" y="212" font-size="22" fill="{c["muted"]}">I build optimization models</text>',
        f'<text x="50" y="242" font-size="22" fill="{c["muted"]}">and check that their answers hold.</text>',
    ]
    for s in range(N):
        x, y = slot_centre(s)
        out.append(
            f'<rect x="{num(x - TILE_W / 2)}" y="{num(y - TILE_H / 2)}" width="{TILE_W}" height="{TILE_H}" '
            f'rx="9" fill="{c["slot"]}" stroke="{c["border"]}" stroke-width="1.5"/>'
        )
    for i, j in itertools.combinations(range(N), 2):
        weight = run["flow"][i][j]
        if weight < DRAWN_FLOW:
            continue
        (x1, y1), (x2, y2) = centre[i], centre[j]
        inner = ""
        if moving:
            inner = "".join(
                animate(f'animate attributeName="{a}"', [num(f[axis]) for f in frames[p]], frames[p], total)
                for a, p, axis in (("x1", i, 1), ("y1", i, 2), ("x2", j, 1), ("y2", j, 2))
            )
        out.append(
            f'<line x1="{num(x1)}" y1="{num(y1)}" x2="{num(x2)}" y2="{num(y2)}" '
            f'stroke="{c["family"][names[i][0]][0]}" stroke-width="{num(weight * 0.62)}" '
            f'stroke-linecap="round" opacity="{c["link"]}">{inner}</line>'
        )
    for p, name in enumerate(names):
        fill, ink = c["family"][name[0]]
        x, y = centre[p]
        inner = ""
        if moving:
            inner = animate(
                'animateTransform attributeName="transform" type="translate"',
                [f"{num(f[1])} {num(f[2])}" for f in frames[p]], frames[p], total,
            )
        w, h = TILE_W - 16, TILE_H - 14
        out.append(
            f'<g transform="translate({num(x)} {num(y)})">{inner}'
            f'<rect x="{num(-w / 2)}" y="{num(-h / 2)}" width="{w}" height="{h}" rx="7" fill="{fill}"/>'
            f'<text y="8" font-size="23" font-weight="700" text-anchor="middle" fill="{ink}">{name}</text></g>'
        )
    base = GRID_Y + 2 * TILE_H + AISLE + 40
    bar_y = base + 14
    right = GRID_X + GRID_W
    out.append(
        f'<text x="{GRID_X}" y="{base}" font-size="19" fill="{c["muted"]}">'
        "Travel between items ordered together</text>"
    )
    if proven:
        end_line = f"None of the {run['layouts_checked']:,} possible layouts is shorter"
    else:
        end_line = "No swap improves it further"
    for k, step in enumerate(steps):
        if not moving and k < swaps:
            continue
        caption = "Random start" if k == 0 else f"Swap {k} of {swaps}"
        if k == swaps:
            caption = end_line
        hide = "" if not moving or k == 0 else ' opacity="0"'
        motion = stepped(k, ends, total) if moving else ""
        before = "" if moving else f'<tspan font-size="19" fill="{c["muted"]}">{first} to </tspan>'
        out.append(
            f'<g{hide}>{motion}<text x="{right}" y="{base}" font-size="28" font-weight="700" '
            f'text-anchor="end" fill="{c["text"]}">{before}<tspan>{step["cost"]}</tspan></text>'
            f'<text x="{GRID_X}" y="{bar_y + 36}" font-size="19" fill="{c["muted"]}">{caption}</text></g>'
        )
    out.append(f'<rect x="{GRID_X}" y="{bar_y}" width="{GRID_W}" height="10" rx="5" fill="{c["border"]}"/>')
    widths = [GRID_W * s["cost"] / first for s in steps]
    inner = ""
    if moving:
        keys = [(0.0, widths[0], EASE)]
        for k, end in enumerate(ends):
            keys += [(end - MOVE, widths[k], EASE), (end, widths[k + 1], EASE)]
        keys += [(total - RESET, widths[-1], EASE), (total, widths[0], EASE)]
        inner = (
            f'<animate attributeName="width" values="{";".join(num(k[1]) for k in keys)}" '
            f'keyTimes="{";".join(f"{k[0] / total:.4f}" for k in keys)}" calcMode="spline" '
            f'keySplines="{";".join(k[2] for k in keys[1:])}" dur="{num(total)}s" repeatCount="indefinite"/>'
        )
    out.append(
        f'<rect x="{GRID_X}" y="{bar_y}" width="{num(widths[0] if moving else widths[-1])}" height="10" '
        f'rx="5" fill="{c["bar"]}">{inner}</rect>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Solve the small layout and draw the banner.")
    parser.add_argument("--seed", type=int, default=67)
    parser.add_argument("--draw", action="store_true", help="redraw from run.json without solving")
    args = parser.parse_args()
    path = HERE / "run.json"
    if not args.draw:
        path.write_text(json.dumps(solve(args.seed)) + "\n", encoding="utf-8", newline="\n")
    run = json.loads(path.read_text(encoding="utf-8"))
    for theme in THEMES:
        for moving in (True, False):
            name = f"{theme}.svg" if moving else f"{theme}-still.svg"
            (HERE / name).write_text(draw(run, theme, moving), encoding="utf-8", newline="\n")
    costs = [s["cost"] for s in run["steps"]]
    print(f"seed {run['seed']}: {costs}, optimum {run['best_cost']}, CP-SAT {run['cp_sat']}")


if __name__ == "__main__":
    main()
