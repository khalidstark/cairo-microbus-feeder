"""Siting MILP (profit + budget/coverage), baselines, precise Erlang evaluation, rebalancing (min-cost flow), ablations."""
import json, time, numpy as np, pandas as pd, networkx as nx
import econ, siting, demand
from common import *
p0 = dict(econ.BASE)
cl = pd.read_parquet(PROC/"clusters.parquet"); val = json.load(open(OUT/"flow_validation.json")); MULT = val["mult"]
PT = pd.read_parquet(PROC/"pairs_beta_grid.parquet")
cl["ret"] = (cl.board_day / cl.alight_day).clip(.5, 1.5)
def build(PT, fcol="f2", cap=0.05, nx_=150, minr=0.3):
    t = PT.copy(); t["f"] = t[fcol]
    top = t.groupby("x").f.sum().sort_values(ascending=False).head(nx_).index; t = t[t.x.isin(top)]
    t["rides"] = t.f * cap * (1 + cl.ret.values[t.x.values]); t = t[t.rides >= minr].copy()
    xs = sorted(t.x.unique()); ys = sorted(t.ysc.unique()); xi = {v: i for i, v in enumerate(xs)}; yi = {v: i for i, v in enumerate(ys)}
    t["xi"] = t.x.map(xi); t["yi"] = t.ysc.map(yi); return t.reset_index(drop=True), xs, ys
def mk_costs(t, p):
    F = econ.vehicle_fixed_month(p)
    net = np.array([econ.ride_econ(d / 1000, p)[2] - F / (30 * p["umax"]) for d in t.dn.values])
    zfix = p["zone_opex_month"] + p["hub_capex"] / 36 + 2 * F
    return net, zfix
def eval_sites(t, zx, zy, p, cap_scale=1.0):
    """Precise evaluation: keep pairs with both ends open; size each zone (X and Y) with Erlang-B; sum profit."""
    s = t[zx[t.xi.values] & zy[t.yi.values]]
    r = s.rides.values * cap_scale / (1 + cl.ret.values[s.x.values]); ret = cl.ret.values[s.x.values]
    dep_x = pd.Series(r, index=s.xi.values).groupby(level=0).sum()
    dep_y = pd.Series(r * ret, index=s.yi.values).groupby(level=0).sum()
    km_x = pd.Series(s.dn.values / 1000 * r, index=s.xi.values).groupby(level=0).sum() / dep_x
    km_y = pd.Series(s.dn.values / 1000 * r * ret, index=s.yi.values).groupby(level=0).sum() / dep_y
    zones = []
    for kind, dep, km in (("X", dep_x, km_x), ("Y", dep_y, km_y)):
        for i, rides in dep.items():
            ze = econ.zone_econ(rides, km[i], p); ze.update(kind=kind, idx=int(i), rides_day=float(rides), ride_km=float(km[i])); zones.append(ze)
    return pd.DataFrame(zones)
out = {"profit": {}, "budget": [], "baselines": {}, "ablation": {}}
# ---------- base profit MILP
t, xs, ys = build(PT); net, zfix = mk_costs(t, p0)
print("pairs", len(t), "X", len(xs), "Y", len(ys))
S = siting.solve(t.xi.values, t.yi.values, t.rides.values, len(xs), len(ys), zfix, zfix, net, mode="profit", tl=120)
print("profit MILP", {k: v for k, v in S.items() if k not in ("zx","zy","w")})
out["profit"] = dict(time_s=S["time"], gap=S["gap"], obj_month=S["obj"], n_x=int(S["zx"].sum()), n_y=int(S["zy"].sum()), status=int(S["status"]))
zx, zy = S["zx"], S["zy"]
ev = eval_sites(t, zx, zy, p0)
out["profit"]["eval"] = dict(zones=int(len(ev)), vehicles=int(ev.vehicles.sum()), rides_day=float(ev.rides_day.sum()), profit_month=float(ev.profit_month.sum()),
    capex=float(ev.capex.sum()), mean_rides_veh_day=float(ev.rides_day.sum()/ev.vehicles.sum()), zones_profitable=int((ev.profit_month > 0).sum()))
print(out["profit"])
# ---------- budget sweep (coverage) + baselines at same budget
Fv = econ.vehicle_fixed_month(p0); cz = p0["hub_capex"] + 2 * p0["capex"]; cpr = p0["capex"] / p0["umax"]
def greedy_pairs(t, budget):
    """Baseline: top X by throughput, each with its single best Y, until budget (capex) exhausted."""
    order = cl.index[xs] if False else None
    best = t.sort_values("rides", ascending=False).drop_duplicates("xi")
    thr = pd.Series(cl.alight_day.values[[xs[i] for i in best.xi]], index=best.index).sort_values(ascending=False)
    spent = 0; zx_ = np.zeros(len(xs), bool); zy_ = np.zeros(len(ys), bool)
    for idx in thr.index:
        r = best.loc[idx]; add = (0 if zx_[int(r.xi)] else cz) + (0 if zy_[int(r.yi)] else cz) + r.rides * cpr
        if spent + add > budget: continue
        spent += add; zx_[int(r.xi)] = True; zy_[int(r.yi)] = True
    return zx_, zy_
def rides_of(zx_, zy_): s = t[zx_[t.xi.values] & zy_[t.yi.values]]; return float(s.rides.sum())
for B in [2e6, 5e6, 10e6, 20e6, 40e6]:
    sol = siting.solve(t.xi.values, t.yi.values, t.rides.values, len(xs), len(ys), 0, 0, 0, mode="budget", budget=B, capex_zone=(cz, cz), capex_per_ride=cpr, tl=60)
    gzx, gzy = greedy_pairs(t, B)
    rng = np.random.default_rng(0); rr = []
    for _ in range(20):
        rzx = np.zeros(len(xs), bool); rzy = np.zeros(len(ys), bool); spent = 0
        for i in rng.permutation(len(t)):
            r = t.iloc[i]; add = (0 if rzx[int(r.xi)] else cz) + (0 if rzy[int(r.yi)] else cz) + r.rides * cpr
            if spent + add <= B: spent += add; rzx[int(r.xi)] = True; rzy[int(r.yi)] = True
        rr.append(rides_of(rzx, rzy))
    out["budget"].append(dict(budget=B, milp_rides=sol["obj"], gap=sol["gap"], time_s=sol["time"], greedy_top_x_rides=rides_of(gzx, gzy), random_rides=float(np.mean(rr)),
                              n_x=int(sol["zx"].sum()), n_y=int(sol["zy"].sum())))
    print(out["budget"][-1], flush=True)
# ---------- rebalancing (min-cost flow among open zones, net imbalance AM tidal) for the base profit solution
s = t[zx[t.xi.values] & zy[t.yi.values]]
ret = cl.ret.values[s.x.values]; r_out = s.rides.values / (1 + ret)
G = nx.DiGraph(); net_acc = {}
for xi, yi, ro, rt_, d in zip(s.xi.values, s.yi.values, r_out, r_out * ret, s.dn.values):
    # during AM peak (assume 60% of departures are X->Y tidal), vehicles accumulate at Y; PM reverse. Daily net transfer ~ 0.2*(r_out+r_back) per pair to be restored by vans
    imb = max(0.0, 0.6 * ro - 0.4 * rt_) if True else 0
    net_acc[("Y", yi)] = net_acc.get(("Y", yi), 0) + imb; net_acc[("X", xi)] = net_acc.get(("X", xi), 0) - imb
xyz = {("X", i): (cl.x.values[xs[i]], cl.y.values[xs[i]]) for i in range(len(xs))}
ysc_xy = t.groupby("yi").apply(lambda g: pd.Series(dict(x=np.average(g.cx, weights=g.rides), y=np.average(g.cy, weights=g.rides))))
for i, rw in ysc_xy.iterrows(): xyz[("Y", i)] = (rw.x, rw.y)
nodes = {k: v for k, v in net_acc.items() if abs(v) > 0.5}
sup = {k: v for k, v in nodes.items() if v > 0}; dem = {k: -v for k, v in nodes.items() if v < 0}
tot = min(sum(sup.values()), sum(dem.values()))
if tot > 0:
    H = nx.DiGraph()
    ss = sum(sup.values()); dd = sum(dem.values())
    for k, v in sup.items(): H.add_node(k, demand=-int(round(v * tot / ss)))
    for k, v in dem.items(): H.add_node(k, demand=int(round(v * tot / dd)))
    diff = sum(d["demand"] for _, d in H.nodes(data=True))
    if diff != 0: k0 = next(iter(dem)); H.nodes[k0]["demand"] -= diff
    for a in sup:
        for b in dem:
            dist = np.hypot(xyz[a][0] - xyz[b][0], xyz[a][1] - xyz[b][1]) * 1.32
            H.add_edge(a, b, weight=int(dist), capacity=10**6)
    flow = nx.min_cost_flow(H); veh_m = sum(f * H[a][b]["weight"] for a, d in flow.items() for b, f in d.items()); veh_moved = sum(f for a, d in flow.items() for b, f in d.items())
    van_trips = veh_moved / p0["van_cap"]; van_km = 2 * veh_m / 1000 / p0["van_cap"]
    out["rebalancing"] = dict(vehicles_moved_day=float(veh_moved), vehicle_km_moved=float(veh_m/1000), van_km_day=float(van_km), van_cost_month=float(van_km * p0["van_km_cost"] * 30))
    print(out["rebalancing"])
# ---------- ablations: demand without OD calibration
def abl(name, beta, attr):
    F = demand.flows(beta, attr=attr); Pa = demand.pairs(F)
    Pa2 = Pa.rename(columns={"flow": "f2"}); Pa2["cx"] = Pa2.lon_cell; Pa2["cy"] = Pa2.lat_cell
    ta, xa, ya = build(Pa2); na, zf = mk_costs(ta, p0)
    Sa = siting.solve(ta.xi.values, ta.yi.values, ta.rides.values, len(xa), len(ya), zf, zf, na, mode="profit", tl=60)
    sel = {xa[i] for i in np.where(Sa["zx"])[0]} if Sa["zx"] is not None else set()
    sel0 = {xs[i] for i in np.where(zx)[0]}
    e = eval_sites(ta, Sa["zx"], Sa["zy"], p0)
    return dict(beta=beta, attr=attr, band_flow_total=float(Pa2.f2.sum()), n_x=len(sel), jaccard_x_vs_base=len(sel & sel0) / max(1, len(sel | sel0)), rides_day=float(e.rides_day.sum()),
                profit_month=float(e.profit_month.sum()), zones=int(len(e)))
b0 = val["beta0"]
for name, beta, attr in [("no_calibration_uniform_beta0.5", 0.5, "uniform"), ("no_calibration_poi_weights_beta0.5", 0.5, "tidal"), ("pop_only_calibrated_beta", b0, "pop_only"), ("calibrated_mix", b0, "cal")]:
    out["ablation"][name] = abl(name, beta, attr); print(name, out["ablation"][name], flush=True)
# ---------- save base selection for downstream
ev["name"] = [cl.name.values[xs[i]] if k == "X" else "" for k, i in zip(ev.kind, ev.idx)]
ev.to_csv(OUT/"zones_base.csv", index=False)
t.to_parquet(PROC/"pairs_selected_input.parquet"); 
np.save(PROC/"sel_zx.npy", zx); np.save(PROC/"sel_zy.npy", zy); json.dump(dict(xs=[int(v) for v in xs], ys=[int(v) for v in ys]), open(PROC/"sel_index.json", "w"))
json.dump(out, open(OUT/"optimization.json", "w"), indent=1, default=float)
