# Rebalancing study: OR vs multi-agent RL for the hub system

> **Read this first: there are no Cairo trip records.** Every demand number in this study is **SIMULATED** from the project's calibrated gravity model (per-hub daily rides from `outputs/hub_zones.csv`, destination flows from `pairs_beta_grid.parquet`, hourly microbus-alighting profile from `clusters.parquet`, whose OD part was calibrated to real TfC survey trips) plus an **assumed** commuter-peak shape. The results compare policies *inside this model*. They are not forecasts of real Cairo service levels, and no policy was validated on real micromobility data. (The public bike-share benchmark with the same code is a separate step.)

Code: `rl_rebalance/` (`sim.py`, `baselines.py`, `rl.py`, `cairo_instance.py`, `README_API.txt`), `scripts/rebalance_*.py`. Math of the OR model: `docs/OR_MODEL_REBALANCING.md`. Results: `outputs/rebalance_results.json`, replay data `web/data/rebalance.json`, figures `rl_rebalance/figs/`.

## 1. What was built
1. **Simulator** (`sim.py`, numpy, vectorised over a batch of seeds, gym-like `reset/step`). It is generic: it takes station coordinates, capacities, initial inventory and an hourly OD rate tensor `[day][hour][origin][dest]` (or realised counts), and knows nothing about Cairo. Cairo loading is in `cairo_instance.py`.
2. **Baselines** (`baselines.py`): no rebalancing, tuned threshold/greedy, rolling hourly min-cost flow (the project's earlier logic), and a rolling-horizon time-expanded LP (OR-MPC) using the forecast.
3. **HAGAS-style multi-agent PPO** (`rl.py`, PyTorch CPU): one agent per hub, shared trunk, learnable ID embeddings, policy heads shared inside agent groups, adaptive re-grouping.
4. **Evaluation** on held-out days, a demand surge and a hub outage, 30 seeds each, bootstrap 95% CIs and paired comparisons.

## 2. Simulator (what is modelled)
- **System:** the 51 hubs selected by the recommended design B (`hub_zones.csv`, `selected == True`; 313 vehicles, 2,294 rides/day at base). This is the first (flat 5% capture) demand model (the web app's Plan tab uses it too; the Explore sliders now use the v2 model). The v2 revealed-behaviour model in `docs/BUSINESS_MODEL.md` gives 59 viable hubs (381 vehicles, 2,805 rides/day); 50 of the 51 hubs here are in that set (Jaccard 0.83), and the study was not re-run on it. Each hub is a region with a soft capacity (max(8, 1.5 x design fleet)) and the design fleet as initial inventory at 00:00 (every day starts from the design fleet; no multi-day carry-over).
- **Dockless drop-off simplification:** a ride from hub x ends at a destination cell in the 1.5-3 km catchment. Each destination cell is mapped to its **nearest selected hub**; the vehicle joins that hub's region inventory (it is parked in that service catchment and is collected or rides back). So the OD flows are hub-to-hub-region flows. Return trips (region j to hub x) have volume `outbound x ret_x` with `ret = board/alight` of the interchange (clipped 0.5-1.5, as in design B).
- **Hourly shape (ASSUMPTION):** the data profile h00..h23 is flat within each interchange's service window. We multiply it by an assumed commuter shape (outbound peaks 08:00, return peaks 17:30) so that the busiest hour carries 11.9% of daily rides (design B assumes a 12% peak share). `tidal=0` gives the flat profile (sensitivity below).
- **Stochastic demand:** Poisson trips per OD pair per 15-minute step; log-normal city-wide day factor (sigma 0.15) and per-hub factor (sigma 0.15), i.e. over-dispersed counts. The demand of a day is drawn from the seed alone, so all policies face identical demand (common random numbers; paired CIs).
- **Vehicles and batteries:** counts per battery level (4 levels, 30 km range); a trip needs a level >= 1 vehicle, otherwise it is lost; trips drain battery by trip km; level-0 vehicles are swapped at EGP 15 per swap (1 swap/hub/15 min). Trip lag 15 min.
- **Vans:** capacity 12, 20 km/h on Euclid x 1.32 distance, 5 min load/unload, 4 vans (240 van-min per hour), EGP 12/km, deadhead factor 1 (return leg, as in `07b`), fractional loads (multi-stop consolidation assumed), delivery lag from van time. Hourly decisions.
- **Costs:** lost trip = lost fare (about EGP 20, from `hub_zones.csv`) + EGP 5 goodwill; EGP 1 per vehicle-hour above capacity. `cost_egp` = van cost + swaps + overflow + lost fare + goodwill. `profit_egp` = revenue x 0.97 - van cost - swaps - overflow - goodwill.
- **CO2 (ASSUMPTIONS, APP_148-style accounting):** diesel van 0.25 kg/km (incl. deadhead); e-bike 0.012 kg/km (0.78 kg/kWh x 0.015 kWh/km); each served trip displaces 0.04 kg per passenger-km of microbus/taxi/walk mix (35% microbus, 15% taxi, 50% walk or other). Net CO2 = vans + e-bike - displaced; negative means saving.
- **Scenarios:** `base` (typical day with noise), `surge` (x1.8 departures at the 5 hubs with the largest simulated volume, hub indices 7, 2, 8, 0, 3 = Zenin, Bab Al Karim, Giza Bridge End - Cairo University, Cairo University Metro, Haram Talbeya, 13:00-16:00; not in the forecast), `outage` (the hub with the largest simulated trip volume, hub index 7 `Awwel Al Eshreen (Zenin)`; closed all day, its fleet moved to the nearest hub overnight, its demand lost for every policy, others see the open mask). RL is trained on base days only: surge and outage are distribution shifts.

## 3. Policies
All policies get the same information: current inventory (available, in transit), the hourly forecast of expected OD rates, last-hour demand and a running day correction `corr`.
| name | description | tuned parameters (training days only) |
|---|---|---|
| `none` | no relocation | - |
| `threshold` | need = a x expected departures (next La h) + b; surplus above need x (1+hi) + b; greedy nearest-first until van time is spent | a=0.8, La=1, b=0.5, hi=0 (156 configs) |
| `mincostflow` | project's surplus/deficit min-cost flow, rolling hourly; target = demand-proportional share of the fleet | La=2, min_res=2 (9 configs) |
| `or_mpc` | rolling-horizon time-expanded LP, H hours, forecast x corr, first hour executed (`OR_MODEL_REBALANCING.md`) | H=3, alpha=0, term=0.1 (30 configs) |
| `rl_hagas` | multi-agent PPO, imitation warm start + PPO fine-tuning (section 5) | - |
Tuning is a grid search on 16 training seeds of the base scenario (mean profit), done in two passes because the first optimum of `threshold` and `or_mpc` sat on the grid edge (`scripts/rebalance_tune.py`, `rebalance_tune_refine.py`, `outputs/rebalance_tuned.json`). Evaluation seeds (1000-1029), validation seeds (500-511) and training seeds are disjoint. The threshold grid spans 35k-40.9k EGP profit on training days, the OR grid 40.8k-41.7k, so tuning matters most for the threshold rule.

## 4. Results (30 held-out days per scenario; mean [95% bootstrap CI over days]; SIMULATED demand)

**base**

| policy | service rate % | lost trips/day | van km/day | cost EGP/day | net CO2 kg/day | profit EGP/day |
|---|---|---|---|---|---|---|
| none | 84.1 [83.2, 85.0] | 364.3 [329.8, 398.8] | 0 [0, 0] | 11420 [10445, 12406] | -122.3 [-127.7, -116.9] | 32401 [31024, 33770] |
| threshold | 95.4 [95.1, 95.8] | 104.6 [93.1, 117.0] | 97 [81, 114] | 6043 [5448, 6665] | -114.9 [-117.9, -111.4] | 37623 [35952, 39227] |
| mincostflow | 97.9 [97.6, 98.2] | 48.9 [40.0, 57.9] | 224 [218, 231] | 5790 [5373, 6210] | -86.7 [-92.0, -81.2] | 37843 [36052, 39615] |
| or_mpc | 96.7 [96.4, 96.9] | 76.2 [67.9, 85.2] | 113 [104, 122] | 5321 [4868, 5786] | -112.6 [-117.5, -107.8] | 38328 [36566, 40065] |
| rl_hagas | 95.8 [95.4, 96.1] | 98.2 [85.6, 111.1] | 94 [88, 99] | 5650 [5136, 6157] | -116.2 [-121.7, -110.8] | 38012 [36292, 39716] |

**surge**

| policy | service rate % | lost trips/day | van km/day | cost EGP/day | net CO2 kg/day | profit EGP/day |
|---|---|---|---|---|---|---|
| none | 83.5 [82.6, 84.3] | 382.6 [351.2, 415.6] | 0 [0, 0] | 11893 [10981, 12813] | -123.2 [-128.7, -117.5] | 32584 [31123, 33990] |
| threshold | 95.3 [94.8, 95.6] | 110.1 [98.6, 122.6] | 96 [82, 111] | 6150 [5607, 6740] | -116.8 [-120.3, -113.0] | 38163 [36447, 39798] |
| mincostflow | 97.8 [97.5, 98.1] | 51.5 [43.1, 60.3] | 225 [219, 232] | 5921 [5525, 6323] | -88.2 [-93.5, -82.8] | 38358 [36593, 40107] |
| or_mpc | 96.5 [96.3, 96.8] | 80.3 [72.0, 89.7] | 118 [109, 127] | 5569 [5123, 6027] | -113.1 [-118.0, -108.2] | 38727 [36979, 40436] |
| rl_hagas | 95.6 [95.2, 96.0] | 103.6 [90.9, 116.6] | 95 [90, 101] | 5830 [5325, 6320] | -117.4 [-122.7, -112.0] | 38480 [36762, 40144] |

**outage**

| policy | service rate % | lost trips/day | van km/day | cost EGP/day | net CO2 kg/day | profit EGP/day |
|---|---|---|---|---|---|---|
| none | 76.8 [75.9, 77.6] | 529.4 [490.3, 567.5] | 0 [0, 0] | 15973 [14875, 17056] | -111.9 [-117.0, -106.8] | 27979 [26716, 29240] |
| threshold | 89.9 [89.4, 90.3] | 229.5 [215.4, 244.4] | 94 [80, 109] | 9331 [8771, 9887] | -107.9 [-111.5, -104.1] | 34442 [32730, 36144] |
| mincostflow | 93.0 [92.6, 93.4] | 158.4 [145.1, 171.9] | 227 [220, 234] | 8477 [7946, 9002] | -79.1 [-84.3, -73.9] | 35254 [33514, 36943] |
| or_mpc | 91.8 [91.4, 92.2] | 186.1 [173.9, 198.6] | 114 [104, 124] | 8089 [7556, 8621] | -105.6 [-110.1, -101.1] | 35658 [33939, 37361] |
| rl_hagas | 90.1 [89.5, 90.6] | 226.4 [207.7, 245.0] | 100 [94, 105] | 9157 [8520, 9782] | -106.5 [-111.6, -101.3] | 34614 [32960, 36257] |

Paired differences, cost EGP/day (first minus second, 95% bootstrap CI; negative = first cheaper)

| scenario | RL - OR | RL - MCF | RL - threshold | OR - MCF | OR - threshold | OR - none |
|---|---|---|---|---|---|---|
| base | 329 [164, 504] | -140 [-335, 49] | -392 [-603, -195] | -468 [-607, -320] | -721 [-936, -525] | -6098 [-6724, -5512] |
| surge | 261 [100, 432] | -91 [-270, 90] | -320 [-565, -92] | -352 [-499, -197] | -581 [-807, -370] | -6324 [-6877, -5798] |
| outage | 1068 [855, 1283] | 680 [423, 974] | -174 [-421, 84] | -388 [-553, -217] | -1242 [-1433, -1064] | -7884 [-8532, -7225] |

Paired differences, lost trips/day

| scenario | RL - OR | RL - MCF | RL - threshold |
|---|---|---|---|
| base | 22 [16, 28] | 49 [42, 56] | -6 [-12, -1] |
| surge | 23 [16, 31] | 52 [46, 58] | -6 [-14, 0] |
| outage | 40 [32, 49] | 68 [58, 79] | -3 [-12, 5] |

Figures (all captioned as simulated): `rl_rebalance/figs/fig1_kpis.png` (all KPIs, three scenarios), `fig2_paired_cost.png` (paired cost differences), `fig3_training.png` (RL training), `fig4_ablation.png`, `fig5_day_timeline.png` (representative day), `fig6_map_flows.png` (map of lost trips and van flows).

**Reading the table.**
- Any rebalancing policy removes most of the loss that no-rebalancing shows (84% service, about 364 lost trips/day, cost EGP 11.4k). In this simulation the loss without rebalancing is **structural**, not caused by the assumed peaks: with the flat profile (`tidal0`) `none` still serves only 84.7% (sensitivity below), because flows between hub regions are asymmetric (return ratio 0.5-1.5) and hub fleets are small (4-17 vehicles).
- **OR-MPC has the lowest cost in all three scenarios**; its paired advantage over min-cost flow is 468 EGP/day [320, 607] (base) and over the threshold rule 721 EGP/day [525, 936].
- **Min-cost flow has the highest service rate and fewest lost trips**, but it moves 713 vehicles/day (OR: 450, RL: 405) and drives about 2x the van km. It buys 27 fewer lost trips than OR for about 110 more van km; because the van cost per km is low in the model, it is only 470 EGP/day more expensive, and its net CO2 saving is smaller.
- **RL (imitation + PPO) did not beat OR.** Paired cost RL - OR: +329 EGP/day [164, 504] (base), +261 [100, 432] (surge), +1,068 [855, 1,283] (outage). RL is statistically indistinguishable from min-cost flow in base and surge (CIs include 0), cheaper than the tuned threshold rule in base and surge (CI excludes 0), and worse than both OR and min-cost flow under the outage it never saw. Under distribution shift the RL policy degrades more than OR (cost gap to OR grows from 329 to 1,068 EGP/day).
- **Surge** moves little here (+1.7% trips/day, because the five hubs are small in absolute numbers); we do not claim robustness to larger events.
- **Van count is not binding:** results with 1, 2, 4 or 8 vans are nearly identical (sensitivity), the policies use 7-16 van-hours/day. A real pilot needs 1-2 vans for this scale.
- **CO2:** under the stated assumptions every policy has a net saving (negative), but rebalancing reduces the net saving (OR -112.6 vs none -122.3 kg/day): a diesel-van km (0.25 kg) costs more than the extra trips it enables displace (about 0.064 kg per trip). Electric vans would flip that; the CO2 factors are assumptions, not measurements.

## 5. The RL model (HAGAS-style) and how honest the comparison is
**Source and differences from the paper.** The HAGAS paper (Nooshi and He, SIGSPATIAL 2026, RES_096) was read in full. Its repository (github.com/FarshidNooshi/HAGAS-SIGSPATIAL2026) contains only a README ("code ... being prepared"), so nothing was copied; this is an independent re-implementation of the described ideas:
- one agent per region, local observation vector + neighbour features + time features + global context (the paper uses 18 features, we use 47 including 6 nearest neighbours and forecast departures/arrivals);
- action = per-neighbour signed relocation quantities over the 6 nearest hubs (positive outflow, negative pull), combined into edge flows `F_km = (a_km - a_mk)/2`, vehicles = floor(8 x max(F - 0.1, 0)/0.9);
- reward as in the paper in spirit (served revenue minus relocation, lost-trip goodwill, swap and overflow costs, per region and hour), mixed 50/50 with the city mean for cooperation (paper: service-ratio terms and a relocation penalty);
- **global-local hierarchy:** one shared trunk (hidden 96) for all agents, a learnable 16-d ID embedding per hub concatenated to the trunk output, policy heads with parameters shared inside a group (Gaussian PPO actor), value head on a detached trunk output;
- **adaptive grouping (simplified):** start from k-means (6 groups) of static hub features; every 12 PPO updates re-cluster hubs by a behaviour embedding (mean action vector, mean/std reward, utilisation), warm-started from the old centroids, split high-variance groups with bisecting 2-means, merge close groups, clone the old head of the majority of members into new groups. **No VLSTM trajectory encoder and no KL drift measure** (the paper's). In this run the number of groups stayed at 6 (only memberships moved slightly), so the adaptive mechanism is effectively a slowly changing static grouping and was not shown to matter.
- PPO: clip 0.2, GAE 0.95, gamma 0.99 per hour, 16 environments per iteration (51 agents x 24 decisions each), 4 epochs, lr 1e-4 (3e-4 for the from-scratch run).

**Pure PPO did not work in the time budget.** Pure PPO from scratch (same architecture, 12 minutes, 380 iterations, no demonstrations): service 88.7% [88.2, 89.3], cost EGP 10,089/day [9,400, 10,763] vs 11,420 for no rebalancing and 5,321 for OR (`outputs/rebalance_rl_refs.json`; 30 held-out days). An earlier 5-minute probe was similar. Credit assignment is hard: a relocation pays off one to a few hours later at another hub.
**What is reported as `rl_hagas`** is therefore a pipeline with a *teacher*: (1) DAgger-style imitation of the tuned `or_mpc` on 4 rounds x 40 training days (teacher labels on states visited by teacher and, from round 2, by the student; 4.0 min); (2) 12 minutes (531 iterations) of PPO fine-tuning with the simulator reward, with the checkpoint of best validation profit kept (validation days 500-511). The imitation start alone (re-fitted, `bc_only` in `rebalance_rl_refs.json`) gives 94.5% service and cost EGP 6,103/day; PPO fine-tuning brought it to 95.8% and EGP 5,650/day, still behind the teacher it imitated (5,321). Because the policy starts from OR actions, it cannot be called an independent RL result; it shows that a learned policy can reach the neighbourhood of the OR solution, at about 3 ms per simulated hour (including the simulator) instead of about 38 ms, not that RL finds better relocations. It has the typical failure of imitation policies under shift (outage).

**Ablation (grouping variants).** Same warm-start data, 60 PPO iterations, 20 held-out base days (`outputs/rebalance_ablation.json`, `fig4_ablation.png`):
| variant | service % | cost EGP/day | profit EGP/day | train s |
|---|---|---|---|---|
| hagas | 94.6 [94.1, 95.1] | 6154 [5579, 6802] | 38103 | 95 |
| static | 94.4 [93.9, 94.9] | 6148 [5656, 6685] | 38111 | 101 |
| share_all | 94.1 [93.6, 94.6] | 6372 [5865, 6911] | 37893 | 127 |
| independent | 94.8 [94.3, 95.2] | 6078 [5587, 6603] | 38177 | 103 |

Paired profit difference vs `hagas` (EGP/day, [95% CI]): static 8 [-198, 217], independent 74 [-182, 355], share_all -211 [-403, -5]. Only the single shared policy (`share_all`, no ID embedding, one head) is slightly worse (the CI barely excludes 0); adaptive groups, static groups and fully independent agents are indistinguishable. We therefore cannot confirm the paper's claim that adaptive grouping helps; at 51 agents, with imitation initialisation and 60 PPO iterations, the test has little power. Variants were trained once (one seed each).

## 6. Sensitivity of the ranking (20 days, base; policies not re-tuned; `outputs/rebalance_sensitivity.json`)
| case | none | threshold | mincostflow | or_mpc | rl_hagas |
|---|---|---|---|---|---|
| tidal0 | 84.7% / 10979 | 95.8% / 5556 | 99.0% / 5062 | 97.0% / 4823 | 97.3% / 4703 |
| tidal1.5 | 84.3% / 11295 | 95.7% / 5500 | 98.6% / 5408 | 97.0% / 4938 | 96.6% / 5165 |
| tidal3.5 | 83.5% / 11808 | 95.6% / 6020 | 98.0% / 5937 | 96.8% / 5348 | 95.8% / 5723 |
| vans1 | 83.5% / 11808 | 95.1% / 6061 | 96.9% / 5994 | 96.4% / 5395 | 95.4% / 5883 |
| vans2 | 83.5% / 11808 | 95.5% / 6006 | 98.0% / 5947 | 96.7% / 5402 | 95.8% / 5723 |
| vans8 | 83.5% / 11808 | 95.6% / 6020 | 98.0% / 5937 | 96.8% / 5348 | 95.8% / 5723 |
(service rate / cost EGP per day.) The ranking none << threshold < RL ~ OR ~ min-cost flow is stable. With the flat profile (`tidal0`) and the milder `tidal1.5` the RL mean cost is within the OR confidence band (tidal0: RL 4,703 [4,276, 5,142] vs OR 4,823 [4,413, 5,251]); we did not run a paired test there and do not claim RL is better. Vans 1/2/8 barely change anything, i.e. the van fleet is oversized.

## 7. Discussion and recommendation
- **Rebalancing matters in this model** (service 84% to 95-98%, cost halved), and the OR formulation with a demand forecast is both the best on cost in every scenario and the cheapest to understand and audit (an LP with a stated objective, about 40 ms per hourly decision on a laptop, including the simulator step).
- **RL did not beat OR.** At the same information, with demonstrations from OR, RL gets within about 330 EGP/day (6%) of it on typical days and 1,070 EGP/day (13%) under an unseen outage. Training from scratch under a 12-minute CPU budget fails to find a useful policy at all.
- **Recommended for a real pilot:** the OR rolling-horizon policy with a forecast (start with the threshold rule on day 1 while forecast data accumulate: it recovers about 88% of the OR gain here), 1-2 vans, hourly re-planning, and the min-cost-flow variant as a service-first alternative if lost trips are weighted more than van km. **RL only after real trip data exist:** it needs many days of real episodes, its performance under distribution shift (outages, events, weather) was worse than the OR model, and the gain over OR here is zero or negative. If RL is revisited, the realistic role is a fast approximation of the OR policy or a learned correction of the forecast, retrained on real data and always compared with the OR baseline on the same days.
- **Robustness:** the OR model is robust by construction to a changed hub set (the open mask enters the LP) and re-plans from the observed state each hour; the RL policy needs retraining or at least scenario augmentation to handle outages.

## 8. Limits
- Demand is simulated (calibrated gravity model, assumed commuter shape, assumed return ratios); nothing here is validated on Cairo micromobility data. The size of the gain (about 12 percentage points of service rate) depends on the simulated flow asymmetry and small hub fleets.
- Aggregation of dockless drop-offs to the nearest hub region; trip lag 15 min; no street-level availability or walking to a vehicle; no multi-day dynamics (each day restarts at the design fleet).
- Vans: fractional loads (multi-stop assumed), no routing/VRP, no driver shifts, oversized fleet; relocation arrives after a lag but travel time is deterministic.
- Battery: 4-level fluid model, swaps at hubs only; swap cost and capacity are inputs.
- CO2 and goodwill factors are assumptions.
- The forecast is the model's own expectation, i.e. unbiased apart from the day factor `corr`; real forecasts will be worse, which hurts OR more than min-cost flow.
- RL: one seed per variant, a teacher-initialised pipeline, simplified adaptive grouping, small compute budget (about 40 laptop minutes in total: 5 min exploratory probe, 4 min DAgger + 12 min PPO for the main model, 7 min ablation, 12 min pure PPO reference); results could change with more tuning and compute.
- Tuning used base-scenario training days only; surge and outage are out-of-sample for every policy.

## 9. Reproduce
```
.venv/bin/python rl_rebalance/cairo_instance.py          # builds rl_rebalance/data/cairo_instance.npz (tidal 3.5)
python3 scripts/rebalance_tune.py; python3 scripts/rebalance_tune_refine.py
python3 scripts/rebalance_train.py 12                    # DAgger + PPO, writes rl_rebalance/models/rl_hagas.pt
python3 scripts/rebalance_eval.py                        # outputs/rebalance_results.json, web/data/rebalance.json
python3 scripts/rebalance_ablation.py 60; python3 scripts/rebalance_pure_ppo.py; python3 scripts/rebalance_sensitivity.py
python3 scripts/rebalance_figs.py
```
Runtimes (laptop CPU, M-series): simulator about 1 s for 24 no-policy days; evaluation of 5 policies x 3 scenarios x 30 days 92 s; tuning about 9 + 8 min; training 16 min wall (4 DAgger + 12 PPO).


## Web replay panel and shared-layer hooks
`web/js/rebalance.js` (Rebalance mode) animates one representative simulated day from `web/data/rebalance.json` (hub fill colour, van arcs, lost-trip pulses, hourly lost-trip timeline, policy selector, KPIs with CIs). The panel states that demand is simulated.
Shared layers (`web/js/modes.js`): **Population units** toggle is live (7,276 functional units from `/Users/khalid/projects/_shared_data/population`, exported by `scripts/export_population_layer.py` to `web/data/population_units.geojson`, coloured by people per km2; unit totals are modelled, see that product's README caveats). **Surface heat** toggle is live: `analysis_v2/10_heat_egress.py` exports the shared Landsat land-surface-temperature raster (`web/data/heat_lst.png`, about 120 m, 160 kB) and per-hub walk exposure (`web/data/heat.json`); the legend states that this is surface temperature at about 10:30, not air or felt temperature. A **3D view** (buildings, hub columns whose height is the vehicles at the hub, van arcs, orbit) is available in every mode; see the README for the building-tile symlink.
