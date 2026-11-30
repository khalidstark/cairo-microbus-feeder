# OR model for rebalancing: rolling-horizon time-expanded LP

Code: `rl_rebalance/baselines.py` (`ORMPCPolicy`, `MinCostFlowPolicy`, `ThresholdPolicy`), simulator `rl_rebalance/sim.py`.
**Demand caveat: all Cairo demand used here is SIMULATED (revealed-behaviour demand model with an assumed 8% share won, gravity-model destinations, assumed commuter peak); there are no Cairo trip records.** The model below is what a planner would solve with a real forecast.

## 1. Sets and parameters
- Regions (hubs) `i, j in I`, |I| = N (the 59 hubs that are profitable at base in the revealed-behaviour demand model). Hours `t = 0..H-1` of the planning horizon (H = 3-5, tuned); current hour `h`.
- Arc set `A` = K = 10 nearest neighbours of every hub by road distance (plus reverse arcs), to keep the LP small (784 arcs).
- Forecast (expected values, from the simulated demand model): departures `D[t,i] = corr * sum_j lam[h+t,i,j]`, destination shares `P[t,j,i] = lam[h+t,j,i] / sum_k lam[h+t,j,k]`. `corr` is a running ratio of observed to forecast demand of the day (clipped 0.5-2), the only online correction.
- Observed state: `s0[i]` = available vehicles at hub i plus vehicles already in transit towards it. Closed hubs are removed from the arc set and their arrivals redirected to the nearest open hub in the forecast.
- Costs: fare `f_i` (EGP, net of 3% fee); van cost per vehicle moved on arc (i,j): `c_ij = d_ij / q * (1 + dh) * c_km` with van capacity q = 12, deadhead factor dh = 1, c_km = EGP 12 per km; van minutes per vehicle `tau_ij = (d_ij / v * 60 * (1 + dh) + l) / q` (v = 20 km/h, l = 5 min load/unload); van time budget per hour `T = n_vans * 60` min; zone capacity `cap_i` (soft); overflow cost `o` per vehicle-hour above capacity; terminal weight `theta` (tuned).
- Calibration constants (tuned on training seeds): `alpha` (share of arrivals reusable inside the same hour), `kappa = 0.9` (share of arriving vehicles that are usable, i.e. not flat), `gamma = 0.5` (share of relocated vehicles that arrive in time for the same hour).

## 2. Variables (continuous, >= 0)
`x[t,a]` vehicles relocated on arc a at the start of hour t; `y[t,i]` trips served by hub i in hour t; `s[t,i]` inventory at the end of hour t (start of t+1); `w[t,i]` overflow above capacity; `r[i]` terminal shortfall.

## 3. Constraints
1. Demand: `y[t,i] <= D[t,i]`.
2. Inventory balance (fluid): `s[t,i] = s[t-1,i] - sum_{a=(i,.)} x[t,a] + sum_{a=(.,i)} x[t,a] - y[t,i] + kappa * sum_j y[t,j] P[t,j,i]`, with `s[-1] = s0`.
3. Availability inside the hour: `y[t,i] <= s[t-1,i] - out[t,i] + gamma * in[t,i] + alpha * kappa * sum_j y[t,j] P[t,j,i]` (vehicles returning within the hour can be rented again; this is the aggregation of the 15-minute dynamics of the simulator into one hourly row).
4. Relocation out of a hub cannot exceed its inventory: `sum_{a=(i,.)} x[t,a] <= s[t-1,i]`.
5. Van capacity and fleet limit (the limited number of vans): `sum_a tau_a x[t,a] <= T` for every t.
6. Zone capacity (soft): `s[t,i] - w[t,i] <= cap_i`.
7. Closed hubs: `x = 0` on arcs touching them.
8. Terminal condition: `r[i] >= tgt_i - s[H-1,i]`, `tgt_i` = expected departures of the first hour after the horizon (avoids emptying hubs at the end of the horizon).

## 4. Objective
maximise `sum_t sum_i f_i y[t,i] - sum_t sum_a c_a x[t,a] - o * sum w - theta * sum_i f_i r[i]`, i.e. served revenue minus van cost minus overflow minus terminal shortage.

## 5. How it is solved
LP solved with `scipy.optimize.linprog` (HiGHS), sparse matrices. Every hour, for each simulated day, the model is rebuilt from the observed state and the first-hour decisions `x[0,a]` are executed after rounding to the nearest integer; the simulator then clips them to the physical inventory, destination room and van time budget (rolling horizon / model-predictive control). Integrality is relaxed: the LP optimum is fractional (the forecast demands are fractional; in a measured instance all 31 non-zero relocation variables were fractional), so first-hour flows are rounded to the nearest integer and the simulator then clips them. The rounding changes each arc by < 1 vehicle; an integer program (MILP) for the first hour would remove it but was not implemented, and the rounding effect was not measured separately.

## 6. Forecast error
The planner uses expected rates, while the simulated truth carries (a) Poisson noise, (b) a log-normal city-wide day factor (sigma 0.15) and per-hub factors (sigma 0.15), (c) in the held-out scenarios an unforecast demand surge (x1.8 at five hubs, 13-16 h) and a hub outage (visible through the open mask only). The online factor `corr` adapts the whole forecast to the day; per-hub errors and the surge are not adapted, so the plan lags the surge by design. An oracle comparison was not run.

## 7. Complexity
Variables `H (|A| + 3N) + N` (4 x (784 + 177) + 59 = 3.9 k for H = 4); about 4 x (3N + 1) + N rows plus arc-linking rows. HiGHS solved one instance in 0.14 s on a loaded laptop, a full simulated day (24 re-solves) in about 3 s. Complexity is polynomial (LP); the integer version (van routing, MILP) is NP-hard but is not required for hourly decisions with fractional van loads. The simplification: van loads are fractional (multi-stop consolidation assumed), not a vehicle-routing problem; a real pilot needs a VRP or at least a daily van route plan.

## 8. Related policies (same information, same van limits)
- `mincostflow`: the project's earlier surplus/deficit min-cost flow (`scripts/07b_optimize.py`), in rolling hourly form: target inventory = fleet share proportional to expected departures of the next `La` hours; transportation LP minimises road km subject to supply, deficit and the van-time budget. One step, no dynamics, no cost-benefit trade-off: it moves vehicles whenever a hub is off target.
- `threshold`: greedy rule with grid-searched parameters (need = a * expected departures + b; surplus above need * (1 + hi) + b; nearest surplus first until the van time is spent).
- All tuned on 16 training seeds of the base scenario only (`scripts/rebalance_tune.py`, results in `outputs/rebalance_tuned.json`).
