"""Monte-Carlo over demand (decay beta, throughput load, capture) and economics (costs, fares, utilisation) for the base siting."""
import json, numpy as np, pandas as pd
import econ
from scipy.stats import spearmanr
from common import *
N = 3000; rng = np.random.default_rng(42)
cl = pd.read_parquet(PROC/"clusters.parquet"); val = json.load(open(OUT/"flow_validation.json")); MULT = np.array(val["mult"])
PT = pd.read_parquet(PROC/"pairs_beta_grid.parquet"); sel = json.load(open(PROC/"sel_index.json")); zx = np.load(PROC/"sel_zx.npy"); zy = np.load(PROC/"sel_zy.npy")
xs, ys = sel["xs"], sel["ys"]
t = pd.read_parquet(PROC/"pairs_selected_input.parquet"); t = t[zx[t.xi.values] & zy[t.yi.values]].copy()
P = PT.merge(t[["x","ysc","xi","yi"]], on=["x","ysc"])
Fm = P[[f"f{k}" for k in range(len(MULT))]].values; lm = np.log(MULT)
ret = np.clip(cl.board_day.values / cl.alight_day.values, .5, 1.5)[P.x.values]
dnk = P.dn.values / 1000
nxz = int(P.xi.max()) + 1; nyz = int(P.yi.max()) + 1
def tri(a, m, b, n): return rng.triangular(a, m, b, n)
D = dict(
    beta_mult=np.exp(rng.uniform(np.log(0.7), np.log(3.0), N)),      # decay relative to full-trip MLE beta; >1 = more local destinations
    load_factor=rng.uniform(0.5, 0.9, N), turnover=rng.uniform(1.5, 2.5, N),
    capture=tri(0.01, 0.05, 0.15, N),
    capex=tri(18800, 26900, 43000, N), life_m=tri(9, 24, 48, N), theft=tri(0.03, 0.10, 0.40, N), ops=tri(450, 800, 1500, N),
    umax=tri(3.5, 6.0, 10.0, N), peak_share=rng.uniform(0.09, 0.16, N), fare_mult=rng.uniform(0.8, 2.0, N), zone_opex=tri(800, 1500, 3000, N))
def interp(bm):
    w = np.log(bm); k = np.clip(np.searchsorted(lm, w) - 1, 0, len(lm) - 2); a = (w - lm[k]) / (lm[k+1] - lm[k])
    return np.exp((1 - a) * np.log(Fm[:, k] + 1e-9) + a * np.log(Fm[:, k+1] + 1e-9))
rows = []
for n in range(N):
    p = dict(econ.BASE); p.update(capex=D["capex"][n], life_m=D["life_m"][n], theft=D["theft"][n], ops=D["ops"][n], umax=D["umax"][n], peak_share=D["peak_share"][n],
                                 fare_mult=D["fare_mult"][n], zone_opex_month=D["zone_opex"][n])
    f = interp(D["beta_mult"][n]) * (D["load_factor"][n] * D["turnover"][n] / (0.7 * 2.0))
    dep = f * D["capture"][n]
    dx = np.bincount(P.xi.values, weights=dep, minlength=nxz); dy = np.bincount(P.yi.values, weights=dep * ret, minlength=nyz)
    kmx = np.bincount(P.xi.values, weights=dep * dnk, minlength=nxz) / np.maximum(dx, 1e-9); kmy = np.bincount(P.yi.values, weights=dep * ret * dnk, minlength=nyz) / np.maximum(dy, 1e-9)
    prof = 0; veh = 0; rides = 0; capex = 0; pz = []; vec_pz = []
    for arr, kms in ((dx, kmx), (dy, kmy)):
        for r_, k_ in zip(arr, kms):
            if r_ < 0.5: 
                continue
            z = econ.zone_econ(r_, max(k_, 0.5), p); prof += z["profit_month"]; veh += z["vehicles"]; rides += r_; capex += z["capex"]; pz.append(z["profit_month"] > 0)
    # rebalancing van cost approx: 10% of vehicles moved daily x 4 km x van cost / van capacity
    reb = veh * 0.10 * 4.0 * 2 / p["van_cap"] * p["van_km_cost"] * 30
    rows.append(dict(profit_month=prof - reb, profit_before_reb=prof, vehicles=veh, rides_day=rides, rides_veh_day=rides / max(veh, 1), capex=capex, share_zones_profitable=np.mean(pz) if pz else 0, **{k: v[n] for k, v in D.items()}))
R = pd.DataFrame(rows); R.to_csv(OUT/"montecarlo_draws.csv", index=False)
q = lambda s: [float(s.quantile(v)) for v in (.05, .5, .95)]
summ = dict(N=N, profit_month_p5_p50_p95=q(R.profit_month), rides_day_p5_p50_p95=q(R.rides_day), vehicles_p5_p50_p95=q(R.vehicles), rides_veh_day_p5_p50_p95=q(R.rides_veh_day),
            prob_network_profit_positive=float((R.profit_month > 0).mean()), prob_profit_at_fare_mult_le_1=float((R[R.fare_mult <= 1.0].profit_month > 0).mean()),
            prob_profit_at_fare_mult_ge_1p5=float((R[R.fare_mult >= 1.5].profit_month > 0).mean()), capex_p5_p50_p95=q(R.capex))
summ["spearman_with_profit"] = {k: float(spearmanr(R[k], R.profit_month)[0]) for k in D}
# probability bins by capture x fare
R["cap_bin"] = pd.cut(R.capture, [0, .03, .06, .10, .16]); R["fare_bin"] = pd.cut(R.fare_mult, [0, 1.0, 1.4, 2.0])
summ["prob_by_capture_fare"] = {f"{a}|{b}": float((g.profit_month > 0).mean()) for (a, b), g in R.groupby(["cap_bin", "fare_bin"], observed=True)}
# break-even surface (deterministic, median costs) per capture
json.dump(summ, open(OUT/"montecarlo.json", "w"), indent=1); print(json.dumps(summ, indent=1))
