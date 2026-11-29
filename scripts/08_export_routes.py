"""Simplified microbus/bus route geometries for the web map."""
import pandas as pd, geopandas as gpd, json
from shapely.geometry import LineString
from common import *
G = RAW/"gtfs"
sh = pd.read_csv(G/"shapes.txt").sort_values(["shape_id","shape_pt_sequence"]); tr = pd.read_csv(G/"trips.txt"); rt = pd.read_csv(G/"routes.txt")
first = tr.drop_duplicates("route_id").set_index("route_id").shape_id
lines = {s: LineString(g[["shape_pt_lon","shape_pt_lat"]].values) for s, g in sh.groupby("shape_id") if len(g) > 1}
feats = []
for _, r in rt.iterrows():
    s = first.get(r.route_id)
    if s not in lines: continue
    ls = gpd.GeoSeries([lines[s]], crs=4326).to_crs(32636).simplify(25).to_crs(4326).iloc[0]
    kind = "metro" if r.route_type == 1 else ("microbus" if r.agency_id in ("P_O_14","P_B_8","COOP") else "bus")
    feats.append(dict(type="Feature", properties=dict(id=r.route_id, name=str(r.route_long_name)[:60], kind=kind), geometry=dict(type="LineString", coordinates=[[round(x,5), round(y,5)] for x, y in ls.coords])))
json.dump(dict(type="FeatureCollection", features=feats), open(WEB/"routes.geojson","w"), separators=(",",":"))
import os; print(len(feats), os.path.getsize(WEB/"routes.geojson")/1e6, "MB")
