# Instant hub re-solve in the browser (CLIPPER-style shortlisting)

Code: `web/js/clipper.js` (solver, runs in browser and node), `web/js/exact.js` (HiGHS-WASM exact solve), `web/js/planner.js` (Plan mode UI), `scripts/clipper_export.py`, `clipper_milp.py`, `clipper_bench.js`, `clipper_compare.py`, `clipper_scale.js/.py`. Results: `outputs/clipper_benchmark.json`, `outputs/clipper_scaling.json`, `web/data/milp_lattice.json`.

## What we took from the paper
RES_087 (Teusch, Mueller, Sester, SIGSPATIAL 2026): rank candidates once by singleton coverage inside proposal groups; each round build a bounded pool of K feasible candidates per group, recompute EXACT current marginal gains for the pool only, check every hard constraint (exclusions, locks, cap, budget, spacing) before insertion, record a replay fingerprint, expand to a full scan if a truncated pool could hide gain. Groups are k-means clusters (about 62 candidates each).

## Planning model (ours, not the paper's)
Demand points are the 994 interchange clusters with onward rides w_d/day (gravity model, capture, fare elasticity). A hub covers demand points within a pick-up walk radius R (1.32 x Euclid, default 400 m), counted once, so overlap makes the objective submodular. Objective (EGP/month, linearised): sum over covered d of w_d m_d minus fixed cost per hub, with m_d = 30 x contribution_d - vehicle fixed cost / utilisation cap. Constraints: hub cap, capex budget, minimum spacing, excluded areas or hubs, pinned hubs. The same model is solved exactly as a MILP (HiGHS, `clipper_milp.py`). The profit shown in the app KPI strip is re-evaluated with the full Erlang-B fleet model (not linearised). All demand figures inherit the model's assumptions; nothing here is observed ridership.

## Results on our real instance (994 candidates)
438 scenarios: 288 lattice points (spacing x cap x fare x capture x budget) and 150 random ones with exclusions, pins, radius and utilisation changes. 31 random scenarios were dropped because the MILP was infeasible (pins conflicting with spacing or budget) or had no profitable hub.
| | lattice (n=288) | random (n=119 solved) |
|---|---|---|
| exact MILP (Python HiGHS), mean / max time | 88 ms / 1.1 s | 158 ms / 3.4 s |
| plain full-scan greedy: mean gap, p95, max to MILP | 0.06%, 0.28%, 1.0% | 0.28%, 1.4%, 3.0% |
| CLIPPER K=8 (no polish): mean gap, max | 0.14%, 2.3% | 0.70%, 16.5% |
| CLIPPER K=8 + swap polish (what the app runs): mean, p95, max | 0.06%, 0.28%, 1.0% | 0.30%, 1.4%, 4.7% |
| app solve time mean / max | 0.5 ms / 1.9 ms | 0.5 ms / 3.2 ms |
Gain evaluations: CLIPPER K=8 uses 10.8x fewer than full greedy (6.4x at K=16, 25x at K=2). Polished solutions hit the exact optimum in 68% (lattice) and 62% (random) of scenarios.

**Honest reading.** At 994 candidates plain greedy already takes 0.25 ms and the exact MILP only 0.09 s natively, so shortlisting is not what makes the app instant; the in-browser solver and the cheap exact check (HiGHS WebAssembly, 0.1-1 s, verified live in the app) are. Wall-clock speed-up of CLIPPER over full greedy at this size is only about 2x (1.5-2.7x depending on K), though evaluations drop 6-26x. CLIPPER also does not beat plain greedy on quality in our random scenarios (mean gap 0.30% vs 0.28%).

## Scaling (the regime the paper targets)
Disjoint tiled copies of the instance, cap 60 hubs per copy, spacing 500 m, K=8 (single JS run, JS greedy as control):
| candidates | full greedy | CLIPPER | speed-up | gain evals ratio | MILP | gaps (greedy / CLIPPER to MILP) |
|---|---|---|---|---|---|---|
| 994 | 1.9 ms | 2.4 ms | 0.8x | 11x | 0.04 s | 0.27% / 0.27% |
| 3,976 | 24 ms | 5.1 ms | 4.8x | 10x | 0.18 s | 0.27% / 0.27% |
| 15,904 | 408 ms | 150 ms | 2.7x | 11x | 1.9 s | 0.27% / 0.27% |
| 59,640 | 5.4 s | 2.1 s | 2.5x | 11x | 23.5 s | 0.28% / 0.27% |
So we reproduce the qualitative claim (about 10x fewer exact gain evaluations, coverage within 0.01 pt of full greedy) but only a 2.5-5x wall-clock gain, not the paper's 13.6-28.9x; our per-round pool scan over thousands of groups has overhead the paper's implementation avoids, and our greedy control is already lazy-free but simple. Tiles are synthetic copies, so the 60k row shows scale, not new geography. Timings are single-machine JS (node 22) and not repeated at 60k.

## In the app (Plan mode)
Sliders (fare, capture, hub cap, spacing, budget, pick-up radius, plus utilisation, vehicle life, elasticity), click a candidate to exclude / pin it, or block an area. Each change re-solves in about 1-10 ms. A comparison card shows CLIPPER vs plain greedy vs exact MILP: precomputed for lattice settings, or solved live in the browser with HiGHS-WASM (self-hosted, sha256-verified, falls back to CLIPPER only if the check fails). Verified in headless Chrome: live exact at fare x1.15 took 118 ms and equalled the browser solver (EGP 410,454/month).

## Limits
Linearised fleet cost in the optimiser (full Erlang model only in the KPI evaluation); coverage radius model is ours; replay fingerprints are produced (`fingerprint` field) but no replay log UI; the paper's group quotas and conflict classes are not used.
