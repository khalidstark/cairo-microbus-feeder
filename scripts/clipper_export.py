"""Export the CLIPPER siting instance (all candidate interchanges that generate rides) for the web solver and the MILP benchmark.
Columns: x_m,y_m (UTM 36N metres), r8 (feeder rides/day in the revealed-behaviour demand model at the ASSUMED share won w = 8%;
analysis_v2/out/hub_zones_v2_revealed.csv, the same numbers as the Explore tab), band (in-band onward flow/day, gravity model, for reference),
km (mean ride km), lon, lat, name, alight. The solvers scale rides linearly in w: rides = r8 * w / 0.08 * fare^-elasticity."""
import json, numpy as np, pandas as pd
from common import *
cl = pd.read_parquet(PROC/"clusters.parquet"); Z = pd.read_csv(OUT/"hub_zones.csv")
Z = Z.sort_values("x").reset_index(drop=True)
V2 = pd.read_csv(ROOT/"analysis_v2/out/hub_zones_v2_revealed.csv").set_index("x").rides_day
rows = []
for r in Z.itertuples():
    c = cl.iloc[int(r.x)]
    rows.append(dict(id=int(r.x), x=round(float(c.x), 1), y=round(float(c.y), 1), r8=round(float(V2.loc[int(r.x)]), 4), band=round(float(r.band_flow), 3), km=round(float(r.ride_km), 3),
                     lon=round(float(r.lon), 5), lat=round(float(r.lat), 5), name=str(r.name), alight=round(float(r.alight_day))))
json.dump(rows, open(WEB/"candidates.json", "w"), separators=(",", ":"))
print(len(rows), "candidates; rides/day at w=8%:", round(sum(a["r8"] for a in rows), 1))
