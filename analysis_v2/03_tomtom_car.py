"""TomTom car (traffic, departAt Monday 2026-12-07) times for a random sample of real survey O-D pairs; fits car speed model vs straight km.
Calls cached in data/raw/tomtom_cache via scripts/tomtom.py. Key never printed."""
import sys, numpy as np, pandas as pd, json
sys.path.insert(0, "analysis_v2"); sys.path.insert(0, "scripts")
from trips import load
import tomtom
df = load(); df = df[df.core & (df.km > 0.8) & (df.km < 20)].reset_index(drop=True)
rng = np.random.default_rng(1); idx = rng.choice(len(df), 450, replace=False); rows = []
for i in idx:
    t = df.iloc[i]; h = t.hour if t.hour == t.hour else 9
    dep = "2026-12-07T08:00:00" if h < 11 else "2026-12-07T17:30:00" if h >= 15 else "2026-12-07T13:00:00"
    o = (round(t.olat, 4), round(t.olon, 4)); d = (round(t.dlat, 4), round(t.dlon, 4))
    r = tomtom.route(o, d, depart=dep, travel_mode="car")
    if "error" in r: continue
    rows.append(dict(km=t.km, dep=dep[11:16], len_m=r["length_m"], time_s=r["time_s"], free_s=r["no_traffic_s"]))
R = pd.DataFrame(rows); R.to_csv("analysis_v2/out/tomtom_car_sample.csv", index=False)
R["circ"] = R.len_m / 1000 / R.km; R["kmh"] = R.len_m / 1000 / (R.time_s / 3600)
print(len(R), R[["circ", "kmh"]].describe()); print(R.groupby("dep")[["kmh", "circ"]].median())
