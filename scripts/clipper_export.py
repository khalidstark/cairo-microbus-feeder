"""Export the CLIPPER siting instance (all candidate interchanges that generate rides) for the web solver and the MILP benchmark.
Columns: x_m,y_m (UTM 36N metres), band (in-band onward flow/day), km (mean ride km), ret (return-flow factor), lon, lat, name, alight."""
import json, numpy as np, pandas as pd
from common import *
cl = pd.read_parquet(PROC/"clusters.parquet"); Z = pd.read_csv(OUT/"hub_zones.csv")
Z = Z.sort_values("x").reset_index(drop=True)
ret = Z.rides_day / (Z.band_flow * 0.05) - 1                      # base capture 5%, fare x1.0 -> rides = band*capture*(1+ret)
rows = []
for r, rt in zip(Z.itertuples(), ret):
    c = cl.iloc[int(r.x)]
    rows.append(dict(id=int(r.x), x=round(float(c.x), 1), y=round(float(c.y), 1), band=round(float(r.band_flow), 3), km=round(float(r.ride_km), 3), ret=round(float(rt), 4),
                     lon=round(float(r.lon), 5), lat=round(float(r.lat), 5), name=str(r.name), alight=round(float(r.alight_day))))
json.dump(rows, open(WEB/"candidates.json", "w"), separators=(",", ":"))
print(len(rows), "candidates; ret range", ret.min(), ret.max())
