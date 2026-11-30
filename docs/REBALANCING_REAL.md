# Real-data sanity benchmark: rebalancing on Citi Bike NYC (Jan 2024)

Purpose: check how the generic simulator (`rl_rebalance/sim.py`), the tuned baselines (`baselines.py`) and the HAGAS-style multi-agent RL (`rl.py`) behave when the demand is **real observed trips** instead of the simulated Cairo demand. It says nothing directly about Cairo (see "What this does and does not say").

Reproduce: `python3 -I scripts/rebalance_real_prep.py <202401-citibike-tripdata.zip>` then `python3 scripts/rebalance_real_run.py all 18`. Code: `scripts/rebalance_real_*.py`, `rl_rebalance/realdata/real_instance.py`. Results: `outputs/rebalance_real_results.json`. Figures: `rl_rebalance/figs/real_*.png`.

## Data
- Source: Citi Bike system data, https://s3.amazonaws.com/tripdata/202401-citibike-tripdata.zip (369 MB zip, 1,888,085 trips, no login). Licence: published by Lyft/Citi Bike under the "Citi Bike Data Use Policy" (https://www.citibikenyc.com/data-sharing-policy), which permits non-exclusive use incl. research, with attribution and no personal-data re-identification. Check the current policy before redistributing. We redistribute only aggregated counts (`rl_rebalance/realdata/instance.npz`, 0.6 MB), not raw trips; the raw zip was streamed, processed and deleted.
- Preprocessing: keep trips with both start and end at docked stations inside lat 40.70-40.80, lon -74.02..-73.94 (lower/mid Manhattan); duration 0-180 min -> 1,212,710 trips (64%) over 662 stations. Stations are clustered by activity-weighted k-means (seed 0) into **50 regions** (HAGAS-style); hourly OD counts per day (31 days x 24 x 50 x 50). Trip lag = median observed duration of the region pair (min 1 step of 15 min).
- Split: **train = 1-24 Jan** (includes 3 weekends and New Year's Day), **held-out = 25-31 Jan** (Thu..Wed, includes Sat 27 and Sun 28; 18k-55k trips per day). Baselines are tuned and RL is trained on resampled training days only; the forecast every policy sees is the mean of the training days (no look-ahead into the test days). Mid-January also contained a cold snap, which is visible as unusually low demand on some days.

![map](../rl_rebalance/figs/real_map.png) ![hourly](../rl_rebalance/figs/real_hourly.png)

## Real vs assumed
| Real (from the data) | Assumed (not in the data) |
|---|---|
| trip start time, origin and destination station, station coordinates, trip duration | **capacity** = 30 docks x number of stations in region (no dock counts in trip files) |
| hence hourly OD demand, weekday/weekend pattern, spatial imbalance | **initial inventory** at 00:00 every day = 15% of capacity (2,980 bikes in total). Chosen to give a stressed system (no rebalancing: ~90% service); sensitivity at 10% and 30% below |
| | **redistribution mechanics**: 12 vans, 20 bikes each, 15 km/h, 6 min load/unload per load, hourly decisions, van distance = 1.3 x haversine between region centroids |
| | **costs (USD)**: fare 3.5, goodwill 2.0 per lost trip, van 4.0 per km (loaded + equal deadhead), overflow 0.2 per bike-hour above capacity |
| | Citi Bike's own overnight rebalancing is ignored (every day restarts from the same inventory); demand is not elastic to bike availability (a lost trip is just lost) |

Cost = relocation + overflow + lost fare + goodwill (USD per day). Lost trips: when a region has no bike at departure time.

## Methods (same API and policies as the Cairo study)
`none`, `threshold`, `mincostflow`, `or_mpc` (rolling-horizon LP) tuned by grid search on training seeds (best: threshold a=0.5, La=2, b=0, hi=0; mincostflow La=3, min_res=0; or_mpc H=3, alpha=0.3, term=0.25). `rl_hagas`: imitation (DAgger, 3 rounds x 24 seeds, teacher = tuned OR-MPC) then 18 min PPO on CPU (714 iterations, 19.5 min wall incl. imitation), best-validation checkpoint (validation = resampled training days).

Evaluation on the 7 held-out days: (a) **replay**: demand = the observed hourly OD trips of the day (spread uniformly within the hour), 3 seeds per day, 95% CI = bootstrap over the 7 days; (b) **resampled**: Poisson counts around the held-out days, 42 episodes, bootstrap over episodes. Per day figures are USD / trips per day.

## Results, replay of real held-out days (mean over 7 days, 95% CI)
| policy | service rate | lost trips/day | van km/day | cost USD/day |
|---|---|---|---|---|
| none | 0.902 [0.865, 0.941] | 4899 [2808, 6949] | 0 | 26954 [15450, 38240] |
| threshold | 0.988 [0.978, 0.997] | 640 [168, 1185] | 496 [312, 660] | 5671 [2313, 9348] |
| mincostflow | **0.998** [0.994, 1.000] | **134** [9, 298] | 2651 [2607, 2695] | 12670 [11140, 14400] |
| **or_mpc** | 0.997 [0.994, 0.999] | 169 [51, 314] | 499 [365, 631] | **3223** [1860, 4810] |
| rl_hagas | 0.955 [0.933, 0.977] | 2281 [1106, 3455] | 178 [134, 211] | 13351 [6676, 20030] |

## Results, resampled held-out demand (42 episodes)
| policy | service rate | lost trips/day | van km/day | cost USD/day |
|---|---|---|---|---|
| none | 0.894 [0.877, 0.911] | 5305 [4318, 6243] | 0 | 29204 [23760, 34370] |
| threshold | 0.985 [0.981, 0.989] | 749 [539, 967] | 514 [433, 589] | 6381 [4908, 7926] |
| mincostflow | 0.997 [0.996, 0.998] | 151 [92, 215] | 2665 [2642, 2688] | 13062 [12320, 13820] |
| **or_mpc** | 0.996 [0.995, 0.997] | 221 [165, 280] | 528 [473, 583] | **3684** [3061, 4317] |
| rl_hagas | 0.950 [0.940, 0.960] | 2552 [1997, 3116] | 184 [165, 201] | 14879 [11730, 18080] |

Paired differences vs `or_mpc` (replay, per-day, 95% CI): cost, threshold +2448 [441, 4634]; rl_hagas +10127 [4601, 15638]; mincostflow +9447 [9008, 9760]. RL vs threshold: +7679 [4101, 11176] cost (RL worse). Resampled gives the same ordering with CIs excluding 0.

![kpis](../rl_rebalance/figs/real_kpis.png) ![per day](../rl_rebalance/figs/real_per_day.png)

Sensitivity to the assumed initial fleet (replay, no retuning, RL not retrained): cost USD/day at 10% / 30%: none 40619 / 9182; threshold 10040 / 1917; mincostflow 13381 / 11440; or_mpc 5000 / 1863; rl_hagas 20179 / 5634. Ordering unchanged: or_mpc best on cost, threshold close at 30%, RL behind.

## Honest reading
- **RL does not beat the tuned OR baseline on real data. It also does not beat the simple tuned threshold rule.** Its service rate is 95.5% vs 99.7% for or_mpc and its cost is ~4x higher; the gap is statistically clear in the paired tests. It does beat doing nothing (cost about half of `none`) and uses the fewest van km, i.e. it is too passive.
- PPO did not improve on its imitation start (best validation profit 124,874 vs 124,207 at the start of PPO, and the teacher scores ~135,500 on the same kind of days), so the learned policy is essentially a lossy copy of the OR-MPC teacher. With ~20 min of CPU training, 50 agents and 6 neighbours, this is a limited-budget result, not a statement that RL cannot work here; we did not tune PPO hyper-parameters on this instance.
- `mincostflow` achieves the best service (99.8%, fewest lost trips) but by moving 5x more km; it wins on lost trips and loses on cost. `or_mpc` is the best cost trade-off. The lost-trip CIs of or_mpc and mincostflow overlap.
- With 7 held-out days the replay CIs are wide (day-to-day demand varies 3x: 18k on Sunday 28, 55k on Wednesday 31); the paired comparisons are the informative ones. One cold-snap-like low day and weekends are in the sample, but the forecast is a single pooled mean over weekdays and weekends (all policies see the same forecast; the online demand correction factor partly compensates).
- The absolute numbers depend heavily on the assumed fleet and costs. Only the relative ordering is robust (it holds at 10%, 15%, 30%).

## What this does and does not say about Cairo
- Supports: the simulator accepts a real OD tensor through the same API; the OR rolling-horizon baseline is strong on real, bursty, over-dispersed demand, not only on the smooth gravity-model demand of the Cairo simulation; the evaluation protocol (hold-out days, replay plus resampling, bootstrap) is workable.
- Does not say: anything about Cairo demand levels, spatial pattern, e-bike batteries (disabled here), van costs, or willingness to ride. There are **no Cairo trip records**; the Cairo results remain simulated. Citi Bike is a docked system in a dense grid city; the Cairo concept is hub-based with batteries and a different street network. The RL conclusion (not better than OR) is for this instance and training budget and should be expected to carry over qualitatively, not quantitatively.

## API notes (no edits were made to the other agent's files)
- `RebalEnv.reset(..., demand=counts)` spreads each hour's real count uniformly over the four 15-minute steps (multinomial), so within-hour timing of real trips is lost (inherent to hourly tensors).
- Demand of a day depends on the seed only; with `demand=` the seeds only affect splitting and tie-breaking, so replay seeds are just extra replicates.
- `Instance` accepts a single forecast `rates_fc` (no weekday/weekend switching); we pass the training-day mean. A per-day-type forecast would likely help all policies.
- `rl.train` hard-codes the environment resets from `inst.rates` (resampled days) and `val_seeds` default 500..511; fine here, but replayed real days cannot be used for RL training without modifying `rl.py`.
- `sim.run_episode` metrics have no `overflow_vh` key (only inside `env.m`); we used `cost_egp`, which includes overflow. Money fields are named `*_egp` although the unit here is USD.
- `.gitignore` gained two lines for the model checkpoint and logs of this study; `instance.npz` is small and may be committed.
