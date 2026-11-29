"""Design B (recommended): X-hub zone with free-floating drop-off in the Y catchment (no Y zone needed) + vans collect displaced vehicles.
Exact MILP (knapsack on zones) under a capex budget, baselines, and ablations on the demand calibration."""
import json, time, numpy as np, pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds
import econ, demand
from common import *
import sys
TAG = sys.argv[1] if len(sys.argv) > 1 else "base"; FM = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
p0 = dict(econ.BASE); p0["fare_mult"] = FM; cl = pd.read_parquet(PROC/"clusters.parquet"); cl["ret"] = (cl.board_day / cl.alight_day).clip(.5, 1.5)
val = json.load(open(OUT/"flow_validation.json")); PT = pd.read_parquet(PROC/"pairs_beta_grid.parquet")
def per_x_from_pairs(col="f2"):
    g = PT.assign(w=PT[col]).groupby("x").apply(lambda s: pd.Series(dict(band=s.w.sum(), km=np.average(s.dn, weights=s.w + 1e-9) / 1000))).reset_index()
    return g
def zones_table(g, p, cap=None):
    cap = (p["capture"] if cap is None else cap) * p["fare_mult"] ** (-p["elasticity"])
    rows = []
    for _, r in g.iterrows():
        rides = r.band * cap * (1 + cl.ret.values[int(r.x)])
        if rides < 0.5: continue
        z = econ.zone_econ(rides, r.km, p); z.update(x=int(r.x), rides_day=rides, ride_km=r.km, band_flow=r.band); rows.append(z)
    return pd.DataFrame(rows)
def knap(Z, budget):
    n = len(Z); c = -Z.profit_month.values
    A = Z.capex.values[None, :]
    t = time.time(); res = milp(c, constraints=LinearConstraint(A, -np.inf, budget), integrality=np.ones(n), bounds=Bounds(0, 1), options=dict(time_limit=30, mip_rel_gap=1e-6))
    sel = res.x > .5; return sel, dict(profit=float(-res.fun), gap=getattr(res, "mip_gap", None), time_s=time.time() - t, n=int(sel.sum()))
out = {}
g = per_x_from_pairs(); Z = zones_table(g, p0); Z["name"] = cl.name.values[Z.x.values]; Z["lon"] = cl.lon.values[Z.x.values]; Z["lat"] = cl.lat.values[Z.x.values]
Z["alight_day"] = cl.alight_day.values[Z.x.values]; Z["rank"] = cl["rank"].values[Z.x.values]; Z["n_micro_routes"] = cl.n_micro_routes.values[Z.x.values]; Z["metro_dist_m"] = cl.metro_dist_m.values[Z.x.values]
Z = Z.sort_values("profit_month", ascending=False).reset_index(drop=True)
out["base_all_x"] = dict(n_candidates=len(Z), n_profitable=int((Z.profit_month > 0).sum()), profit_if_all_profitable=float(Z[Z.profit_month > 0].profit_month.sum()), rides_day_profitable=float(Z[Z.profit_month > 0].rides_day.sum()),
                         vehicles_profitable=int(Z[Z.profit_month > 0].vehicles.sum()), capex_profitable=float(Z[Z.profit_month > 0].capex.sum()),
                         total_rides_all=float(Z.rides_day.sum()))
# budget sweep with exact MILP vs baselines
sweep = []
for B in [1e6, 2e6, 5e6, 10e6, 20e6, 40e6]:
    sel, info = knap(Z, B)
    # baseline 1: top by interchange throughput until budget; baseline 2: random order; baseline 3: top by raw band demand
    def fill(order):
        s = 0; pr = 0
        for i in order:
            if s + Z.capex[i] <= B: s += Z.capex[i]; pr += Z.profit_month[i]
        return pr
    thr = Z.sort_values("alight_day", ascending=False).index; dem = Z.sort_values("rides_day", ascending=False).index
    rr = np.mean([fill(np.random.default_rng(k).permutation(len(Z))) for k in range(30)])
    sweep.append(dict(budget=B, milp_profit_month=info["profit"], milp_zones=info["n"], gap=info["gap"], time_s=info["time_s"], rides_day=float(Z.rides_day[sel].sum()),
                      greedy_throughput=fill(thr), greedy_demand=fill(dem), random=float(rr)))
    print(sweep[-1], flush=True)
out["sweep"] = sweep
sel, info = knap(Z, 1e12); Z["selected"] = sel; out["unconstrained"] = info
# ---- ablations (each re-runs gravity; zones from profit>0)
def band_x(F, p):
    m = F["inband"]; j = F["j"][m]; T = F["T"][m]; d = F["dn"][m] / 1000
    band = np.bincount(j, weights=T, minlength=len(cl)); km = np.bincount(j, weights=T * d, minlength=len(cl)) / np.maximum(band, 1e-9)
    return pd.DataFrame(dict(x=np.arange(len(cl)), band=band, km=km))
base_set = set(Z[Z.profit_month > 0].x)
abl = {}
b0 = val["beta0"]
for name, beta, attr in [("calibrated_beta_jobs_pop_poi", b0, "cal"), ("no_calibration_uniform_attraction_beta0.5", 0.5, "uniform"), ("no_calibration_assumed_poi_weights_beta0.5", 0.5, "tidal"), ("calibrated_beta_pop_only_attraction", b0, "pop_only")]:
    F = demand.flows(beta, attr=attr); Za = zones_table(band_x(F, p0), p0); pos = Za[Za.profit_month > 0]; s_ = set(pos.x)
    top20a = set(Za.sort_values("rides_day", ascending=False).head(20).x); top20b = set(Z.sort_values("rides_day", ascending=False).head(20).x)
    abl[name] = dict(beta=beta, total_rides_day=float(Za.rides_day.sum()), n_profitable=len(s_), profit_month=float(pos.profit_month.sum()), jaccard_profitable_vs_base=len(s_ & base_set) / max(1, len(s_ | base_set)),
                     top20_overlap=len(top20a & top20b) / 20)
    print(name, abl[name], flush=True)
out["ablation"] = abl
# interchange-rank sensitivity to load-factor / headway cap assumptions
R = pd.read_parquet(PROC/"route_stop_alight.parquet"); R = R[~R.metro]
from scipy.stats import spearmanr
base_rank = None; sens = {}
for name, lf, cap_v in [("base LF0.7 no cap", .7, 1e9), ("LF0.5", .5, 1e9), ("LF0.9", .9, 1e9), ("veh/h cap 30 per route-dir", .7, 30.0)]:
    r = R.copy(); capm = np.minimum(r.veh_day, cap_v * 17) if cap_v < 1e8 else r.veh_day
    pax = r.alight_share * r.cap * lf * 2.0 * capm; v = pax.groupby(r.cl).sum()
    if base_rank is None: base_rank = v
    sens[name] = float(spearmanr(base_rank.reindex(v.index), v)[0]) if name != "base LF0.7 no cap" else 1.0
    sens[name + "_top20_overlap"] = len(set(v.sort_values(ascending=False).head(20).index) & set(base_rank.sort_values(ascending=False).head(20).index)) / 20
out["interchange_rank_sensitivity"] = sens
sfx = "" if TAG == "base" else "_" + TAG
Z.to_csv(OUT/f"hub_zones{sfx}.csv", index=False); json.dump(out, open(OUT/f"hub_design{sfx}.json", "w"), indent=1, default=float)
print(json.dumps({k: v for k, v in out.items() if k not in ("sweep",)}, indent=1, default=float))
