"""Re-solve hub siting MILP (knapsack under capex budget, HiGHS) with the v2 demand, and robust variants:
 (a) nominal median profit, (b) robust: maximise the conformal 90%-lower-bound profit, (c) chance-style: only hubs with P(profit)>0.5 from MC.
Baselines: greedy by demand, greedy by throughput, random. Reports MIP gap and time. Usage: python analysis_v2/08_milp_v2.py [csv]"""
import sys, json, time, numpy as np, pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds
csv = sys.argv[1] if len(sys.argv) > 1 else "analysis_v2/out/hub_zones_v2_revealed_conformal.csv"
Z = pd.read_csv(csv); Z = Z[Z.capex > 0].reset_index(drop=True)
def knap(profit, capex, B):
    t = time.time(); r = milp(-profit, constraints=LinearConstraint(capex[None, :], -np.inf, B), integrality=np.ones(len(Z)), bounds=Bounds(0, 1), options=dict(time_limit=30, mip_rel_gap=1e-6))
    s = r.x > .5; return s, dict(gap=getattr(r, "mip_gap", None), time_s=time.time() - t)
def fill(order, profit, capex, B):
    s = 0; pr = 0
    for i in order:
        if s + capex[i] <= B and profit[i] > -1e8: s += capex[i]; pr += profit[i]
    return pr
cap = Z.capex.values; pm = Z.profit_month.values; lo = Z["profit_lo_alpha0.1"].values if "profit_lo_alpha0.1" in Z else pm
out = []
for B in (2e6, 5e6, 10e6, 20e6, 40e6):
    s, info = knap(pm, cap, B); sr, ir = knap(lo, cap, B)
    thr = np.argsort(-Z.alight_day.values); dem = np.argsort(-Z.rides_day.values)
    rnd = np.mean([fill(np.random.default_rng(k).permutation(len(Z)), pm, cap, B) for k in range(30)])
    out.append(dict(budget=B, milp_profit=float(pm[s].sum()), milp_hubs=int(s.sum()), gap=info["gap"], time_s=info["time_s"], greedy_demand=float(fill(dem, pm, cap, B)),
                    greedy_throughput=float(fill(thr, pm, cap, B)), random=float(rnd), robust_milp_hubs=int(sr.sum()), robust_nominal_profit=float(pm[sr].sum()),
                    robust_lower_bound_profit=float(lo[sr].sum()), overlap_nominal_robust=float((s & sr).sum() / max(1, (s | sr).sum()))))
    print(out[-1], flush=True)
json.dump(out, open("analysis_v2/out/milp_v2.json", "w"), indent=1)
