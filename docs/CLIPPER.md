# Instant hub re-solve in the browser (CLIPPER-style shortlisting)

Code: `web/js/clipper.js` (solver, runs in browser and node), `web/js/exact.js` (HiGHS-WASM exact solve), `web/js/planner.js` (Plan mode UI), `scripts/clipper_export.py`, `clipper_milp.py`, `clipper_bench.js`, `clipper_compare.py`, `clipper_scale.js/.py`, scenario list `scripts/clipper_scenarios.json`. Results: `outputs/clipper_benchmark.json`, `outputs/clipper_scaling.json`, `web/data/milp_lattice.json`.

## What we took from the paper
RES_087 (Teusch, Mueller, Sester, SIGSPATIAL 2026): rank candidates once by singleton coverage inside proposal groups; each round build a bounded pool of K feasible candidates per group, recompute EXACT current marginal gains for the pool only, check every hard constraint (exclusions, locks, cap, budget, spacing) before insertion, record a replay fingerprint, expand to a full scan if a truncated pool could hide gain. Groups are k-means clusters (about 62 candidates each).

## Planning model (ours, not the paper's)
Demand points are the 994 interchange clusters with feeder rides w_d/day from the **revealed-behaviour demand model**, the same one the Explore tab uses (`analysis_v2/out/hub_zones_v2_revealed.csv`): rides at the assumed share won w = 8% (`r8` in `web/data/candidates.json`), scaled linearly in w and by fare^-elasticity. The slider "Riders won from tuktuk and taxi" is w; it is an assumption and cannot be measured from the data. (Until 2026-11-30 this tab ran on the first model with a flat 5% capture rate; all numbers below are from the re-run.) A hub covers demand points within a pick-up walk radius R (1.32 x Euclid, default 400 m), counted once, so overlap makes the objective submodular. Objective (EGP/month, linearised): sum over covered d of w_d m_d minus fixed cost per hub, with m_d = 30 x contribution_d - vehicle fixed cost / utilisation cap. Constraints: hub cap, capex budget, minimum spacing, excluded areas or hubs, pinned hubs. The same model is solved exactly as a MILP (HiGHS, `clipper_milp.py`). The profit shown in the app KPI strip is re-evaluated with the full Erlang-B fleet model (not linearised). All demand figures inherit the model's assumptions; nothing here is observed ridership.

## Results on our real instance (994 candidates)
438 scenarios: 288 lattice points (spacing 0/500/1000 m x cap 10/20/40/60 x fare 0.8/1/1.3/1.6 x share won 5/8/12% x budget none/EGP 5 M) and 150 random ones with exclusions, pins, radius and utilisation changes. 31 random scenarios were dropped because the MILP was infeasible (pins conflicting with spacing or budget) or had no profitable hub.
| | lattice (n=288) | random (n=119 solved) |
|---|---|---|
| exact MILP (Python HiGHS), mean / max time | 66 ms / 0.67 s | 82 ms / 1.6 s |
| plain full-scan greedy: mean gap, p95, max to MILP | 0.14%, 0.66%, 1.6% | 0.26%, 1.5%, 2.5% |
| CLIPPER K=8 (no polish): mean gap, max | 0.21%, 2.7% | 0.63%, 17.0% |
| CLIPPER K=8 + swap polish (what the app runs): mean, p95, max | 0.12%, 0.57%, 1.5% | 0.22%, 1.4%, 2.5% |
| app solve time mean / max | 0.5 ms / 2.1 ms | 0.5 ms / 3.3 ms |
Gain evaluations: CLIPPER K=8 uses 10.4x fewer than full greedy (6.1x at K=16, 29x at K=2). Polished solutions hit the exact optimum in 62% (lattice) and 60% (random) of scenarios.

**Honest reading.** At 994 candidates plain greedy already takes 0.24 ms and the exact MILP only 0.07 s natively, so shortlisting is not what makes the app instant; the in-browser solver and the cheap exact check (HiGHS WebAssembly, 0.1-1 s, verified live in the app) are. Wall-clock speed-up of CLIPPER over full greedy at this size is only about 2x (1.5-2.8x depending on K), though evaluations drop 6-29x. On quality the polished CLIPPER and plain greedy are equivalent (mean gap 0.12% vs 0.14% on the lattice, 0.22% vs 0.26% on random scenarios).

## Scaling (the regime the paper targets)
Disjoint tiled copies of the instance, cap 60 hubs per copy, spacing 500 m, K=8 (single JS run, JS greedy as control):
| candidates | full greedy | CLIPPER | speed-up | gain evals ratio | MILP | gaps (greedy / CLIPPER to MILP) |
|---|---|---|---|---|---|---|
| 994 | 0.6 ms | 1.0 ms | 0.6x | 10x | 0.03 s | 0.03% / 0.03% |
| 3,976 | 9.0 ms | 2.9 ms | 3.0x | 10x | 0.11 s | 0.03% / 0.03% |
| 15,904 | 205 ms | 54 ms | 3.8x | 10x | 0.84 s | 0.03% / 0.03% |
| 59,640 | 2.3 s | 0.81 s | 2.8x | 10x | 9.9 s | 0.03% / 0.03% |
So we reproduce the qualitative claim (about 10x fewer exact gain evaluations, coverage within 0.01 pt of full greedy) but only a 2.8-3.8x wall-clock gain, not the paper's 13.6-28.9x; our per-round pool scan over thousands of groups has overhead the paper's implementation avoids, and our greedy control is already lazy-free but simple. Tiles are synthetic copies, so the 60k row shows scale, not new geography. Timings are single-machine JS (node 22) and not repeated at 60k.

## In the app (Plan mode)
Sliders (fare, share of paid last-leg riders won, hub cap, spacing, budget, pick-up radius, plus utilisation, vehicle life, elasticity), click a candidate to exclude / pin it, or block an area. Each change re-solves in about 1-10 ms. A comparison card shows CLIPPER vs plain greedy vs exact MILP: precomputed for lattice settings, or solved live in the browser with HiGHS-WASM (self-hosted, sha256-verified, falls back to CLIPPER only if the check fails).

## Limits
Linearised fleet cost in the optimiser (full Erlang model only in the KPI evaluation); coverage radius model is ours; replay fingerprints are produced (`fingerprint` field) but no replay log UI; the paper's group quotas and conflict classes are not used.
