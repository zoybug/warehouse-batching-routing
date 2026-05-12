# Warehouse Project — Order Batching & Pick Routing

> Working notes after reading the brief
> (`Warehouse course project 2025/Given topic course project-order batch and routing/Warehouse project-2024.docx`),
> the order file (`Order.csv`), the demo result (`result-2666 (demo,…).csv`),
> and inspecting **Figure 1 (Warehouse Layout)** and **Figure 3 (Picker Locations
> in the 50 orders)**. Everything we will need to implement the project is
> captured here so we don't have to re-read the source files later.

---

## 1. What the project asks us to do

Three deliverables, in order:

1. **Routing heuristics for a multi-block warehouse**, applicable to a layout
   with cross-aisles dividing the warehouse into blocks:
   - S-shape (a.k.a. traversal) heuristic
   - Largest-gap heuristic
   - Combined heuristic
   - *Exact algorithm is encouraged but not compulsory.*
2. **Order-batching algorithm** that uses one of the routing heuristics above
   to group orders into a **fixed number of batches** so that the **total
   travel distance** across all batches is minimised.
3. **Test on the given instance**:
   - Input: 50 orders in `Order.csv`, 1–3 lines each (≤ 3 picker locations
     per order).
   - Group all 50 orders into **exactly 5 batches of exactly 10 orders**.
   - Construct one picking route per batch.
   - Output one text file **per batch** (5 files total) in the demo format
     (see §5 below). Coordinate-system and route-visualisation outputs are
     encouraged.

Languages allowed: C++, C#, Java, Python (or any reasonable alternative).

### Grading criteria (from the brief)

- Completeness of the work.
- Quality of the output.

So our submission must be self-contained, reproducible and well-presented.

---

## 2. Warehouse layout (Figure 1 + the brief)

### 2.1 Topology

```
+-------------------+-------------------+ ... +-------------------+   y_top
|                                                                  |
|                            Block 4   (12 pickers / aisle side)   |
|                                                                  |
+------------------------- cross aisle 3 --------------------------+
|                                                                  |
|                            Block 3   (12 pickers / aisle side)   |
|                                                                  |
+------------------------- cross aisle 2 --------------------------+
|                                                                  |
|                            Block 2   (10 pickers / aisle side)   |
|                                                                  |
+------------------------- cross aisle 1 --------------------------+
|                                                                  |
|                            Block 1   (10 pickers / aisle side)   |
|                                                                  |
+------------------------- bottom cross aisle --------------------+
DEPOT (bottom-left corner)
```

- **4 blocks**, stacked vertically (Block 1 at the bottom, Block 4 at the top).
- Each block has **18 picking aisles** running vertically (aisle numbers
  `1..18`, left-to-right). Aisles in different blocks are vertically aligned.
- Block 1 and Block 2 each have **10 picker locations per side per aisle**.
- Block 3 and Block 4 each have **12 picker locations per side per aisle**.
- Picker locations are numbered `1..10` (or `1..12`) **from bottom to top**
  inside each block.
- **Green lines** in the figure are the path network (the centre lines of
  every aisle and cross-aisle). The picker walks only along the green lines.
- **Depot** is in the bottom-left corner, where every picker tour starts and
  ends.

### 2.2 Physical dimensions

| parameter           | value |
| ------------------- | -----:|
| Picking aisle width |  1 m  |
| Cross-aisle width   |  3 m  |
| Rack depth          |  1 m  |
| Rack length (one picker location's footprint along the aisle) | 2 m |

The green path line is in the **middle** of the aisle (so the picker is
always at the aisle centre, with racks on either side).

### 2.3 Total counts (useful for sizing arrays)

| quantity                                        | value |
| ----------------------------------------------- | -----:|
| Aisles per block                                |   18  |
| Picker locations per aisle side (Block 1, 2)    |   10  |
| Picker locations per aisle side (Block 3, 4)    |   12  |
| Picker locations per aisle (both sides, Block 1/2) | 20 |
| Picker locations per aisle (both sides, Block 3/4) | 24 |
| Picker locations per block (Block 1, 2)         |  18 × 20 = 360 |
| Picker locations per block (Block 3, 4)         |  18 × 24 = 432 |
| **Total picker locations in the warehouse**     |  2 × 360 + 2 × 432 = **1 584** |

### 2.4 Picker-location coding `b-x-y-R/L`

| field | meaning |
| ----- | ------- |
| `b`   | block number, `1..4`, bottom to top |
| `x`   | aisle number, `1..18`, left to right |
| `y`   | picker location within the aisle, `1..10` (Block 1/2) or `1..12` (Block 3/4), bottom to top inside the block |
| `R` / `L` | right or left side of the aisle (which rack to pick from) |

Each picker-location code corresponds to **2 item locations** (one in the
left rack, one in the right rack). For routing purposes we only need the
`(b, x, y)` triple — the picker always walks down the aisle centre, so the
`R/L` flag doesn't change where the picker stands.

Example from the brief: the red dot in Figure 1 is at picker location
`3-12-7-L` — Block 3, aisle 12, picker 7, left side.

---

## 3. Order data (`Order.csv`, Figure 3)

- **50 orders** total, identified `Order-1 … Order-50`.
- Each order has **1 to 3 order lines**; each line is a single picker
  location written in the `b-x-y-R/L` form.
- File format is plain CSV with two columns: `order_id, picker_location`,
  one line per **order line** (so an order with 3 lines occupies 3 rows).
- Figure 3 visualises every picker location appearing in the 50 orders as a
  black square overlaid on the warehouse grid — useful to sanity-check that
  every order line has been parsed correctly.

### 3.1 Quick stats of the instance

| metric                                | value |
| ------------------------------------- | -----:|
| Number of orders                      |   50  |
| Total order lines (= total picks)     |  100  (`Order.csv` has 100 rows) |
| Orders with 1 line                    |   10  |
| Orders with 2 lines                   |   32  |
| Orders with 3 lines                   |    8  |
| Blocks touched                        | all 4 |
| Aisles touched                        | all 18|

(*The single-line orders are Orders 1–10; from Order 11 onwards every order
has 2 or 3 lines.*)

---

## 4. Coordinate system (reverse-engineered from `result-2666.csv`)

The demo result uses an integer 2-D coordinate system. We will adopt the
same system so our output is directly comparable to the demo.

### 4.1 x-axis (aisle index → x-coordinate)

Aisle numbers `1..18` map to x values

```
[0, 39, 79, 118, 158, 197, 237, 276, 316, 355, 395, 434, 474, 513, 553, 592, 632, 671]
```

i.e. consecutive aisle centres are spaced **alternately 39 and 40** integer
units apart (the irregularity comes from rounding `~39.5` units between
adjacent aisle centres). For our own implementation we can use a perfectly
uniform spacing of `40` units between aisles if we don't need to reproduce
the demo's distances exactly — the relative geometry is unchanged.

### 4.2 y-axis (block / cross-aisle → y-coordinate)

The path network has **6 horizontal cross-aisle lines** (centre lines):

| line | meaning                              | y |
| ---- | ------------------------------------ | -:|
| 1    | bottom cross-aisle (depot's row)     |   9 |
| 2    | top edge of Block 1                  | 161 |
| 3    | bottom edge of Block 2               | 174 |
| 4    | top edge of Block 2                  | 326 |
| 5    | bottom edge of Block 3               | 339 |
| 6    | top edge of Block 3                  | 518 |
| 7    | bottom edge of Block 4               | 531 |
| 8    | top cross-aisle (top edge of Block 4)| 710 |

Pairs (2,3), (4,5), (6,7) describe the **3 internal cross-aisles** that
separate the 4 blocks — the picker has to walk a fixed 13-unit gap to cross
each one. The depot is at `(0, 0)`, below the bottom cross-aisle.

### 4.3 Picker-location y inside a block

Working from the demo's visited picker coordinates:

| location                       | y inside block (relative to bottom-cross-aisle of block) |
| ------------------------------ | -:|
| Block 1/2 picker `k` (k = 1..10) | `21 + (k-1) · 14`  → y values 21, 35, 49, 63, 77, 91, 105, 119, 133, 147 (added to the block's bottom-cross-aisle y) |
| Block 3/4 picker `k` (k = 1..12) | `24 + (k-1) · 13`  → y values 24, 37, 50, 63, 76, 89, 102, 115, 128, 141, 154, 167 |

So for example:

- `1-7-1-R` → `(x=237, y=9+21=30)`     ✓ matches `(237, 30)` in the demo
- `4-1-5-R` → `(x=0,   y=531+24+4·13=607)` ✓ matches `(0, 607)` in the demo
- `3-12-7-L` → `(x=434, y=339+24+6·13=441)` (the red-dot example from Fig.1)

We can implement the location → coordinate map as a small helper function
`loc_to_xy(b, x, y_idx)`.

### 4.4 Travel distance

The demo uses **rectilinear (Manhattan) distance** along the green path
network: a leg from `(x1, y1)` to `(x2, y2)` costs `|x2 - x1| + |y2 - y1|`,
because the picker is constrained to walk only along aisles and cross-aisles
(no diagonal moves through the racks). The route stores a sequence of
co-ordinate vertices and the **batch distance** is the sum of the leg
distances.

---

## 5. Output / submission format (from the demo `result-2666.csv`)

One CSV with header `batch_index, order_in_batch, distance_of_this_batch, route`
and **one row per batch**. For our submission we will write **one text file
per batch** (5 files total).

Example row (Batch 1 from the demo):

```
1, 24|37|27|26|44|32|43|50|29|6, 545.5, (0,0)|(0,531)|(0,531)|(0,607)|(0,531)|(237,531)| … |(0,9)
```

Fields:

- `batch_index` — `1..5`.
- `order_in_batch` — order ids contained in the batch, separated by `|`.
- `distance_of_this_batch` — total rectilinear distance of the route, in
  coordinate units.
- `route` — sequence of `(x, y)` vertices visited, separated by `|`.
  Must start at the depot `(0, 0)` and end at the depot.

The demo achieves a total of 2 666 units (combined heuristic, distances
545.5, 523.5, 524.5, 563.5, 509). Our goal is to **match or beat** that.

---

## 6. Routing methods (concept refresher)

These are the three heuristics we must implement; full pseudo-code will go
in the code repo, but the conceptual cheat-sheet is here.

### 6.1 S-shape (traversal) heuristic

- Visit aisles **in order** of x (or in the order they contain at least one
  pick).
- For each visited aisle, **traverse it entirely** from one cross-aisle to
  the next.
- Switch direction at the cross-aisle, so the route looks like a snake (S).
- Easy to extend to multi-block: at each cross-aisle decision, choose which
  block(s) to enter next; within a block apply the standard S-shape.

### 6.2 Largest-gap heuristic

- For each aisle that contains at least one pick, determine the **largest
  un-picked segment**: the longest stretch of the aisle that the picker does
  *not* have to walk through.
- Enter the aisle from the **closer cross-aisle**, walk only as far as the
  furthest pick on that side, then return.
- The "largest gap" is left un-traversed in both halves of the aisle.
- Switch aisles via the cross-aisle closest to the next pick.
- Multi-block extension: handle each block independently, connected through
  the top/bottom cross-aisles of each block.

### 6.3 Combined heuristic

- For each aisle decide *independently* whether to S-shape or largest-gap
  it, based on which gives the shorter local detour.
- Often outperforms either pure heuristic on instances where pick density
  varies between aisles.
- This is the method used in the demo (`result-2666.csv`).

### 6.4 Order-batching layer

- Pick a **clustering heuristic** to group orders into batches. Two
  classical choices:
  - **Seed-and-add (savings)**: pick a seed order with the largest
    "footprint" (e.g. spans most blocks/aisles), greedily add the order
    whose addition increases the batch's tour length the least, until the
    batch reaches 10 orders.
  - **Cluster-first / route-second**: cluster the orders' picker locations
    in the warehouse (e.g. by aisle-cross-aisle centroid), then snap orders
    to clusters subject to the 10-orders-per-batch constraint.
- The objective is the **sum of the 5 tour lengths** computed by the
  chosen routing heuristic (combined heuristic by default).
- Local-search improvement (swap an order between two batches if it reduces
  total distance) is cheap and usually pays off.

---

## 7. Implementation plan (preview — we will execute in the next step)

1. Parse `Order.csv` into a list of orders, each a list of `(b, x, y, side)`
   picker locations.
2. Implement `loc_to_xy(b, x, y_idx)` using the coordinate map of §4.
3. Implement the three routing heuristics, returning `(distance, route_vertices)`
   for a given set of picker locations.
4. Implement an order-batching algorithm (seed-and-add with local-search
   improvement) using the combined-heuristic distance as objective.
5. Run the full pipeline on the 50-order instance, write 5 batch text files
   matching the demo schema.
6. Produce a routing-visualisation figure per batch (matplotlib).
7. Report the totals and compare against the 2 666-unit demo baseline.

---

## 8. Files in this folder (current and planned)

| file                           | purpose                                |
| ------------------------------ | -------------------------------------- |
| `PROJECT_UNDERSTANDING.md`     | this document                          |
| *(planned)* `warehouse.py`     | layout, routing & batching code        |
| *(planned)* `results/batch_1.txt` … `batch_5.txt` | submission outputs |
| *(planned)* `results/route_batch_*.png` | visualisations               |
| *(planned)* `REPORT.md`        | final write-up                         |

---

## 9. Source files referenced

- `Warehouse course project 2025/Given topic course project-order batch and routing/Warehouse project-2024.docx`
- `Warehouse course project 2025/Given topic course project-order batch and routing/Order.csv`
- `Warehouse course project 2025/Given topic course project-order batch and routing/result-2666 (demo,…).csv`
- Figure 1 — Warehouse layout (image shown in the brief).
- Figure 3 — Picker locations of the 50 orders (image shown in the brief).
