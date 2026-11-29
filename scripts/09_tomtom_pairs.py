"""TomTom car (peak / off-peak, with traffic) and pedestrian times for the top selected X-Y pairs; compare modes.
Quota: ~3 calls per pair, <= 60 pairs; all cached; key never printed."""
import json, numpy as np, pandas as pd, geopandas as gpd
import tomtom
from common import *
cl = pd.read_parquet(PROC/"clusters.parquet"); PT = pd.read_parquet(PROC/"pairs_beta_grid.parquet"); Z = pd.read_csv(OUT/"hub_zones.csv")
topx = Z.sort_values("rides_day", ascending=False).head(14).x.values
s = PT[PT.x.isin(topx)].sort_values("f2", ascending=False).groupby("x").head(3).copy()
s["rides"] = s.f2 * 0.05; s["xi"] = s.x
tr = gpd.GeoSeries(gpd.points_from_xy(s.cx, s.cy), crs=32636).to_crs(4326)
rows = []
for (_, r), (lon, lat) in zip(s.iterrows(), zip(tr.x, tr.y)):
    c = cl.iloc[int(r.x)]; o = (c.lat, c.lon); d = (lat, lon)
    pk = tomtom.route(o, d, depart="2026-11-30T08:00:00+02:00"); op = tomtom.route(o, d, depart="2026-11-30T14:00:00+02:00"); wk = tomtom.route(o, d, depart="2026-11-30T08:00:00+02:00", travel_mode="pedestrian")
    if "error" in pk or "error" in wk: continue
    rows.append(dict(x=int(r.x), x_name=c["name"], y_lat=lat, y_lon=lon, rides=r.rides, euclid_dn_km=r.dn/1000, car_km=pk["length_m"]/1000, car_peak_s=pk["time_s"], car_nofree_s=pk.get("no_traffic_s"),
                     car_off_s=op.get("time_s") if "error" not in op else None, walk_km=wk["length_m"]/1000, walk_s=wk["time_s"]))
df = pd.DataFrame(rows); df.to_csv(OUT/"tomtom_pairs.csv", index=False); print(df.describe().T[["count","mean","min","max"]])
