"""Interchange (X-node) identification from the TfC GTFS.
Throughput proxy (ASSUMPTIONS, all flagged and swept in the Monte-Carlo):
  vehicles/h per route-direction = 3600/headway for each service window (frequencies.txt)
  pax per vehicle run = capacity x load_factor x turnover
  alighting distributed over the route's stops with the uniform-OD formula (boarders spread evenly, each alights
  uniformly at a later stop), so terminals/late stops get larger shares.
"""
import pandas as pd, numpy as np, geopandas as gpd, json
from sklearn.cluster import DBSCAN
from common import *
G = RAW / "gtfs"
CAP = {"P_O_14": 14, "P_B_8": 8, "COOP": 29, "CTA": 60, "CTA_M": 25, "MM": 60}   # seats (+standing for CTA/MM); assumption
LF, TURN = 0.70, 2.0
stops = pd.read_csv(G/"stops.txt"); st = pd.read_csv(G/"stop_times.txt"); tr = pd.read_csv(G/"trips.txt"); fr = pd.read_csv(G/"frequencies.txt"); rt = pd.read_csv(G/"routes.txt")
rt["agency"] = rt.agency_id
metro_routes = set(rt[rt.route_type == 1].route_id)
g = gpd.GeoDataFrame(stops, geometry=gpd.points_from_xy(stops.stop_lon, stops.stop_lat), crs=4326).to_crs(32636)
is_metro_stop = set(st.merge(tr[["trip_id","route_id"]]).query("route_id in @metro_routes").stop_id)
g["metro"] = g.stop_id.isin(is_metro_stop)
xy = np.c_[g.geometry.x, g.geometry.y]
g["cl"] = DBSCAN(eps=150, min_samples=1).fit_predict(xy)   # 150 m stop clusters (same as sibling)
# route-direction patterns
tr["win"] = tr.trip_id.str.extract(r"\((\d\d-\d\d-\d\d)\)")[0]
tr = tr.merge(rt[["route_id","agency"]])
st = st.merge(tr[["trip_id","route_id","direction_id","agency"]])
fr["h0"] = fr.start_time.str[:2].astype(int); fr["h1"] = fr.end_time.str[:2].astype(int)
fr = fr.merge(tr[["trip_id","route_id","direction_id"]])
rows = []; patterns = {}
for (rid, d), ft in fr.groupby(["route_id","direction_id"]):
    tids = ft.trip_id.unique()
    sub = st[st.trip_id.isin(tids)]
    best = sub.groupby("trip_id").size().idxmax()
    seq = sub[sub.trip_id == best].sort_values("stop_sequence").stop_id.tolist()
    patterns[(rid, d)] = seq
    # vehicles per day and per hour
    vph = np.zeros(24)
    for _, r in ft.iterrows():
        for h in range(r.h0, min(r.h1, 24)): vph[h] += 3600 / r.headway_secs
    rows.append((rid, d, seq, vph))
ag = dict(zip(rt.route_id, rt.agency))
stop_cl = dict(zip(g.stop_id, g.cl))
rec = []   # per (route, dir, stop): alight share
HR = {}   # cluster -> hourly alighting (road routes)
for rid, d, seq, vph in rows:
    n = len(seq)
    if n < 2: continue
    b = np.zeros(n); b[:-1] = 1 / (n - 1)
    a = np.zeros(n)
    for i in range(n - 1):
        a[i+1:] += b[i] / (n - 1 - i)
    cap = CAP.get(ag[rid])
    metro = rid in metro_routes
    if not metro and cap:
        for k, s_ in enumerate(seq):
            HR.setdefault(stop_cl[s_], np.zeros(24))
            HR[stop_cl[s_]] += a[k] * cap * LF * TURN * vph
    for k, s in enumerate(seq):
        rec.append((rid, d, s, stop_cl[s], k, a[k], b[k], metro, ag[rid], cap, vph.sum(), vph[7:10].sum()/3, vph[12:15].sum()/3, vph[17:20].sum()/3))
R = pd.DataFrame(rec, columns="route dir stop cl k alight_share board_share metro agency cap veh_day veh_am veh_mid veh_pm".split())
R.to_parquet(PROC / "route_stop_alight.parquet")
rd = R[~R.metro].copy()
rd["pax_day"] = rd.alight_share * rd.cap * LF * TURN * rd.veh_day
rd["pax_am"] = rd.alight_share * rd.cap * LF * TURN * rd.veh_am
rd["pax_mid"] = rd.alight_share * rd.cap * LF * TURN * rd.veh_mid
rd["pax_pm"] = rd.alight_share * rd.cap * LF * TURN * rd.veh_pm
rd["board_day"] = rd.board_share * rd.cap * LF * TURN * rd.veh_day
cl = rd.groupby("cl").agg(alight_day=("pax_day","sum"), alight_am=("pax_am","sum"), alight_mid=("pax_mid","sum"), alight_pm=("pax_pm","sum"),
        board_day=("board_day","sum"), n_routes=("route","nunique"), veh_day=("veh_day","sum"),
        micro_routes=("agency", lambda s: 0)).reset_index()
micro = rd[rd.agency.isin(["P_O_14","P_B_8","COOP"])].groupby("cl").route.nunique().rename("n_micro_routes")
cl = cl.merge(micro, on="cl", how="left").fillna({"n_micro_routes":0}).drop(columns="micro_routes")
micro_alight = rd[rd.agency.isin(["P_O_14","P_B_8","COOP"])].groupby("cl").pax_day.sum().rename("alight_micro_day")
cl = cl.merge(micro_alight, on="cl", how="left").fillna({"alight_micro_day":0})
# terminal-ness: share of alighting from routes where this cluster is the last stop
last = rd[rd.alight_share.eq(rd.groupby(["route","dir"]).alight_share.transform("max"))]
cl = cl.merge(last.groupby("cl").route.nunique().rename("n_terminating").reset_index(), on="cl", how="left").fillna({"n_terminating":0})
cent = g.groupby("cl").agg(x=("geometry", lambda s: s.x.mean()), y=("geometry", lambda s: s.y.mean()), name=("stop_name","first"), metro=("metro","max"), n_stops=("stop_id","count")).reset_index()
cl = cl.merge(cent, on="cl")
pts = gpd.GeoSeries(gpd.points_from_xy(cl.x, cl.y), crs=32636).to_crs(4326)
cl["lon"], cl["lat"] = pts.x, pts.y
mx = g[g.metro]
from scipy.spatial import cKDTree
if len(mx):
    d, _ = cKDTree(np.c_[mx.geometry.x, mx.geometry.y]).query(np.c_[cl.x, cl.y]); cl["metro_dist_m"] = d
cl = cl.sort_values("alight_day", ascending=False).reset_index(drop=True)
cl["rank"] = cl.index + 1
hr = pd.DataFrame({c: v for c, v in HR.items()}).T; hr.columns = [f"h{h:02d}" for h in range(24)]; hr.index.name = "cl"
cl = cl.merge(hr.reset_index(), on="cl", how="left")
cl.to_parquet(PROC / "clusters.parquet")
cl.head(300).to_csv(PROC / "interchange_ranking_top300.csv", index=False)
meta = dict(load_factor=LF, turnover=TURN, capacity=CAP, n_clusters=int(len(cl)), n_routes_road=int(rd.route.nunique()), total_alight_day=float(cl.alight_day.sum()),
            top50_share=float(cl.alight_day.head(50).sum()/cl.alight_day.sum()))
json.dump(meta, open(OUT/"interchanges_meta.json","w"), indent=1); print(meta)
print(cl[["rank","name","alight_day","n_routes","n_micro_routes","n_terminating","metro_dist_m"]].head(25).to_string())
