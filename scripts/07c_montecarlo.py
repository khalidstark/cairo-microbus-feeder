"""Monte-Carlo over demand (decay beta, throughput load, capture) and economics for design B (X hubs, free-floating drop-off).
Portfolio = the 20 highest-demand X zones at base (pilot-scale rollout) and, separately, every candidate zone (P(profit) per zone)."""
import json, numpy as np, pandas as pd
import econ
from scipy.stats import spearmanr
from common import *
N = 1200; rng = np.random.default_rng(42)
cl = pd.read_parquet(PROC/"clusters.parquet"); val = json.load(open(OUT/"flow_validation.json")); MULT = np.array(val["mult"]); lm = np.log(MULT)
PT = pd.read_parquet(PROC/"pairs_beta_grid.parquet"); Zb = pd.read_csv(OUT/"hub_zones.csv")
fc = [f"f{k}" for k in range(len(MULT))]
B = PT.groupby("x")[fc].sum(); KM = PT.assign(w=PT.f2).groupby("x").apply(lambda s: np.average(s.dn, weights=s.w + 1e-9) / 1000)
xs = Zb.x.values; Fm = B.reindex(xs)[fc].values; km = KM.reindex(xs).values; ret = np.clip(cl.board_day.values / cl.alight_day.values, .5, 1.5)[xs]
top20 = np.zeros(len(xs), bool); top20[np.argsort(-Zb.rides_day.values)[:20]] = True
def tri(a, m, b): return rng.triangular(a, m, b, N)
D = dict(beta_mult=np.exp(rng.uniform(np.log(0.7), np.log(3.0), N)), load_factor=rng.uniform(0.5, 0.9, N), turnover=rng.uniform(1.5, 2.5, N), capture=tri(0.01, 0.05, 0.15),
         capex=tri(18800, 26900, 43000), life_m=tri(9, 24, 48), theft=tri(0.03, 0.10, 0.40), ops=tri(450, 800, 1500), umax=tri(4.0, 8.0, 12.0), peak_share=rng.uniform(0.09, 0.16, N),
         fare_mult=rng.uniform(0.8, 2.0, N), zone_opex=tri(800, 1500, 3000), reb_per_ride=tri(0, 2, 6), elasticity=tri(0.5, 1.2, 2.0), eligible=rng.uniform(0.5, 1.0, N))
def interp(bm):
    w = np.log(bm); k = int(np.clip(np.searchsorted(lm, w) - 1, 0, len(lm) - 2)); a = (w - lm[k]) / (lm[k+1] - lm[k])
    return np.exp((1 - a) * np.log(Fm[:, k] + 1e-9) + a * np.log(Fm[:, k+1] + 1e-9))
rows = []; zprof = np.zeros((N, len(xs)), dtype=np.float32)
for n in range(N):
    p = dict(econ.BASE); p.update(capex=D["capex"][n], life_m=D["life_m"][n], theft=D["theft"][n], ops=D["ops"][n], umax=D["umax"][n], peak_share=D["peak_share"][n], fare_mult=D["fare_mult"][n],
                                  zone_opex_month=D["zone_opex"][n], reb_per_ride=D["reb_per_ride"][n], elasticity=D["elasticity"][n])
    f = interp(D["beta_mult"][n]) * (D["load_factor"][n] * D["turnover"][n] / (0.7 * 2.0))
    rides = f * D["capture"][n] * D["fare_mult"][n] ** (-D["elasticity"][n]) * D["eligible"][n] * (1 + ret)
    for i in range(len(xs)):
        r_ = rides[i]
        zprof[n, i] = econ.zone_econ(r_, km[i], p)["profit_month"] if r_ >= 0.5 else -1e9
    pr = zprof[n, top20]; 
    z = [econ.zone_econ(rides[i], km[i], p) for i in np.where(top20)[0]]
    veh = sum(a["vehicles"] for a in z); rr = rides[top20].sum()
    rows.append(dict(profit_month=float(pr.sum()), vehicles=veh, rides_day=float(rr), rides_veh_day=float(rr / veh), capex=sum(a["capex"] for a in z), zones_profitable=int((pr > 0).sum()),
                     profit_if_only_profitable=float(pr[pr > 0].sum()), **{("d_"+k): v[n] for k, v in D.items()}))
R = pd.DataFrame(rows); R.to_csv(OUT/"montecarlo_draws.csv", index=False)
q = lambda s: [float(s.quantile(v)) for v in (.05, .5, .95)]
S = dict(N=N, portfolio="top-20 zones by base demand", profit_month_p5_p50_p95=q(R.profit_month), profit_pick_profitable_only_p5_p50_p95=q(R.profit_if_only_profitable), rides_day_p5_p50_p95=q(R.rides_day),
         vehicles_p5_p50_p95=q(R.vehicles), rides_veh_day_p5_p50_p95=q(R.rides_veh_day), capex_p5_p50_p95=q(R.capex), prob_portfolio_profit_positive=float((R.profit_month > 0).mean()),
         prob_if_fare_mult_le_1=float((R[R.d_fare_mult <= 1.0].profit_month > 0).mean()), prob_if_fare_mult_ge_1p5=float((R[R.d_fare_mult >= 1.5].profit_month > 0).mean()),
         mean_zones_profitable_of_20=float(R.zones_profitable.mean()))
S["spearman_with_profit"] = {k: float(spearmanr(R["d_"+k], R.profit_month)[0]) for k in D}
R["cap_bin"] = pd.cut(R.d_capture, [0, .03, .06, .10, .16]); R["fare_bin"] = pd.cut(R.d_fare_mult, [0, 1.0, 1.4, 2.0])
S["prob_by_capture_fare"] = {f"capture {a} | fare x{b}": float((g.profit_month > 0).mean()) for (a, b), g in R.groupby(["cap_bin", "fare_bin"], observed=True)}
Zb["prob_profit"] = (zprof > 0).mean(0); Zb["profit_p5"] = np.percentile(np.where(zprof < -1e8, 0, zprof), 5, axis=0); Zb["profit_p95"] = np.percentile(np.where(zprof < -1e8, 0, zprof), 95, axis=0)
Zb.to_csv(OUT/"hub_zones.csv", index=False)
S["zones_with_prob_gt_50pct"] = int((Zb.prob_profit > .5).sum()); S["zones_with_prob_gt_80pct"] = int((Zb.prob_profit > .8).sum())
json.dump(S, open(OUT/"montecarlo.json", "w"), indent=1); print(json.dumps(S, indent=1))
