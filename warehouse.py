from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple
import csv
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# paths: drop Order.csv in this folder (same layout as the course handout)
_BASE = Path(__file__).resolve().parent
BASE_DIR = _BASE
INPUT_ORDERS = _BASE / "Order.csv"
RESULTS_DIR = BASE_DIR / "results"


# layout: depot + aisle grid in "layout units" (meters mapped below)
DEPOT = (0, 0)
CROSS_AISLES_Y = [9, 161, 174, 326, 339, 518, 531, 710]
AISLE_X = [0, 39, 79, 118, 158, 197, 237, 276, 316, 355, 395, 434, 474, 513, 553, 592, 632, 671]
# meter anchors from spec: ~3m between aisle centers, block heights 20/20/24/24 + 3m cross aisles
AISLE_X_M = [3.0 * i for i in range(18)]
CROSS_AISLES_Y_M = [0.0, 20.0, 23.0, 43.0, 46.0, 70.0, 73.0, 97.0]

BLOCK_INFO = {
    1: {"locations_per_side": 10, "bottom_cross": 9, "top_cross": 161, "offset": 21, "step": 14},
    2: {"locations_per_side": 10, "bottom_cross": 174, "top_cross": 326, "offset": 21, "step": 14},
    3: {"locations_per_side": 12, "bottom_cross": 339, "top_cross": 518, "offset": 24, "step": 13},
    4: {"locations_per_side": 12, "bottom_cross": 531, "top_cross": 710, "offset": 24, "step": 13},
}


@dataclass(frozen=True)
class PickLocation:
    block: int
    aisle: int
    pos: int
    side: str

    @property
    def coord(self) -> Tuple[int, int]:
        return loc_to_xy(self.block, self.aisle, self.pos)


def loc_to_xy(block: int, aisle: int, pos: int) -> Tuple[int, int]:
    info = BLOCK_INFO[block]
    if not (1 <= aisle <= 18):
        raise ValueError(f"Invalid aisle: {aisle}")
    if not (1 <= pos <= info["locations_per_side"]):
        raise ValueError(f"Invalid pos {pos} for block {block}")
    x = AISLE_X[aisle - 1]
    y = info["bottom_cross"] + info["offset"] + (pos - 1) * info["step"]
    return (x, y)


def parse_location(code: str) -> PickLocation:
    b, a, p, side = code.strip().split("-")
    return PickLocation(block=int(b), aisle=int(a), pos=int(p), side=side)


def path_distance(points: List[Tuple[int, int]]) -> int:
    if len(points) < 2:
        return 0
    return sum(abs(points[i + 1][0] - points[i][0]) + abs(points[i + 1][1] - points[i][1]) for i in range(len(points) - 1))


def _interp(x: float, xs: List[float], ys: List[float]) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            x0, x1 = xs[i], xs[i + 1]
            y0, y1 = ys[i], ys[i + 1]
            if x1 == x0:
                return y0
            t = (x - x0) / (x1 - x0)
            return y0 + t * (y1 - y0)
    return ys[-1]


def x_units_to_m(x: int) -> float:
    return _interp(float(x), [float(v) for v in AISLE_X], AISLE_X_M)


def y_units_to_m(y: int) -> float:
    return _interp(float(y), [float(v) for v in CROSS_AISLES_Y], CROSS_AISLES_Y_M)


def route_distance_meters(route: List[Tuple[int, int]]) -> float:
    if len(route) < 2:
        return 0.0
    total = 0.0
    for i in range(len(route) - 1):
        x0, y0 = route[i]
        x1, y1 = route[i + 1]
        dx = abs(x_units_to_m(x1) - x_units_to_m(x0))
        dy = abs(y_units_to_m(y1) - y_units_to_m(y0))
        total += dx + dy
    return total


def manhattan_path(a: Tuple[int, int], b: Tuple[int, int]) -> List[Tuple[int, int]]:
    # shortest path on the cross-aisle network (drop a, include b)
    if a == b:
        return []
    x1, y1 = a
    x2, y2 = b
    if x1 == x2:
        return [b]

    # go to a cross-aisle, slide along x, then finish in y
    c = min(CROSS_AISLES_Y, key=lambda yy: abs(y1 - yy) + abs(y2 - yy))
    out: List[Tuple[int, int]] = []
    if y1 != c:
        out.append((x1, c))
    out.append((x2, c))
    if y2 != c:
        out.append((x2, y2))
    return out


def move_to(route: List[Tuple[int, int]], target: Tuple[int, int]) -> None:
    seg = manhattan_path(route[-1], target)
    for p in seg:
        if route[-1] != p:
            route.append(p)


def lower_cross(y: int) -> int:
    return max(c for c in CROSS_AISLES_Y if c <= y)


def upper_cross(y: int) -> int:
    return min(c for c in CROSS_AISLES_Y if c >= y)


# orders
def load_orders(path: Path) -> Dict[int, List[PickLocation]]:
    orders: Dict[int, List[PickLocation]] = {}
    with path.open("r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or len(row) < 2:
                continue
            order_id = int(row[0].strip().split("-")[1])
            loc = parse_location(row[1].strip())
            orders.setdefault(order_id, []).append(loc)
    return orders


def gather_batch_locations(batch_orders: Iterable[int], orders: Dict[int, List[PickLocation]]) -> List[PickLocation]:
    out: List[PickLocation] = []
    for oid in batch_orders:
        out.extend(orders[oid])
    return out


def order_centroid(locs: List[PickLocation]) -> Tuple[float, float]:
    xs = [p.coord[0] for p in locs]
    ys = [p.coord[1] for p in locs]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def centroid_dist(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


# routing helpers
def group_block_aisle(locs: Iterable[PickLocation]) -> Dict[int, Dict[int, List[int]]]:
    # nested dict: block -> aisle x -> sorted pick y's
    out: Dict[int, Dict[int, List[int]]] = {}
    for p in locs:
        x, y = p.coord
        out.setdefault(p.block, {}).setdefault(x, []).append(y)
    for b in out:
        for x in out[b]:
            out[b][x] = sorted(set(out[b][x]))
    return out


def visit_aisle(
    route: List[Tuple[int, int]],
    x: int,
    ys: List[int],
    entry_side: str,
    lo: int,
    hi: int,
    mode: str,
) -> str:
    # traverse one aisle; return which end we leave from ("lo" or "hi")
    if entry_side not in ("lo", "hi"):
        raise ValueError("entry_side must be 'lo' or 'hi'")

    if entry_side == "lo":
        move_to(route, (x, lo))
        if mode == "full":
            for y in ys:
                move_to(route, (x, y))
            move_to(route, (x, hi))
            return "hi"
        for y in ys:
            move_to(route, (x, y))
        move_to(route, (x, lo))
        return "lo"

    move_to(route, (x, hi))
    if mode == "full":
        for y in reversed(ys):
            move_to(route, (x, y))
        move_to(route, (x, lo))
        return "lo"
    for y in reversed(ys):
        move_to(route, (x, y))
    move_to(route, (x, hi))
    return "hi"


def route_s_shape(locs: List[PickLocation]) -> List[Tuple[int, int]]:
    route = [DEPOT]
    groups = group_block_aisle(locs)

    for block in sorted(groups.keys()):
        aisles = sorted(groups[block].keys())
        if not aisles:
            continue
        info = BLOCK_INFO[block]
        lo, hi = info["bottom_cross"], info["top_cross"]
        side = "lo" if abs(route[-1][1] - lo) <= abs(route[-1][1] - hi) else "hi"

        for x in aisles:
            side = visit_aisle(route, x, groups[block][x], side, lo, hi, mode="full")

    move_to(route, DEPOT)
    return route


def route_largest_gap(locs: List[PickLocation]) -> List[Tuple[int, int]]:
    route = [DEPOT]
    groups = group_block_aisle(locs)

    for block in sorted(groups.keys()):
        aisles = sorted(groups[block].keys())
        if not aisles:
            continue
        info = BLOCK_INFO[block]
        lo, hi = info["bottom_cross"], info["top_cross"]
        side = "lo" if abs(route[-1][1] - lo) <= abs(route[-1][1] - hi) else "hi"

        for x in aisles:
            ys = groups[block][x]
            side = visit_aisle(route, x, ys, side, lo, hi, mode="return")

    move_to(route, DEPOT)
    return route


def route_combined(locs: List[PickLocation]) -> List[Tuple[int, int]]:
    route = [DEPOT]
    groups = group_block_aisle(locs)

    for block in sorted(groups.keys()):
        aisles = sorted(groups[block].keys())
        if not aisles:
            continue
        info = BLOCK_INFO[block]
        lo, hi = info["bottom_cross"], info["top_cross"]
        side = "lo" if abs(route[-1][1] - lo) <= abs(route[-1][1] - hi) else "hi"

        for x in aisles:
            ys = groups[block][x]
            # pick full serpentine vs return leg if it's shorter
            full_cost = hi - lo
            if side == "lo":
                return_cost = 2 * (max(ys) - lo)
            else:
                return_cost = 2 * (hi - min(ys))
            mode = "full" if full_cost <= return_cost else "return"
            side = visit_aisle(route, x, ys, side, lo, hi, mode=mode)

    move_to(route, DEPOT)
    return route


def route_for_method(locs: List[PickLocation], method: str) -> Tuple[List[Tuple[int, int]], float]:
    if not locs:
        return [DEPOT], 0.0
    if method == "s_shape":
        route = route_s_shape(locs)
    elif method == "largest_gap":
        route = route_largest_gap(locs)
    elif method == "combined":
        route = route_combined(locs)
    else:
        raise ValueError(method)
    return route, route_distance_meters(route)


# batching heuristic (greedy + swap improve, distance via "combined" route)
class BatchOptimizer:
    def __init__(self, orders: Dict[int, List[PickLocation]]) -> None:
        self.orders = orders
        self.cache: Dict[Tuple[int, ...], float] = {}

    def batch_distance(self, batch: List[int]) -> float:
        key = tuple(sorted(batch))
        if key in self.cache:
            return self.cache[key]
        locs = gather_batch_locations(batch, self.orders)
        _, dist = route_for_method(locs, "combined")
        self.cache[key] = dist
        return dist

    def initial_batches(self, num_batches: int = 5, batch_size: int = 10) -> List[List[int]]:
        ids = sorted(self.orders.keys())
        cents = {oid: order_centroid(self.orders[oid]) for oid in ids}

        # seed batches from orders that are far apart in the warehouse
        seeds = [max(ids, key=lambda oid: centroid_dist(cents[oid], DEPOT))]
        while len(seeds) < num_batches:
            cand = [oid for oid in ids if oid not in seeds]
            nxt = max(cand, key=lambda oid: min(centroid_dist(cents[oid], cents[s]) for s in seeds))
            seeds.append(nxt)

        batches = [[s] for s in seeds]
        rest = [oid for oid in ids if oid not in seeds]
        rest.sort(key=lambda oid: centroid_dist(cents[oid], DEPOT), reverse=True)

        for oid in rest:
            best_j = -1
            best_delta = math.inf
            for j in range(num_batches):
                if len(batches[j]) >= batch_size:
                    continue
                old = self.batch_distance(batches[j])
                new = self.batch_distance(batches[j] + [oid])
                delta = new - old
                if delta < best_delta:
                    best_delta = delta
                    best_j = j
            if best_j < 0:
                raise RuntimeError("Cannot assign order.")
            batches[best_j].append(oid)

        return [sorted(b) for b in batches]

    def improve_swaps(self, batches: List[List[int]], max_iters: int = 30) -> List[List[int]]:
        cur = [list(b) for b in batches]
        for _ in range(max_iters):
            improved = False
            for i in range(len(cur)):
                for j in range(i + 1, len(cur)):
                    bi, bj = cur[i], cur[j]
                    base = self.batch_distance(bi) + self.batch_distance(bj)
                    best = base
                    best_pair = None
                    for oi in bi:
                        for oj in bj:
                            nbi = [x for x in bi if x != oi] + [oj]
                            nbj = [x for x in bj if x != oj] + [oi]
                            cand = self.batch_distance(nbi) + self.batch_distance(nbj)
                            if cand < best:
                                best = cand
                                best_pair = (oi, oj)
                    if best_pair is not None:
                        oi, oj = best_pair
                        bi.remove(oi)
                        bj.remove(oj)
                        bi.append(oj)
                        bj.append(oi)
                        improved = True
            if not improved:
                break
        return [sorted(b) for b in cur]


# write csv/txt/png and double-check distances
def route_to_str(route: List[Tuple[int, int]]) -> str:
    return "|".join(f"({x},{y})" for x, y in route)


def write_batch_file(method: str, batch_idx: int, order_ids: List[int], distance: float, route: List[Tuple[int, int]]) -> None:
    header = "batch_index,order_in_batch,distance_of_this_batch,route\n"
    row = f"{batch_idx},{'|'.join(str(x) for x in order_ids)},{distance:.1f},{route_to_str(route)}\n"
    (RESULTS_DIR / f"batch_{batch_idx}_{method}.txt").write_text(header + row, encoding="utf-8")
    (RESULTS_DIR / f"batch_{batch_idx}_{method}.csv").write_text(header + row, encoding="utf-8")


def draw_route(batch_idx: int, method: str, route: List[Tuple[int, int]], picks: List[PickLocation], distance: float) -> None:
    fig, ax = plt.subplots(figsize=(14, 8))
    for y in CROSS_AISLES_Y:
        ax.plot([AISLE_X[0], AISLE_X[-1]], [y, y], color="#9e9e9e", linewidth=1)
    for x in AISLE_X:
        ax.plot([x, x], [CROSS_AISLES_Y[0], CROSS_AISLES_Y[-1]], color="#cfd8dc", linewidth=0.8)

    for b in [1, 2, 3, 4]:
        info = BLOCK_INFO[b]
        y_mid = (info["bottom_cross"] + info["top_cross"]) / 2
        ax.text(AISLE_X[0] - 35, y_mid, f"Block {b}", fontsize=10, va="center")

    pxy = [p.coord for p in picks]
    ax.scatter([p[0] for p in pxy], [p[1] for p in pxy], color="black", s=22, label="Picks", zorder=3)
    ax.plot([p[0] for p in route], [p[1] for p in route], color="#1976d2", linewidth=2, label="Route", zorder=2)
    ax.scatter([route[0][0]], [route[0][1]], color="red", s=45, label="Depot", zorder=4)
    ax.set_title(f"Batch {batch_idx} - {method} - distance={distance:.1f} m")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.grid(alpha=0.25)
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / f"route_batch_{batch_idx}_{method}.png", dpi=140)
    plt.close(fig)


def write_batch_assignment(batches: List[List[int]]) -> None:
    with (RESULTS_DIR / "batch_assignment.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["batch_index", "orders"])
        for i, b in enumerate(batches, start=1):
            w.writerow([i, "|".join(str(x) for x in b)])


def write_summary(rows: List[Dict[str, object]]) -> None:
    with (RESULTS_DIR / "summary_by_batch_and_method.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["batch_index", "method", "distance", "orders"])
        w.writeheader()
        for r in rows:
            w.writerow(r)

    totals: Dict[str, float] = {}
    for r in rows:
        totals[str(r["method"])] = totals.get(str(r["method"]), 0.0) + float(r["distance"])
    with (RESULTS_DIR / "summary_method_totals.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["method", "total_distance"])
        for k in sorted(totals.keys()):
            w.writerow([k, f"{totals[k]:.1f}"])


def validate_outputs(orders: Dict[int, List[PickLocation]], batches: List[List[int]], rows: List[Dict[str, object]]) -> None:
    flat = [oid for b in batches for oid in b]
    assert len(batches) == 5, "Must have exactly 5 batches."
    assert all(len(b) == 10 for b in batches), "Each batch must have 10 orders."
    assert sorted(flat) == sorted(orders.keys()), "Orders must be partitioned exactly once."

    # re-read saved routes: depot start/end and distance should match summary row
    for r in rows:
        batch_idx = int(r["batch_index"])
        method = str(r["method"])
        if method.startswith("single_"):
            m = method.replace("single_", "")
            p = RESULTS_DIR / f"batch_{batch_idx}_{m}.csv"
        else:
            p = RESULTS_DIR / f"batch_{batch_idx}_{method}.csv"
        line = p.read_text(encoding="utf-8").splitlines()[1]
        route_txt = line.split(",", 3)[3]
        pts: List[Tuple[int, int]] = []
        for item in route_txt.split("|"):
            xy = item.strip().strip("()")
            x, y = xy.split(",")
            pts.append((int(x), int(y)))
        assert pts[0] == DEPOT and pts[-1] == DEPOT, f"Route endpoint invalid for {p.name}"
        dist_m = route_distance_meters(pts)
        assert abs(dist_m - float(r["distance"])) <= 0.11, f"Distance mismatch in {p.name}"


# entry point
def run() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    orders = load_orders(INPUT_ORDERS)
    if len(orders) != 50:
        raise RuntimeError(f"Expected 50 orders, found {len(orders)}")

    opt = BatchOptimizer(orders)
    batches = opt.initial_batches(num_batches=5, batch_size=10)
    batches = opt.improve_swaps(batches, max_iters=30)

    write_batch_assignment(batches)

    methods = ["s_shape", "largest_gap", "combined"]
    rows: List[Dict[str, object]] = []

    for i, b in enumerate(batches, start=1):
        locs = gather_batch_locations(b, orders)
        for m in methods:
            route, dist = route_for_method(locs, m)
            write_batch_file(m, i, b, dist, route)
            draw_route(i, m, route, locs, dist)
            rows.append({"batch_index": i, "method": m, "distance": round(dist, 1), "orders": "|".join(str(x) for x in b)})

    # one giant tour with all 50 orders (baseline)
    all_ids = sorted(orders.keys())
    all_locs = gather_batch_locations(all_ids, orders)
    for m in methods:
        route, dist = route_for_method(all_locs, m)
        write_batch_file(m, 0, all_ids, dist, route)
        draw_route(0, m, route, all_locs, dist)
        rows.append({"batch_index": 0, "method": f"single_{m}", "distance": round(dist, 1), "orders": "|".join(str(x) for x in all_ids)})

    write_summary(rows)
    validate_outputs(orders, batches, rows)

    print("[totals] five batches by method (meters)")
    totals = {m: 0.0 for m in methods}
    for r in rows:
        if int(r["batch_index"]) == 0:
            continue
        totals[str(r["method"])] += float(r["distance"])
    for m in methods:
        print(f"{m}: {totals[m]:.1f} m")

    print("[totals] single tour, all 50 orders (meters)")
    for r in rows:
        if int(r["batch_index"]) == 0:
            print(f"{r['method']}: {float(r['distance']):.1f} m")
    print(f"Outputs written to: {RESULTS_DIR}")


if __name__ == "__main__":
    run()
