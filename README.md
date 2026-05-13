# Warehouse Order Batching and Pick Routing

This repository is a complete rework of a course project on **order batching** and **picker routing** in a multi-block warehouse. The original notebook mixed fabricated order data with inconsistent coordinates and routing logic. Here, the code reads the real order file, respects the layout from the project brief, optimizes batches, routes with three standard heuristics, reports distances in metres, and validates outputs.

## Academic context

This work was completed as part of the **Warehouse Modelling and Analysis** course in the **Master's in Logistics Engineering and Management** at **Tsinghua University**.

- Original course project completion: **May 2025**
- Repository cleanup and public packaging happened later (current push)

## What was done

**Specification.** `PROJECT_UNDERSTANDING.md` records the warehouse topology, coordinate system, picker location codes, and output format expected by the assignment.

**Implementation.** `warehouse.py` is the single source of truth. It parses `Order.csv`, maps locations to coordinates, builds shortest rectilinear paths through cross-aisles, implements S-shape, largest-gap, and combined routing per aisle and block, batches fifty orders into five batches of ten using a seed-and-add heuristic plus local search, converts route geometry to physical metres, and writes batch text files, CSV mirrors, route PNGs, and summary tables under `results/`.

**Validation.** A validation pass checks batch sizes, order coverage, depot closure on routes, and consistency between stored distances and recomputed metre distances.

**Report.** `REPORT.md` is the written analysis with tables and references to the generated figures.

## Repository layout

| Path | Purpose |
|------|---------|
| `warehouse.py` | Full pipeline: load orders, batch, route, export, validate |
| `PROJECT_UNDERSTANDING.md` | Layout and requirements notes |
| `REPORT.md` | Detailed report with results and figure references |
| `results/` | Batch files, CSV summaries, and route images |

## Data dependency

The script expects an **Order.csv** file in the format from the course pack (fifty orders, picker location codes). A copy is **not** bundled here because it lives with the original course materials. Before you run:

1. Place `Order.csv` next to `warehouse.py`, or  
2. Edit `INPUT_ORDERS` near the top of `warehouse.py` to point to your copy.

`BASE_DIR` and `RESULTS_DIR` already use `Path(__file__).resolve().parent`, so no extra path edits are needed for normal GitHub clones.

## Requirements

Python 3.10 or newer. Dependencies: `numpy`, `pandas`, `matplotlib`, `scipy` (shortest paths on the aisle graph).

```bash
pip install numpy pandas matplotlib scipy
```

## How to run

After `Order.csv` is reachable:

```bash
python warehouse.py
```

Outputs appear under `results/`. See `REPORT.md` for how to read the summaries and figures.

## Methods in brief

- **Batching:** farthest-first style seeds, greedy assignment by marginal tour length under the combined heuristic, then pairwise swap improvement.  
- **Routing:** S-shape full aisle traversal, largest-gap return legs, and combined per-aisle choice by local cost.  
- **Distance:** integer plot coordinates internally; reported batch totals in **metres** using the brief dimensions.

## Documentation map

- This README: scope and how to run.  
- `PROJECT_UNDERSTANDING.md`: geometry and data conventions.  
- `REPORT.md`: narrative, tables, and figure names.

## License and use

Course and portfolio use. Attribute the original assignment source if you publish a fork.
## Note

This repository is an adapted public version of a course project. It preserves the main idea and learning purpose of the original work, but some details, datasets, methods, and presentation elements have been modified for sharing and educational use.

This work is provided in good faith as a reference only and should not be copied or submitted as academic work by others. Thank you! 
