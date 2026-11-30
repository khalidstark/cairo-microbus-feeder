"""Monte-Carlo v2: demand/capture re-based on REAL Cairo behaviour instead of the assumed capture tri(1,5,15)% and fare prior U(0.8,2.0).
rides_x = alight_x*lt * elig * (q_e + q_a*ret_x) * w * g_x * fare_mult^-eps
  q_e, q_a : revealed share of microbus-family trips with a paid-motorised (tuktuk/taxi/ride-hail) EGRESS / ACCESS leg (TfC OD survey mode chains; analysis_v2/out/revealed_egress.json), SE x2 design effect
  w        : share of paid-motorised egress won by an e-bike hub (NOT identifiable from data; prior tri; also solved for as break-even w*)
  g_x      : hub geometry factor = (band flow / alighters) relative to network mean (gravity model)
  fare     : tri around base fare multiplier 1.0 (fare prior narrowed: the survey shows paid-egress insensitive to income and WTP evidence caps fares)
Scenario 'wage': capture = wage-based WTP threshold share (lower bound), from price_of_fast_access.json."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); sys.path.insert(0, "analysis_v2")
import econ
from scipy.stats import spearmanr
from common import *
N = 1500; rng = np.random.default_rng(11)
rev = json.load(open("analysis_v2/out/revealed_egress.json")); pf = json.load(open("analysis_v2/out/price_of_fast_access.json"))
cl = pd.read_parquet(PROC/"clusters.parquet"); val = json.load(open(OUT/"flow_validation.json")); MULT = np.array(val["mult"]); lm = np.log(MULT)
PT = pd.read_parquet(PROC/"pairs_beta_grid.parquet"); Zb = pd.read_csv(OUT/"hub_zones.csv")
fc = [f"f{k}" for k in range(len(MULT))]
B = PT.groupby("x")[fc].sum(); KM = PT.assign(w=PT.f2).groupby("x").apply(lambda s: np.average(s.dn, weights=s.w + 1e-9) / 1000)
xs = Zb.x.values; Fm = B.reindex(xs)[fc].values; km = KM.reindex(xs).values
SRC = sys.argv[2] if len(sys.argv) > 2 else "base"
if SRC == "units":                         # demand re-run with shared functional population units + hourly attraction (09_units_demand.py)
    BU = pd.read_parquet("analysis_v2/out/band_units.parquet").set_index("x"); Fm = BU.reindex(xs)[fc].values; km = np.where(np.isnan(BU.reindex(xs).km.values), km, BU.reindex(xs).km.values)
al = cl.alight_day.values[xs]; bd = cl.board_day.values[xs]; ret = np.clip(bd / al, .5, 1.5)
sbar = np.nansum(Fm[:, 2]) / al.sum()
def tri(a, m, b): return rng.triangular(a, m, b, N)
qe_m, qa_m = rev["paid_egress"]["share"], rev["paid_access"]["share"]
SCEN = sys.argv[1] if len(sys.argv) > 1 else "revealed"; TAGF = SCEN + ("" if SRC == "base" else "_" + SRC)
wage_share = pf["lambda_H200"]["wtp_share_vot50"]            # lower bound capture per transit trip at base fare (wage-VOT 50%)
D = dict(beta_mult=np.exp(rng.uniform(np.log(0.7), np.log(3.0), N)), load_factor=rng.uniform(0.5, 0.9, N), turnover=rng.uniform(1.5, 2.5, N),
         q_e=np.clip(rng.normal(qe_m, 2 * (rev["paid_egress"]["ci95"][1] - rev["paid_egress"]["ci95"][0]) / 3.92, N), .03, None),
         q_a=np.clip(rng.normal(qa_m, 2 * (rev["paid_access"]["ci95"][1] - rev["paid_access"]["ci95"][0]) / 3.92, N), .005, None),
         w=tri(0.02, 0.08, 0.30), capex=tri(18800, 26900, 43000), life_m=tri(9, 24, 48), theft=tri(0.03, 0.10, 0.40), ops=tri(450, 800, 1500), umax=tri(4.0, 8.0, 12.0),
         peak_share=rng.uniform(0.09, 0.16, N), fare_mult=tri(0.8, 1.0, 1.6), zone_opex=tri(800, 1500, 3000), reb_per_ride=tri(0, 2, 6), elasticity=tri(0.5, 1.2, 2.0), eligible=rng.uniform(0.5, 1.0, N))
def interp(bm):
    w = np.log(bm); k = int(np.clip(np.searchsorted(lm, w) - 1, 0, len(lm) - 2)); a = (w - lm[k]) / (lm[k+1] - lm[k])
    return np.exp((1 - a) * np.log(Fm[:, k] + 1e-9) + a * np.log(Fm[:, k+1] + 1e-9))
def rides_fn(band, lt, q_e, q_a, w, elig, fm, eps):
    g = np.clip(band / (al * lt) / sbar, 0.25, 3.0)
    base = al * lt * elig * (q_e + q_a * ret) * w * g
    return base * fm ** (-eps)
def pdict(n=None, **kw):
    p = dict(econ.BASE)
    if n is not None: p.update(capex=D["capex"][n], life_m=D["life_m"][n], theft=D["theft"][n], ops=D["ops"][n], umax=D["umax"][n], peak_share=D["peak_share"][n], fare_mult=D["fare_mult"][n], zone_opex_month=D["zone_opex"][n], reb_per_ride=D["reb_per_ride"][n], elasticity=D["elasticity"][n])
    p.update(kw); return p
# base case (all central values)
lt0 = 1.0; band0 = Fm[:, 2]
if SCEN == "revealed": r0 = rides_fn(band0, 1.0, qe_m, qa_m, 0.08, 0.75, 1.0, 1.2)
else: r0 = al * 0.75 * wage_share * np.clip(band0 / al / sbar, .25, 3) * (1 + ret) / 2
p0 = pdict(); base = [econ.zone_econ(r, k_, p0) if r >= .5 else dict(profit_month=-1e9, vehicles=0, capex=0, rides_per_veh_day=0) for r, k_ in zip(r0, km)]
Zb2 = Zb[["x", "name", "lon", "lat", "alight_day", "rank", "n_micro_routes", "metro_dist_m"]].copy(); Zb2["rides_day"] = r0; Zb2["ride_km"] = km
Zb2["profit_month"] = [b["profit_month"] for b in base]; Zb2["vehicles"] = [b["vehicles"] for b in base]; Zb2["capex"] = [b["capex"] for b in base]; Zb2["rides_per_veh_day"] = [b["rides_per_veh_day"] for b in base]
# break-even w* (revealed scenario): smallest w with profit>0 at base params
def wstar(i):
    lo, hi = 0.001, 3.0
    for _ in range(30):
        mid = (lo + hi) / 2; r = rides_fn(band0, 1.0, qe_m, qa_m, mid, 0.75, 1.0, 1.2)[i]
        if r >= 0.5 and econ.zone_econ(r, km[i], p0)["profit_month"] > 0: hi = mid
        else: lo = mid
    return hi
if SCEN == "revealed": Zb2["w_star"] = [wstar(i) for i in range(len(xs))]
top20 = np.zeros(len(xs), bool); top20[np.argsort(-Zb2.rides_day.values)[:20]] = True
rows = []; zprof = np.zeros((N, len(xs)), dtype=np.float32)
for n in range(N):
    p = pdict(n); band = interp(D["beta_mult"][n]); lt = D["load_factor"][n] * D["turnover"][n] / (0.7 * 2.0)
    if SCEN == "revealed": rides = rides_fn(band, lt, D["q_e"][n], D["q_a"][n], D["w"][n], D["eligible"][n], D["fare_mult"][n], D["elasticity"][n])
    else: rides = al * lt * D["eligible"][n] * wage_share * np.clip(band / (al * lt) / sbar, .25, 3) * (1 + ret) / 2 * D["fare_mult"][n] ** (-D["elasticity"][n])
    zz = [econ.zone_econ(r, k_, p)["profit_month"] if r >= .5 else -1e9 for r, k_ in zip(rides, km)]; zprof[n] = zz
    z = [econ.zone_econ(rides[i], km[i], p) for i in np.where(top20)[0]]; pr = zprof[n, top20]
    veh = sum(a_["vehicles"] for a_ in z); rr = rides[top20].sum()
    rows.append(dict(profit_month=float(pr.sum()), vehicles=veh, rides_day=float(rr), rides_veh_day=float(rr / veh), capex=sum(a_["capex"] for a_ in z), zones_profitable=int((pr > 0).sum()),
                     n_profitable_all=int((zprof[n] > 0).sum()), **{("d_" + k): v[n] for k, v in D.items()}))
R = pd.DataFrame(rows); R.to_csv(f"analysis_v2/out/mc_v2_{TAGF}_draws.csv", index=False)
q = lambda s: [float(s.quantile(v)) for v in (.05, .5, .95)]
S = dict(scenario=SCEN, N=N, portfolio="top-20 hubs by base demand", profit_month_p5_p50_p95=q(R.profit_month), rides_day_p5_p50_p95=q(R.rides_day), vehicles_p5_p50_p95=q(R.vehicles), rides_veh_day_p5_p50_p95=q(R.rides_veh_day),
         capex_p5_p50_p95=q(R.capex), prob_portfolio_profit_positive=float((R.profit_month > 0).mean()), n_viable_hubs_all_p5_p50_p95=q(R.n_profitable_all),
         base_n_profitable=int((Zb2.profit_month > 0).sum()), base_profit_if_profitable=float(Zb2[Zb2.profit_month > 0].profit_month.sum()), base_rides_profitable=float(Zb2[Zb2.profit_month > 0].rides_day.sum()),
         base_total_rides=float(Zb2.rides_day.sum()), base_vehicles_profitable=int(Zb2[Zb2.profit_month > 0].vehicles.sum()), base_capex_profitable=float(Zb2[Zb2.profit_month > 0].capex.sum()))
S["spearman_with_profit"] = {k: float(spearmanr(R["d_" + k], R.profit_month)[0]) for k in D}
Zb2["prob_profit"] = (zprof > 0).mean(0); zp = np.where(zprof < -1e8, 0, zprof); Zb2["profit_p5"] = np.percentile(zp, 5, axis=0); Zb2["profit_p50"] = np.percentile(zp, 50, axis=0); Zb2["profit_p95"] = np.percentile(zp, 95, axis=0)
S["hubs_prob_gt_50"] = int((Zb2.prob_profit > .5).sum()); S["hubs_prob_gt_80"] = int((Zb2.prob_profit > .8).sum())
if SCEN == "revealed": S["w_star_quantiles_top20"] = {str(k): float(v) for k, v in Zb2[top20].w_star.quantile([.1, .5, .9]).items()}; S["w_star_best_hub"] = float(Zb2.w_star.min()); S["share_hubs_wstar_below_0p08"] = float((Zb2.w_star < 0.08).mean())
Zb2.to_csv(f"analysis_v2/out/hub_zones_v2_{TAGF}.csv", index=False); json.dump(S, open(f"analysis_v2/out/mc_v2_{TAGF}.json", "w"), indent=1); print(json.dumps(S, indent=1))
