"""KIGALI-STYLE trip-level counterfactual on Cairo (APP_183 method). For every real TfC OD survey trip (core, 0.3-40 km):
  (1) transit alternative with the sibling RAPTOR: access walk, transfers, walk total, time (expected wait inside), fare; K=1 nearest stop vs K=3 candidate stops
  (2) 'today' alternative = best of (pure walk, transit + walk egress from ANY reached stop)
  (3) e-bike feeder alternative = transit to a hub stop then e-bike egress (hub sets: profitable 51 / top 200 / all 994 candidates; K candidate hubs)
Output analysis_v2/out/cf_trips.parquet.  Run from repo root."""
import sys, time, numpy as np, pandas as pd
sys.path.insert(0, "analysis_v2"); sys.path.insert(0, "scripts")
from trips import load
from raptor_lib import load_net
from common import PROC, OUT
CIRC = 1.32; WALK = 1.25; EBIKE_KMH = 15.0; EBIKE_OVH = 120.0   # s: walk to bike + unlock (ASSUMED)
r, net = load_net(); INF = 1e11
kx = net.kx * 1000; ky = 110.57 * 1000
cl = pd.read_parquet(PROC/"clusters.parquet"); Z = pd.read_csv(OUT/"hub_zones.csv").sort_values("profit_month", ascending=False)
cxy = np.c_[cl.lon.values * kx, cl.lat.values * ky]
from scipy.spatial import cKDTree
tc = cKDTree(cxy)
def hubstops(xs):
    idx = np.array(sorted(set(xs))); t = cKDTree(cxy[idx]); d, _ = t.query(net.xy); return d < 200
HUB = {"H51": hubstops(Z[Z.profit_month > 0].x), "H200": hubstops(Z.head(200).x), "HALL": hubstops(Z.x)}
print({k: int(v.sum()) for k, v in HUB.items()}, "hub stops")
def tod(h): return (8 if h < 11 else 17.5 if h >= 15 else 13) * 3600
df = load(); df = df[df.core & (df.km > 0.3) & (df.km < 40)].reset_index(drop=True)
rows = []; t0 = time.time()
for n, t in enumerate(df.itertuples()):
    T0 = tod(t.hour if t.hour == t.hour else 9); o = (t.olat, t.olon); d = (t.dlat, t.dlon)
    dxy = np.array([t.dlon * kx, t.dlat * ky]); de = np.hypot(*(net.xy - dxy).T)           # euclid from every stop to destination
    netd = de * CIRC; row = dict(i=n)
    oa_all = sorted(net.access(*o), key=lambda a: a[1]); da_all = sorted(net.access(*d), key=lambda a: a[1])
    walk_only = t.km * 1000 * CIRC / WALK; row["t_walk"] = walk_only / 60
    for K in (1, 3):
        oa, da = oa_all[:K], da_all[:K]
        if not oa or not da: row[f"tr{K}_ok"] = False; continue
        tau, par = net.run(oa, T0)
        js = [net.journey(tau, par, k, da, T0) for k in range(0, 5)]
        js = [j for j in js if j and any(l["type"] == "ride" for l in j["legs"])]
        if not js: row[f"tr{K}_ok"] = False; continue
        j = min(js, key=lambda j: (j["k"], j["arrive"]))             # transfer-first (p=0), as in the paper
        rides = sum(l["type"] == "ride" for l in j["legs"]); wd = dict(da)[j["dest_stop"]]
        walk = sum(l["sec"] for l in j["legs"] if l["type"] == "walk") + wd
        row.update({f"tr{K}_ok": True, f"tr{K}_min": (j["arrive"] - T0) / 60, f"tr{K}_rides": rides, f"tr{K}_walk_m": walk * WALK, f"tr{K}_fare": j["fare"],
                    f"tr{K}_access_m": oa[0][1] * WALK})
        if K == 3: TAU, PAR, OA = tau, par, oa
    if "tr3_min" not in row: rows.append(row); continue
    # best arrival at every stop (any number of boardings)
    best = TAU[-1]; reach = best < INF
    # today: walk egress from any reached stop (>=1 ride) vs walk the whole way
    ew = np.where(reach, best + netd / WALK, np.inf); sw = int(np.argmin(ew))
    row["today_min"] = min(walk_only, (ew[sw] - T0)) / 60 if np.isfinite(ew[sw]) else walk_only / 60
    row["today_is_walk"] = walk_only <= (ew[sw] - T0)
    # e-bike: from hub stops with e-bike egress 0.3-4 km; K candidate hubs nearest to the destination
    eb = best + EBIKE_OVH + netd / (EBIKE_KMH / 3.6)
    for hs, mask in HUB.items():
        ok = reach & mask & (de > 300) & (de < 4000)
        cand = np.where(ok)[0]
        cand = cand[np.argsort(de[cand])]
        for Kc in (1, 3, 99):
            c = cand[:Kc]
            if len(c) == 0: row[f"eb_{hs}_{Kc}_min"] = np.nan; continue
            s = c[np.argmin(eb[c])]; row[f"eb_{hs}_{Kc}_min"] = (eb[s] - T0) / 60
            if Kc == 99:
                kk = next(k for k in range(5) if TAU[k][s] <= TAU[-1][s] + 1e-6)
                jj = net.journey(TAU, PAR, kk, [(int(s), 0.0)], T0)
                row[f"eb_{hs}_fare"] = jj["fare"] if jj else np.nan; row[f"eb_{hs}_km"] = netd[s] / 1000
                row[f"eb_{hs}_rides"] = sum(l["type"] == "ride" for l in jj["legs"]) if jj else np.nan
    # fare of the 'today' transit path
    kk = next(k for k in range(5) if TAU[k][sw] <= TAU[-1][sw] + 1e-6); jj = net.journey(TAU, PAR, kk, [(sw, 0.0)], T0)
    row["today_fare"] = 0.0 if row["today_is_walk"] else (jj["fare"] if jj else np.nan)
    rows.append(row)
    if n % 1000 == 0: print(n, len(df), time.time() - t0, flush=True)
R = pd.DataFrame(rows).set_index("i"); D = df.join(R).drop(columns=["chain"])
(import_ := __import__("pathlib")).Path("analysis_v2/out").mkdir(exist_ok=True)
D.to_parquet("analysis_v2/out/cf_trips.parquet"); print(D.describe().T.to_string())
