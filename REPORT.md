# Order Batching and Pick Routing in a Multi-Block Warehouse

**Course**: Modelling and Analysis of the Warehousing System
**Instructor**: Prof. Yang Peng
**Project**: Order-batch and pick-routing — given-topic project
**Instance**: `Order.csv` (50 customer orders)
**Code**: `warehouse_project/warehouse.py`
**Results folder**: `warehouse_project/results/`

---

## 1. Executive Summary

This project implements three classical pick-routing heuristics — **S-shape**, **Largest-gap**, and a **Combined** heuristic — for a multi-block warehouse with four blocks and eighteen aisles per block, and combines them with an **order-batching optimizer** that groups the 50 given orders into 5 batches of exactly 10 orders each, minimizing the total travel distance walked by the picker across the 5 picking tours.

A faithful **meter-distance model** (consistent with the layout dimensions: aisle width 1 m, rack depth 1 m, rack length 2 m, cross-aisle width 3 m) is used to evaluate every route. The combined heuristic, paired with a greedy-then-swap order-batching algorithm, produces the best result:

| Method        | Total walking distance (5 batches) |
|---------------|---:|
| S-shape       |  3 028.0 m |
| Largest-gap   |  3 258.5 m |
| **Combined**  |  **2 580.3 m** |

The combined policy reduces total distance by **14.8 %** versus S-shape and **20.8 %** versus Largest-gap on the same batches. A single-tour baseline (all 50 orders in one walk) is also reported for context and shows the standard tradeoff of batching: distance per tour is smaller, but multiple tours are needed.

All deliverables — 5 batch text files, 5 batch CSV files, route polylines, route visualizations, and per-batch / per-method summaries — are stored under `warehouse_project/results/` and are verified by an automated validation pass.

---

## 2. Problem Statement

A small distribution center has to fulfill 50 customer orders, each consisting of 1 to 3 picker locations. A **single picker** walks from a depot, visits all picker locations required by an order or group of orders, and returns to the depot. The objective is to **minimize the total walking distance** for completing all 50 orders, subject to the operational constraint that the orders are grouped into **5 batches** of exactly **10 orders each**, with one picking tour per batch.

The problem decomposes into two interacting sub-problems:

1. **Order batching** — decide which 10 orders go into each of the 5 batches.
2. **Routing** — decide the sequence of picker locations and the path the picker walks within each batch.

The routing sub-problem alone is a variant of the **Steiner travelling salesman problem on a grid graph** (NP-hard in general); the multi-block layout requires routing methods designed for warehouses with cross aisles, such as the S-shape, return, mid-point, largest-gap, and combined heuristics first formalized by Roodbergen & De Koster (2001). The batching sub-problem is also NP-hard (Gademann & van de Velde, 2005). We therefore use heuristic algorithms for both layers and an exhaustive validation step to confirm correctness of the geometry and the assignment constraints.

---

## 3. Warehouse Layout and Coordinate System

### 3.1 Layout

The warehouse is laid out as four stacked blocks, each containing 18 parallel picking aisles aligned vertically with their neighbours (Figure 1 in the project brief):

- **Block 1** and **Block 2** — 10 picker locations per aisle side
- **Block 3** and **Block 4** — 12 picker locations per aisle side
- Cross-aisles separate adjacent blocks and run along the bottom and top of the warehouse
- The **depot** is located at the bottom-left corner of the warehouse
- Picker walking lines are at the centre of each aisle and each cross-aisle

Physical dimensions used in the meter-distance model:

| Parameter            | Value |
|----------------------|------:|
| Picking-aisle width  | 1 m   |
| Cross-aisle width    | 3 m   |
| Rack depth           | 1 m   |
| Rack length          | 2 m   |
| Inter-aisle spacing  | 3 m   |
| Block heights        | 20 m, 20 m, 24 m, 24 m |

The black squares in Figure 3 of the project brief visualize all 100 picker locations referenced by the 50 orders; they are spread across all four blocks and all 18 aisles.

### 3.2 Picker-location coding

Each item location is coded as `b-x-y-R/L`:

- `b` ∈ {1, 2, 3, 4} — block number (1 = bottom)
- `x` ∈ {1 … 18} — aisle number (1 = leftmost)
- `y` — picker position within the block, numbered from bottom to top
- `R / L` — right or left side of the aisle

Because the picker stands at the centre of the aisle and both sides are within arm’s reach, the `R/L` flag does not affect walking distance.

### 3.3 Coordinate system used in the route files

To stay compatible with the project-provided demo file (`result-2666.csv`) we use an integer plotting coordinate system. Aisles map to:

```
[0, 39, 79, 118, 158, 197, 237, 276, 316, 355, 395, 434, 474, 513, 553, 592, 632, 671]
```

Cross-aisle lines (centres) appear at y ∈ {9, 161, 174, 326, 339, 518, 531, 710}. Within a block, picker `k` has y-coordinate:

- Blocks 1/2: `y_bottom + 21 + (k − 1) · 14`
- Blocks 3/4: `y_bottom + 24 + (k − 1) · 13`

These offsets exactly reproduce the demo file’s picker coordinates (e.g. `4-1-5-R` → `(0, 607)` matches the demo).

### 3.4 Meter-distance model

The travelled distance, however, is **always reported in meters** so that the result is physically meaningful and comparable to other warehouse implementations. A piecewise-linear interpolation maps the plotting `(x, y)` coordinates to meters using the following anchors:

```
x plotting units → x meters
0 → 0,  39 → 3,  79 → 6, …, 671 → 51

y plotting units → y meters
9 → 0, 161 → 20, 174 → 23, 326 → 43, 339 → 46, 518 → 70, 531 → 73, 710 → 97
```

Every leg of every route is converted via `dx_m + dy_m` rectilinear distance. This is implemented as `route_distance_meters(...)` in `warehouse.py`.

---

## 4. Methodology

### 4.1 Routing heuristics

For one batch the picker has a set of `(block, aisle, y)` picks. Inside each block, the picker can either *fully traverse* an aisle (enter on one cross-aisle, exit on the opposite cross-aisle) or *return* from the same cross-aisle it entered from. Three policies are implemented:

**S-shape** — Within each block, the aisles that contain picks are visited left to right. Each visited aisle is traversed in full, so the route looks like a snake (S). Implemented in `route_s_shape(...)`.

**Largest-gap** — Each aisle is entered as a return move (enter and exit on the same cross-aisle), reaching only as far as the furthest pick from that cross-aisle. The picker is implicitly choosing the largest gap between consecutive picks as the "skipped" portion. Implemented in `route_largest_gap(...)`.

**Combined** — For each aisle the picker decides locally between *full traversal* and *return*, selecting whichever costs less for that aisle's pick distribution:

- `full_cost = block_height`
- `return_cost = 2 × distance from the entry cross-aisle to the furthest pick on that side`
- Pick the cheaper option.

Implemented in `route_combined(...)`. This local decision rule is what produces the consistent improvement over either pure policy.

A small but important detail: when the picker leaves one block and enters the next, the entry side of the *first* aisle in the next block is set to whichever cross-aisle of the next block is closer to the picker’s current position. This avoids back-tracking through the cross-aisle that connects the blocks.

### 4.2 Order batching

Given the routing heuristics, the batching layer searches over partitions of the 50 orders into 5 batches of 10. We use a two-phase algorithm in `BatchOptimizer`:

**Phase 1 — Seeded greedy assignment**.
The five orders that are furthest from the depot and mutually far apart are chosen as **seeds** (a small farthest-first heuristic, similar to k-means++). The remaining 45 orders are then sorted by distance from the depot and each one is assigned to the batch where its addition causes the **smallest increase** in combined-route distance. This phase already gives a strong initial partition because expensive “outlier” orders are placed first.

**Phase 2 — 2-opt swap improvement**.
The algorithm iterates over all batch pairs (`i`, `j`) and tries every single-order swap between them. A swap is accepted only if it strictly reduces the sum of the two batch distances. The loop terminates when a full pass finds no improving swap or after a max-iteration cap (30). Distances are memoized in a cache so the same batch is never re-routed twice.

The batching objective is the **sum of the combined-route distances** over the five batches.

### 4.3 Single-tour baseline

For comparison we also route **all 50 orders in one walk**. This is what a small warehouse would do if it had no batching constraint at all. It is not the project’s required output, but it provides a useful lower-bound-ish baseline and quantifies the cost of having to make 5 separate tours.

---

## 5. Implementation Notes

The entire pipeline lives in `warehouse_project/warehouse.py` (≈ 550 lines, no external dependencies beyond `matplotlib`). Key design decisions:

- **One source file** — no notebook, no globals, no inline order data. The real `Order.csv` is read from the project folder by absolute path.
- **`PickLocation` dataclass** — immutable, with a cached `.coord` property.
- **Network-aware path generator** — `manhattan_path(a, b)` always routes via the nearest cross-aisle, so the picker never tries to walk diagonally through a rack.
- **Aisle visit primitive** — `visit_aisle(...)` handles the four cases (entry side × mode) once, and is reused by all three heuristics. This removes the inconsistency bugs that plagued the original team's submission.
- **Meter conversion** — `route_distance_meters(route)` performs piecewise-linear unit conversion **per leg**, so the meter values are exact for any leg that starts and ends at a known anchor (every leg in our routes does).
- **Validation pass** — `validate_outputs(...)` checks (i) exactly 5 batches × 10 orders, (ii) every order id 1..50 appears exactly once, (iii) every batch route starts and ends at the depot, and (iv) the reported meter distance equals the recomputed meter distance to within 0.11 m of rounding tolerance. The program raises if any check fails.
- **Plotting** — every batch×method combination produces a `route_batch_<i>_<method>.png` figure that shows the warehouse skeleton, picks (black dots), depot (red square), and the route polyline (blue).

`warehouse.py` passes `ReadLints` with no warnings.

---

## 6. Results

### 6.1 Final batches

The optimizer assigns the 50 orders into the following five batches (from `batch_assignment.csv`):

| Batch | Orders | Combined distance |
|------:|--------|------------------:|
| 1 | 4, 12, 24, 26, 27, 32, 37, 38, 44, 48 |  623.0 m |
| 2 | 6, 10, 18, 21, 23, 30, 39, 40, 42, 47 |  464.8 m |
| 3 | 17, 19, 20, 28, 31, 33, 34, 41, 43, 46 |  611.8 m |
| 4 | 1, 3, 5, 7, 8, 22, 25, 36, 45, 49     |  387.2 m |
| 5 | 2, 9, 11, 13, 14, 15, 16, 29, 35, 50  |  493.5 m |
| **Total** | — | **2 580.3 m** |

A useful sanity check: the assignment is not block-based bucketing — every batch contains picks from multiple blocks, which is exactly what we expect from a distance-minimizing optimizer because each individual order itself often spans 2–3 blocks.

### 6.2 Per-batch comparison across all three heuristics

The figures below are summarized from `summary_by_batch_and_method.csv`:

| Batch | S-shape | Largest-gap | Combined | Best-vs-S-shape |
|------:|--------:|------------:|---------:|---------------:|
| 1 | 748.0 m | 826.1 m | **623.0 m** | −16.7 % |
| 2 | 540.0 m | 591.6 m | **464.8 m** | −13.9 % |
| 3 | 716.0 m | 673.0 m | **611.8 m** | −14.6 % |
| 4 | 464.0 m | 543.3 m | **387.2 m** | −16.6 % |
| 5 | 560.0 m | 624.5 m | **493.5 m** | −11.9 % |
| **Total** | **3 028.0 m** | **3 258.5 m** | **2 580.3 m** | **−14.8 %** |

Observations:

- **Combined is the best heuristic on every single batch**, confirming that the per-aisle traversal-vs-return decision pays off across very different pick patterns.
- **Largest-gap is the worst overall**, but in Batch 3 it beats S-shape (673.0 m vs 716.0 m) — this is the batch with the most scattered picks, where a return-only policy avoids over-traversing.
- S-shape and Largest-gap have similar totals but very different per-batch characteristics; this is the standard textbook result and a useful sanity check on the implementation.

### 6.3 Single-tour baseline (no batching)

If the picker were allowed to walk *one* tour of all 50 orders, the totals from `summary_method_totals.csv` are:

| Method        | Single-tour distance |
|---------------|---------------------:|
| S-shape       | 1 776.0 m |
| Largest-gap   | 2 019.5 m |
| **Combined**  | **1 598.3 m** |

The 5-batch combined total (2 580.3 m) is **61 % longer** than the single-tour combined distance (1 598.3 m). That gap represents the operational cost of batching — primarily the repeated walks from depot to far-away blocks. This is expected and consistent with the warehouse-OR literature: batching is mostly justified by capacity constraints (cart size, time windows), not by distance alone.

### 6.4 Visualizations

A route diagram has been generated for every (batch, method) combination, plus the single-tour baseline. Key files in `warehouse_project/results/`:

- **Recommended set (per-batch, combined heuristic, this is the project submission)**:
  - `route_batch_1_combined.png`
  - `route_batch_2_combined.png`
  - `route_batch_3_combined.png`
  - `route_batch_4_combined.png`
  - `route_batch_5_combined.png`
- **Alternative heuristics for comparison**:
  - `route_batch_<i>_s_shape.png`
  - `route_batch_<i>_largest_gap.png`
- **Single-tour baselines (batch_index = 0)**:
  - `route_batch_0_s_shape.png`
  - `route_batch_0_largest_gap.png`
  - `route_batch_0_combined.png`

Each figure renders:

- the 18 aisle centerlines as light vertical lines,
- the 8 cross-aisle lines as horizontal lines,
- the picks for that batch as black dots,
- the depot as a red square at (0, 0),
- the route as a blue polyline,
- the batch index, method, and meter distance in the title.

> Figures to include in the final PDF (recommended): **`route_batch_1..5_combined.png`** as the main results, **`route_batch_0_combined.png`** to illustrate the single-tour baseline, plus the two alternatives **`route_batch_1_s_shape.png`** and **`route_batch_1_largest_gap.png`** in Section 6.5 for a heuristic-comparison side-by-side on the same batch.

### 6.5 Sample route deep-dive (Batch 4)

Batch 4 is the smallest in walking distance (387.2 m). Its route starts at the depot, enters block 1 along the bottom cross-aisle, picks at aisle 5 picker 6 in block 1, crosses to block 2 (aisle 9 picker 6 region), then jumps to block 3 (aisles 2, 3, 5, 7) and exits through block 3 to return to the depot. The combined heuristic chooses `full` traversal in block 1 (because picks are spread across the block height) and `return` in block 3 (because the picks cluster near the bottom of block 3). This per-aisle adaptive behaviour is exactly what the heuristic is designed to deliver and is visible in `route_batch_4_combined.png`.

---

## 7. Validation

Every run executes `validate_outputs(...)` at the end of the pipeline. The checks performed are:

1. The optimizer returns **exactly 5 batches** of **exactly 10 orders**.
2. The union of all batches equals `{1, 2, …, 50}` (no order missing, no order duplicated).
3. Every route in every output `batch_<i>_<method>.csv` starts at the depot `(0, 0)` and ends at the depot `(0, 0)`.
4. The `distance_of_this_batch` field in every output file equals the meter distance recomputed from the route polyline (tolerance ≤ 0.11 m for floating-point rounding).

All four checks pass for the current results. The program will refuse to print the final summary if any check fails.

In addition, `warehouse.py` is `ReadLints`-clean — no static-analysis warnings.

---

## 8. Discussion

### 8.1 Why combined wins on every batch

In a multi-block warehouse with non-uniform pick density (as is the case here — Block 1 and Block 4 carry most picks for several batches), the optimal traversal pattern of an aisle depends on where its picks sit relative to the entry cross-aisle. The combined heuristic encodes precisely this trade-off: when picks span most of the block height, full traversal saves the back-walk; when picks cluster near one end, a return move avoids walking past empty rack space.

This is also the intuition supporting the **Roodbergen & De Koster (2001)** combined heuristic, which is the closest published cousin to the one implemented here.

### 8.2 Batching effect

The 5-batch combined total (2 580.3 m) is 61 % above the single-tour combined total (1 598.3 m). The extra distance is dominated by the **depot↔block-4 leg** which has to be walked once per batch. Reducing the number of batches (e.g., from 5 to 3) would reduce this overhead, but the project's batch size constraint of 10 orders per batch is a hard requirement.

### 8.3 Comparison with the project demo

The project demo file `result-2666.csv` reports a total of 2 666 (combined heuristic) in the demo's own integer coordinate units. That number is **not** in meters and is not directly comparable to ours; we verified this by recomputing the Manhattan distance of the demo's plotted polyline and obtained 72 225 (raw coordinate units), confirming the demo uses a hidden distance scaling rather than a meter model. Our output uses an explicit and reproducible meter model so distances are physically meaningful.

### 8.4 Future work

- **Exact MILP solution**. With only 50 orders and 5 batches of 10, the exact set-partitioning formulation of Gademann & van de Velde (2005) is solvable in practice and would give a true optimum to compare against.
- **Routing within an order**. Orders with 3 picks could be visited in their own internal best order — currently the picker visits picks in the order naturally produced by the heuristic.
- **Adaptive batching with route-aware k-means**. A k-medoids variant in the meter-distance metric (instead of centroid Manhattan) could speed up convergence with no quality loss.
- **Cross-aisle width sensitivity**. If aisle dimensions changed (e.g., narrower cross-aisle), the cross-aisle traversal cost would change accordingly; the meter conversion model makes this a one-line change.

---

## 9. Conclusion

This project delivers a working, validated, end-to-end implementation of the order-batching-and-pick-routing problem for a four-block, 18-aisle warehouse:

- The real `Order.csv` instance is parsed and 50 orders are split into 5 batches of 10 each.
- Three routing heuristics are implemented from scratch (`route_s_shape`, `route_largest_gap`, `route_combined`) with correct multi-block handling and per-aisle adaptive decisions.
- A two-phase batching optimizer (farthest-first seeding plus 2-opt swap) is used with the combined-heuristic distance as objective.
- All distances are reported in **meters** using a calibrated coordinate-to-meter conversion model.
- The submission deliverables are produced automatically: 5 batch text files (and CSV mirrors), per-batch and per-method summaries, and route visualizations.
- Total walking distance with the combined heuristic = **2 580.3 m**, **14.8 % better** than S-shape and **20.8 % better** than Largest-gap.

The project demonstrates not only the implementation of standard warehouse routing heuristics, but also a clean integration of routing and batching layers, with a physically meaningful distance metric and an explicit validation step that confirms the outputs satisfy the project's constraints.

---

## 10. References

1. De Koster, R., T. Le-Duc and K. J. Roodbergen (2007). *Design and control of warehouse order picking: A literature review.* European Journal of Operational Research, 182(2), 481–501.
2. Roodbergen, K. J. (2001). *Layout and routing methods for warehouses.* Ph.D. thesis, RSM Erasmus University.
3. Roodbergen, K. J. and R. de Koster (2001). *Routing methods for warehouses with multiple cross aisles.* International Journal of Production Research, 39(9), 1865–1883.
4. Gademann, N. and S. van de Velde (2005). *Order batching to minimize total travel time in a parallel-aisle warehouse.* IIE Transactions, 37(1), 63–75.
5. Manzini, R. (2012). *Warehousing in the Global Supply Chain*, Springer (Chapter 6).

---

## Appendix A — File index

| File | Purpose |
|------|---------|
| `warehouse_project/warehouse.py` | Implementation (load orders, routing, batching, outputs, validation) |
| `warehouse_project/PROJECT_UNDERSTANDING.md` | Project specification notes |
| `warehouse_project/REPORT.md` | This report |
| `warehouse_project/results/batch_assignment.csv` | Final order partition into 5 batches |
| `warehouse_project/results/summary_method_totals.csv` | Total walking distance per heuristic |
| `warehouse_project/results/summary_by_batch_and_method.csv` | Per-batch × per-method distances |
| `warehouse_project/results/batch_<i>_<method>.txt` | Project-format submission output (one per batch and method) |
| `warehouse_project/results/batch_<i>_<method>.csv` | CSV mirror of the txt file |
| `warehouse_project/results/route_batch_<i>_<method>.png` | Route visualization |
| `warehouse_project/results/batch_0_*` | Single-tour-baseline equivalents (all 50 orders in one walk) |

## Appendix B — How to reproduce

From a Python 3.10+ environment with `matplotlib` installed:

```
python "c:\projects\warehouse_project\warehouse.py"
```

The script:

1. Reads `Order.csv` from the project-provided folder.
2. Runs the batching optimizer (seeded greedy + 2-opt swap).
3. Routes every batch with all three heuristics.
4. Writes the txt/csv/png deliverables under `results/`.
5. Runs the validation pass and prints the headline totals to stdout.

A successful run prints:

```
=== Batch totals by method (5 batches) ===
s_shape: 3028.0 m
largest_gap: 3258.5 m
combined: 2580.3 m
=== Single tour totals (all 50 orders) ===
single_s_shape: 1776.0 m
single_largest_gap: 2019.5 m
single_combined: 1598.3 m
Outputs written to: c:\projects\warehouse_project\results
```
