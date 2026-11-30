# Rebalancing study: OR vs multi-agent RL for the hub system

> **Read this first: there are no Cairo trip records.** Every demand number in this study is **SIMULATED**. Per-hub daily rides come from the revealed-behaviour demand model (`analysis_v2/out/hub_zones_v2_revealed.csv`: the paid last-leg share observed in the TfC survey times an **assumed** 8% share won by the feeder), destination flows from the gravity model calibrated to real TfC survey trips (`pairs_beta_grid.parquet`), the service window from `clusters.parquet`, and the hourly pattern from an **assumed** commuter-peak shape. The survey cannot supply the hourly shape: its time field is the interview time and follows interviewer shifts. The results compare policies *inside this model*. They are not forecasts of real Cairo service levels, and no policy was validated on real micromobility data. (The public bike-share benchmark with the same code is a separate step.) The study was first run on the 51 hubs of the first demand model and re-run on 2026-11-30 on the 59 hubs below; section 10 lists what changed.

Code: `rl_rebalance/` (`sim.py`, `baselines.py`, `rl.py`, `cairo_instance.py`, `README_API.txt`), `scripts/rebalance_*.py`. Math of the OR model: `docs/OR_MODEL_REBALANCING.md`. Results: `outputs/rebalance_results.json`, replay data `web/data/rebalance.json`, figures `rl_rebalance/figs/`.

## 1. What was built
1. **Simulator** (`sim.py`, numpy, vectorised over a batch of seeds, gym-like `reset/step`). It is generic: it takes station coordinates, capacities, initial inventory and an hourly OD rate tensor `[day][hour][origin][dest]` (or realised counts), and knows nothing about Cairo. Cairo loading is in `cairo_instance.py`.
2. **Baselines** (`baselines.py`): no rebalancing, tuned threshold/greedy, rolling hourly min-cost flow (the project's earlier logic), and a rolling-horizon time-expanded LP (OR-MPC) using the forecast.
3. **HAGAS-style multi-agent PPO** (`rl.py`, PyTorch CPU): one agent per hub, shared trunk, learnable ID embeddings, policy heads shared inside agent groups, adaptive re-grouping.
4. **Evaluation** on held-out days, a demand surge and a hub outage, 30 seeds each, bootstrap 95% CIs and paired comparisons.

## 2. Simulator (what is modelled)
- **System:** the 59 hubs that are profitable at base in the revealed-behaviour demand model (`hub_zones_v2_revealed.csv`, `profit_month > 0`; 381 vehicles, 2,805 rides/day), the same model and hub set as the web app's Explore and Plan tabs. Each hub is a region with a soft capacity (max(8, 1.5 x design fleet)) and the design fleet as initial inventory at 00:00 (every day starts from the design fleet; no multi-day carry-over).
- **Dockless drop-off simplification:** a ride from hub x ends at a destination cell in the 1.5-3 km catchment. Each destination cell is mapped to its **nearest selected hub**; the vehicle joins that hub's region inventory (it is parked in that service catchment and is collected or rides back). So the OD flows are hub-to-hub-region flows. Return trips (region j to hub x) have volume `outbound x ret_x` with `ret = board/alight` of the interchange (clipped 0.5-1.5, as in design B).
- **Hourly shape (ASSUMPTION):** the data profile h00..h23 is flat within each interchange's service window. We multiply it by an assumed commuter shape (outbound peaks 08:00, return peaks 17:30) so that the busiest hour carries 12.0% of daily rides (design B assumes a 12% peak share). `tidal=0` gives the flat profile (sensitivity below).
- **Stochastic demand:** Poisson trips per OD pair per 15-minute step; log-normal city-wide day factor (sigma 0.15) and per-hub factor (sigma 0.15), i.e. over-dispersed counts. The demand of a day is drawn from the seed alone, so all policies face identical demand (common random numbers; paired CIs).
- **Vehicles and batteries:** counts per battery level (4 levels, 30 km range); a trip needs a level >= 1 vehicle, otherwise it is lost; trips drain battery by trip km; level-0 vehicles are swapped at EGP 15 per swap (1 swap/hub/15 min). Trip lag 15 min.
- **Vans:** capacity 12, 20 km/h on Euclid x 1.32 distance, 5 min load/unload, 4 vans (240 van-min per hour), EGP 12/km, deadhead factor 1 (return leg, as in `07b`), fractional loads (multi-stop consolidation assumed), delivery lag from van time. Hourly decisions.
- **Costs:** lost trip = lost fare (about EGP 20, from `hub_zones.csv`) + EGP 5 goodwill; EGP 1 per vehicle-hour above capacity. `cost_egp` = van cost + swaps + overflow + lost fare + goodwill. `profit_egp` = revenue x 0.97 - van cost - swaps - overflow - goodwill.
- **CO2 (ASSUMPTIONS, APP_148-style accounting):** diesel van 0.25 kg/km (incl. deadhead); e-bike 0.012 kg/km (0.78 kg/kWh x 0.015 kWh/km); each served trip displaces 0.04 kg per passenger-km of microbus/taxi/walk mix (35% microbus, 15% taxi, 50% walk or other). Net CO2 = vans + e-bike - displaced; negative means saving.
- **Scenarios:** `base` (typical day with noise), `surge` (x1.8 departures at the 5 hubs with the largest simulated volume, hub indices 7, 2, 8, 0, 10 = Zenin, Bab Al Karim, Giza Bridge End - Cairo University, Cairo University Metro, Masaken Ain Shams, 13:00-16:00; not in the forecast), `outage` (the hub with the largest simulated trip volume, hub index 7 `Awwel Al Eshreen (Zenin)`; closed all day, its fleet moved to the nearest hub overnight, its demand lost for every policy, others see the open mask). RL is trained on base days only: surge and outage are distribution shifts.

## 3. Policies
All policies get the same information: current inventory (available, in transit), the hourly forecast of expected OD rates, last-hour demand and a running day correction `corr`.
| name | description | tuned parameters (training days only) |
|---|---|---|
| `none` | no relocation | - |
| `threshold` | need = a x expected departures (next La h) + b; surplus above need x (1+hi) + b; greedy nearest-first until van time is spent | a=0.8, La=1, b=0.5, hi=0 (156 configs) |
| `mincostflow` | project's surplus/deficit min-cost flow, rolling hourly; target = demand-proportional share of the fleet | La=2, min_res=2 (9 configs) |
| `or_mpc` | rolling-horizon time-expanded LP, H hours, forecast x corr, first hour executed (`OR_MODEL_REBALANCING.md`) | H=5, alpha=0, term=0.75 (30 configs; the refinement pass did not improve on it) |
| `rl_hagas` | multi-agent PPO, imitation warm start + PPO fine-tuning (section 5) | - |
Tuning is a grid search on 16 training seeds of the base scenario (mean profit), done in two passes because the first optimum of `threshold` and `or_mpc` sat on the grid edge (`scripts/rebalance_tune.py`, `rebalance_tune_refine.py`, `outputs/rebalance_tuned.json`). Evaluation seeds (1000-1029), validation seeds (500-511) and training seeds are disjoint. The threshold grid spans 42.6k-49.8k EGP profit on training days, the OR grid 49.7k-51.2k, so tuning matters most for the threshold rule.

## 4. Results (30 held-out days per scenario; mean [95% bootstrap CI over days]; SIMULATED demand)

**base**

| policy | service rate % | lost trips/day | van km/day | cost EGP/day | net CO2 kg/day | profit EGP/day |
|---|---|---|---|---|---|---|
| none | 83.5 [82.6, 84.5] | 460.5 [416.3, 503.7] | 0 [0, 0] | 14367 [13071, 15622] | -148.6 [-154.8, -142.3] | 39077 [37534, 40617] |
| threshold | 95.3 [95.0, 95.6] | 132.2 [118.9, 146.0] | 115 [98, 133] | 7460 [6766, 8148] | -141.0 [-144.8, -136.9] | 45789 [43827, 47731] |
| mincostflow | 97.7 [97.4, 98.0] | 66.4 [55.9, 76.7] | 297 [289, 305] | 7577 [7031, 8107] | -99.8 [-106.2, -93.4] | 45632 [43502, 47698] |
| or_mpc | 96.8 [96.6, 97.0] | 89.5 [79.6, 100.0] | 159 [146, 170] | 6596 [6071, 7111] | -132.8 [-138.3, -127.3] | 46627 [44514, 48724] |
| rl_hagas | 96.0 [95.7, 96.4] | 113.2 [98.6, 127.7] | 130 [122, 138] | 6937 [6323, 7532] | -138.4 [-144.7, -132.2] | 46301 [44271, 48311] |

**surge**

| policy | service rate % | lost trips/day | van km/day | cost EGP/day | net CO2 kg/day | profit EGP/day |
|---|---|---|---|---|---|---|
| none | 83.0 [82.0, 84.1] | 481.0 [433.2, 527.4] | 0 [0, 0] | 14960 [13620, 16244] | -149.6 [-155.9, -143.3] | 39175 [37626, 40747] |
| threshold | 95.0 [94.7, 95.4] | 141.0 [125.0, 157.7] | 121 [102, 140] | 7757 [7001, 8524] | -141.2 [-144.8, -137.3] | 46175 [44234, 48096] |
| mincostflow | 97.7 [97.4, 98.0] | 67.8 [56.1, 79.6] | 300 [291, 309] | 7661 [7092, 8221] | -101.1 [-107.5, -94.8] | 46227 [44120, 48328] |
| or_mpc | 96.9 [96.6, 97.1] | 89.2 [78.5, 100.4] | 164 [151, 175] | 6673 [6085, 7249] | -133.8 [-139.3, -128.4] | 47228 [45148, 49295] |
| rl_hagas | 96.0 [95.6, 96.3] | 115.7 [100.9, 131.0] | 134 [126, 142] | 7077 [6469, 7695] | -139.6 [-145.8, -133.4] | 46840 [44790, 48899] |

**outage**

| policy | service rate % | lost trips/day | van km/day | cost EGP/day | net CO2 kg/day | profit EGP/day |
|---|---|---|---|---|---|---|
| none | 76.7 [75.7, 77.7] | 649.2 [593.8, 703.9] | 0 [0, 0] | 19644 [18113, 21150] | -136.7 [-142.3, -131.0] | 33952 [32666, 35233] |
| threshold | 90.1 [89.6, 90.4] | 275.4 [255.5, 295.9] | 116 [100, 132] | 11452 [10679, 12213] | -131.9 [-135.9, -127.7] | 41920 [39974, 43817] |
| mincostflow | 93.2 [92.8, 93.6] | 188.8 [171.2, 206.9] | 302 [294, 311] | 10552 [9873, 11206] | -91.0 [-96.9, -84.9] | 42768 [40751, 44757] |
| or_mpc | 92.3 [91.8, 92.7] | 213.4 [196.0, 231.3] | 157 [144, 169] | 9525 [8799, 10249] | -125.6 [-130.4, -120.6] | 43811 [41829, 45733] |
| rl_hagas | 90.5 [90.0, 91.0] | 264.9 [239.0, 291.1] | 131 [124, 138] | 10937 [10030, 11847] | -128.8 [-134.4, -123.0] | 42429 [40603, 44219] |

Paired differences, cost EGP/day (first minus second, 95% bootstrap CI; negative = first cheaper)

| scenario | RL - OR | RL - MCF | RL - threshold | OR - MCF | OR - threshold | OR - none |
|---|---|---|---|---|---|---|
| base | 341 [146, 544] | -641 [-799, -474] | -523 [-698, -356] | -981 [-1123, -834] | -864 [-1110, -616] | -7771 [-8616, -6927] |
| surge | 403 [252, 558] | -585 [-733, -429] | -681 [-928, -452] | -988 [-1135, -838] | -1084 [-1370, -813] | -8286 [-9130, -7453] |
| outage | 1412 [1110, 1714] | 384 [64, 714] | -515 [-775, -255] | -1028 [-1154, -894] | -1927 [-2072, -1794] | -10119 [-11037, -9208] |

Paired differences, lost trips/day

| scenario | RL - OR | RL - MCF | RL - threshold |
|---|---|---|---|
| base | 24 [17, 31] | 47 [41, 53] | -19 [-24, -13] |
| surge | 26 [20, 33] | 48 [41, 55] | -25 [-31, -20] |
| outage | 51 [38, 65] | 76 [64, 89] | -11 [-22, 1] |

Figures (all captioned as simulated): `rl_rebalance/figs/fig1_kpis.png` (all KPIs, three scenarios), `fig2_paired_cost.png` (paired cost differences), `fig3_training.png` (RL training), `fig4_ablation.png`, `fig5_day_timeline.png` (representative day), `fig6_map_flows.png` (map of lost trips and van flows).

**Reading the table.**
- Any rebalancing policy removes most of the loss that no-rebalancing shows (83.5% service, about 460 lost trips/day, cost EGP 14.4k). In this simulation the loss without rebalancing is **structural**, not caused by the assumed peaks: with the flat profile (`tidal0`) `none` still serves only 84.5% (sensitivity below), because flows between hub regions are asymmetric (return ratio 0.5-1.5) and hub fleets are small (4-17 vehicles).
- **OR-MPC has the lowest cost in all three scenarios**; its paired advantage over min-cost flow is 981 EGP/day [834, 1,123] (base) and over the threshold rule 864 EGP/day [616, 1,110].
- **Min-cost flow has the highest service rate and fewest lost trips**, but it moves 920 vehicles/day (OR: 607, RL: 490) and drives about 1.9x the van km. It buys 23 fewer lost trips than OR for about 140 more van km; it is about 980 EGP/day more expensive, and its net CO2 saving is smaller. On this hub set it is no longer cheaper than the tuned threshold rule (7,577 vs 7,460 EGP/day).
- **RL (imitation + PPO) did not beat OR.** Paired cost RL - OR: +341 EGP/day [146, 544] (base), +403 [252, 558] (surge), +1,412 [1,110, 1,714] (outage). RL is cheaper than min-cost flow and the tuned threshold rule in base and surge (CIs exclude 0), and worse than both OR and min-cost flow under the outage it never saw. Under distribution shift the RL policy degrades more than OR (cost gap to OR grows from 341 to 1,412 EGP/day).
- **Surge** moves little here (+1.4% trips/day, because the five hubs are small in absolute numbers); we do not claim robustness to larger events.
- **Van count is not binding:** results with 2, 4 or 8 vans are nearly identical and one van costs OR about 4% more (sensitivity); the policies use 8-21 van-hours/day. A real pilot needs 1-2 vans for this scale.
- **CO2:** under the stated assumptions every policy has a net saving (negative), but rebalancing reduces the net saving (OR -132.8 vs none -148.6 kg/day): a diesel-van km (0.25 kg) costs more than the extra trips it enables displace (about 0.064 kg per trip). Electric vans would flip that; the CO2 factors are assumptions, not measurements.

## 5. The RL model (HAGAS-style) and how honest the comparison is
**Source and differences from the paper.** The HAGAS paper (Nooshi and He, SIGSPATIAL 2026, RES_096) was read in full. Its repository (github.com/FarshidNooshi/HAGAS-SIGSPATIAL2026) contains only a README ("code ... being prepared"), so nothing was copied; this is an independent re-implementation of the described ideas:
- one agent per region, local observation vector + neighbour features + time features + global context (the paper uses 18 features, we use 47 including 6 nearest neighbours and forecast departures/arrivals);
- action = per-neighbour signed relocation quantities over the 6 nearest hubs (positive outflow, negative pull), combined into edge flows `F_km = (a_km - a_mk)/2`, vehicles = floor(8 x max(F - 0.1, 0)/0.9);
- reward as in the paper in spirit (served revenue minus relocation, lost-trip goodwill, swap and overflow costs, per region and hour), mixed 50/50 with the city mean for cooperation (paper: service-ratio terms and a relocation penalty);
- **global-local hierarchy:** one shared trunk (hidden 96) for all agents, a learnable 16-d ID embedding per hub concatenated to the trunk output, policy heads with parameters shared inside a group (Gaussian PPO actor), value head on a detached trunk output;
- **adaptive grouping (simplified):** start from k-means (6 groups) of static hub features; every 12 PPO updates re-cluster hubs by a behaviour embedding (mean action vector, mean/std reward, utilisation), warm-started from the old centroids, split high-variance groups with bisecting 2-means, merge close groups, clone the old head of the majority of members into new groups. **No VLSTM trajectory encoder and no KL drift measure** (the paper's). In this run the number of groups stayed at 6 (only memberships moved slightly), so the adaptive mechanism is effectively a slowly changing static grouping and was not shown to matter.
- PPO: clip 0.2, GAE 0.95, gamma 0.99 per hour, 16 environments per iteration (59 agents x 24 decisions each), 4 epochs, lr 1e-4 (3e-4 for the from-scratch run).

**Pure PPO did not work in the time budget.** Pure PPO from scratch (same architecture, 12 minutes, 1,534 iterations, no demonstrations): service 91.8% [91.2, 92.3], cost EGP 11,250/day [10,424, 12,051] vs 14,367 for no rebalancing and 6,596 for OR (`outputs/rebalance_rl_refs.json`; 30 held-out days). Credit assignment is hard: a relocation pays off one to a few hours later at another hub.
**What is reported as `rl_hagas`** is therefore a pipeline with a *teacher*: (1) DAgger-style imitation of the tuned `or_mpc` on 4 rounds x 40 training days (teacher labels on states visited by teacher and, from round 2, by the student; 3.2 min); (2) 12 minutes (427 iterations) of PPO fine-tuning with the simulator reward, with the checkpoint of best validation profit kept (validation days 500-511). The imitation start alone (re-fitted, `bc_only` in `rebalance_rl_refs.json`) gives 94.3% service and cost EGP 7,522/day; PPO fine-tuning brought it to 96.0% and EGP 6,937/day, still behind the teacher it imitated (6,596). Because the policy starts from OR actions, it cannot be called an independent RL result; it shows that a learned policy can reach the neighbourhood of the OR solution, at about 2 ms per simulated hour (including the simulator) instead of about 50 ms, not that RL finds better relocations. It has the typical failure of imitation policies under shift (outage).

**Ablation (grouping variants).** Same warm-start data, 60 PPO iterations, 20 held-out base days (`outputs/rebalance_ablation.json`, `fig4_ablation.png`):
| variant | service % | cost EGP/day | profit EGP/day | train s |
|---|---|---|---|---|
| hagas | 94.6 [94.2, 95.0] | 7474 [6808, 8202] | 46485 | 63 |
| static | 94.6 [94.3, 95.0] | 7425 [6790, 8131] | 46535 | 50 |
| share_all | 93.7 [93.1, 94.2] | 8133 [7343, 9026] | 45844 | 45 |
| independent | 94.8 [94.4, 95.1] | 7442 [6811, 8120] | 46515 | 45 |

Paired profit difference vs `hagas` (EGP/day, [95% CI]): static 50 [-168, 260], independent 30 [-170, 229], share_all -642 [-869, -407]. Only the single shared policy (`share_all`, no ID embedding, one head) is worse; adaptive groups, static groups and fully independent agents are indistinguishable. We therefore cannot confirm the paper's claim that adaptive grouping helps; at 59 agents, with imitation initialisation and 60 PPO iterations, the test has little power. Variants were trained once (one seed each).

## 6. Sensitivity of the ranking (20 days, base; policies not re-tuned; `outputs/rebalance_sensitivity.json`)
| case | none | threshold | mincostflow | or_mpc | rl_hagas |
|---|---|---|---|---|---|
| tidal0 | 84.5% / 13773 | 95.6% / 7032 | 98.7% / 6558 | 97.3% / 5818 | 97.2% / 6041 |
| tidal1.5 | 84.2% / 14048 | 95.6% / 7017 | 98.2% / 7164 | 97.1% / 6166 | 96.5% / 6584 |
| tidal3.5 | 83.1% / 14866 | 95.2% / 7619 | 97.5% / 7720 | 96.9% / 6687 | 95.7% / 7219 |
| vans1 | 83.1% / 14866 | 94.5% / 7831 | 95.6% / 7980 | 96.0% / 6958 | 94.4% / 7843 |
| vans2 | 83.1% / 14866 | 95.1% / 7573 | 97.4% / 7744 | 96.7% / 6803 | 95.7% / 7219 |
| vans8 | 83.1% / 14866 | 95.2% / 7619 | 97.5% / 7720 | 96.9% / 6687 | 95.7% / 7219 |
(service rate / cost EGP per day.) OR is the cheapest policy in every case, and no rebalancing is far behind everything else; the order of threshold, min-cost flow and RL changes from case to case. With the flat profile (`tidal0`) the RL mean cost is within the OR confidence band (RL 6,041 [5,519, 6,592] vs OR 5,818 [5,373, 6,297]); we did not run a paired test there. Two to eight vans barely change anything, i.e. the van fleet is oversized; with one van min-cost flow and RL lose 1-2 points of service.

## 7. Discussion and recommendation
- **Rebalancing matters in this model** (service 84% to 95-98%, cost roughly halved), and the OR formulation with a demand forecast is both the best on cost in every scenario and the cheapest to understand and audit (an LP with a stated objective, about 50 ms per hourly decision on a laptop, including the simulator step).
- **RL did not beat OR.** At the same information, with demonstrations from OR, RL gets within about 340 EGP/day (5%) of it on typical days and 1,410 EGP/day (15%) under an unseen outage. Training from scratch under a 12-minute CPU budget fails to find a useful policy at all.
- **Recommended for a real pilot:** the OR rolling-horizon policy with a forecast (start with the threshold rule on day 1 while forecast data accumulate: it recovers about 89% of the OR gain here), 1-2 vans, hourly re-planning, and the min-cost-flow variant as a service-first alternative if lost trips are weighted more than van km. **RL only after real trip data exist:** it needs many days of real episodes, its performance under distribution shift (outages, events, weather) was worse than the OR model, and the gain over OR here is zero or negative. If RL is revisited, the realistic role is a fast approximation of the OR policy or a learned correction of the forecast, retrained on real data and always compared with the OR baseline on the same days.
- **Robustness:** the OR model is robust by construction to a changed hub set (the open mask enters the LP) and re-plans from the observed state each hour; the RL policy needs retraining or at least scenario augmentation to handle outages.

## 8. Limits
- Demand is simulated (revealed-behaviour demand model with an assumed 8% share won, calibrated gravity model for destinations, assumed commuter shape, assumed return ratios); nothing here is validated on Cairo micromobility data. The size of the gain (about 12 percentage points of service rate) depends on the simulated flow asymmetry and small hub fleets.
- Aggregation of dockless drop-offs to the nearest hub region; trip lag 15 min; no street-level availability or walking to a vehicle; no multi-day dynamics (each day restarts at the design fleet).
- Vans: fractional loads (multi-stop assumed), no routing/VRP, no driver shifts, oversized fleet; relocation arrives after a lag but travel time is deterministic.
- Battery: 4-level fluid model, swaps at hubs only; swap cost and capacity are inputs.
- CO2 and goodwill factors are assumptions.
- The forecast is the model's own expectation, i.e. unbiased apart from the day factor `corr`; real forecasts will be worse, which hurts OR more than min-cost flow.
- RL: one seed per variant, a teacher-initialised pipeline, simplified adaptive grouping, small compute budget (about 40 laptop minutes for the whole chain: tuning, 3 min DAgger + 12 min PPO for the main model, ablation, 12 min pure PPO reference); results could change with more tuning and compute.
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
Runtimes (laptop CPU, M-series, 2026-11-30 re-run): evaluation of 5 policies x 3 scenarios x 30 days 127 s; the whole chain above 39 min wall, of which training 15 min (3 DAgger + 12 PPO) and the pure-PPO reference 12 min.


## Web replay panel and shared-layer hooks
`web/js/rebalance.js` (Rebalance mode) animates one representative simulated day from `web/data/rebalance.json` (hub fill colour, van arcs, lost-trip pulses, hourly lost-trip timeline, policy selector, KPIs with CIs). The panel states that demand is simulated.
Shared layers (`web/js/modes.js`): **Population units** toggle is live (7,276 functional units from `/Users/khalid/projects/_shared_data/population`, exported by `scripts/export_population_layer.py` to `web/data/population_units.geojson`, coloured by people per km2; unit totals are modelled, see that product's README caveats). **Surface heat** toggle is live: `analysis_v2/10_heat_egress.py` exports the shared Landsat land-surface-temperature raster (`web/data/heat_lst.png`, about 120 m, 160 kB) and per-hub walk exposure (`web/data/heat.json`); the legend states that this is surface temperature at about 10:30, not air or felt temperature. A **3D view** (buildings, hub columns whose height is the vehicles at the hub, van arcs, orbit) is available in every mode; see the README for the building-tile symlink.

## 10. What changed in the 2026-11-30 re-run (51 first-model hubs to 59 revealed-behaviour hubs)
Same code, same assumptions about the hourly shape, vans, batteries and costs; only the hub set and the per-hub daily rides changed (313 to 381 vehicles, 2,294 to 2,805 simulated rides/day).

| | 51 hubs (first model) | 59 hubs (now) |
|---|---|---|
| Service with no rebalancing, base | 84.1% | 83.5% |
| Service with a policy, base | 95.4-97.9% | 95.3-97.7% |
| Cost, none / OR, EGP per day | 11,420 / 5,321 | 14,367 / 6,596 |
| Cheapest policy in all three scenarios | OR rolling-horizon LP | OR rolling-horizon LP |
| RL minus OR cost, base | +329 [164, 504] | +341 [146, 544] |
| RL minus OR cost, outage | +1,068 [855, 1,283] | +1,412 [1,110, 1,714] |
| RL vs min-cost flow, base | not separable (-140 [-335, 49]) | RL cheaper (-641 [-799, -474]) |
| Pure PPO from scratch, service | 88.7% | 91.8% (still far behind OR on cost) |

The conclusions did not change: rebalancing is needed in this model, the OR policy is cheapest, RL does not beat it and degrades more under an unseen outage.

