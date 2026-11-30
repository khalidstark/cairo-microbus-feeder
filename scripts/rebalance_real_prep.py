"""Preprocess one month of public Citi Bike NYC trips into a region-level hourly OD instance (rl_rebalance/realdata/instance.npz).
Usage: python3 -I scripts/rebalance_real_prep.py <path/to/202401-citibike-tripdata.zip>
Streams the CSVs straight out of the zip (nothing is extracted or executed). Real: trip start time, origin/destination station, coordinates,
duration. Everything else (capacity, fleet, vans, costs) is assumed in rebalance_real_run.py."""
import sys, zipfile, io, json
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "rl_rebalance/realdata"
BOX = dict(lat=(40.70, 40.80), lon=(-74.02, -73.94))     # lower/mid Manhattan
NREG = 50
zpath = sys.argv[1]
cols = ["started_at", "ended_at", "start_station_id", "end_station_id", "start_lat", "start_lng", "end_lat", "end_lng", "start_station_name"]
parts, tot = [], 0
z = zipfile.ZipFile(zpath)
for info in z.infolist():
    if not info.filename.endswith(".csv") or info.filename.startswith("__MACOSX"):
        continue
    with z.open(info) as f:
        for ch in pd.read_csv(f, usecols=cols, dtype=str, chunksize=500_000):
            tot += len(ch)
            ch = ch.dropna(subset=["start_station_id", "end_station_id", "start_lat", "end_lat"])
            for c in ("start_lat", "start_lng", "end_lat", "end_lng"):
                ch[c] = ch[c].astype(float)
            m = ch.start_lat.between(*BOX["lat"]) & ch.end_lat.between(*BOX["lat"]) & ch.start_lng.between(*BOX["lon"]) & ch.end_lng.between(*BOX["lon"])
            parts.append(ch[m])
df = pd.concat(parts, ignore_index=True)
st = pd.to_datetime(df.started_at); en = pd.to_datetime(df.ended_at)
df["day"] = (st.dt.normalize() - pd.Timestamp("2024-01-01")).dt.days
df["hour"] = st.dt.hour
df["dur_min"] = (en - st).dt.total_seconds() / 60
df = df[(df.day >= 0) & (df.day < 31) & (df.dur_min > 0) & (df.dur_min < 180)].copy()
print("raw rows", tot, "kept (both ends in box, with stations)", len(df))
# station table
s_all = pd.concat([df[["start_station_id", "start_lat", "start_lng", "start_station_name"]].set_axis(["id", "lat", "lon", "name"], axis=1),
                   df[["end_station_id", "end_lat", "end_lng"]].assign(name=None).set_axis(["id", "lat", "lon", "name"], axis=1)])
stn = s_all.groupby("id").agg(lat=("lat", "median"), lon=("lon", "median"), n=("lat", "size"), name=("name", lambda x: x.dropna().iloc[0] if x.notna().any() else "")).reset_index()
stn = stn[stn.n >= 30].reset_index(drop=True)
df = df[df.start_station_id.isin(stn.id) & df.end_station_id.isin(stn.id)]
print("stations", len(stn), "trips", len(df))
# weighted k-means of stations into regions (weights = trip activity), deterministic
P = np.c_[(stn.lon.values - stn.lon.mean()) * np.cos(np.radians(40.75)), stn.lat.values - stn.lat.mean()] * 111.0   # km
w = stn.n.values.astype(float)
rg = np.random.default_rng(0)
C = P[rg.choice(len(P), NREG, replace=False, p=w / w.sum())]
for _ in range(100):
    lab = ((P[:, None] - C[None]) ** 2).sum(-1).argmin(1)
    for j in range(NREG):
        if (lab == j).any():
            C[j] = np.average(P[lab == j], axis=0, weights=w[lab == j])
reg_of = dict(zip(stn.id, lab))
# region centroids (activity-weighted, lon/lat) and names (busiest station)
rlon = np.array([np.average(stn.lon[lab == j], weights=w[lab == j]) for j in range(NREG)])
rlat = np.array([np.average(stn.lat[lab == j], weights=w[lab == j]) for j in range(NREG)])
rname = [stn.name[lab == j].values[np.argmax(w[lab == j])] for j in range(NREG)]
nst = np.bincount(lab, minlength=NREG)
o = df.start_station_id.map(reg_of).values.astype(int); d = df.end_station_id.map(reg_of).values.astype(int)
cnt = np.zeros((31, 24, NREG, NREG), np.int32)
np.add.at(cnt, (df.day.values, df.hour.values, o, d), 1)
# median real trip duration (min) per region pair, fallback NaN
dur = np.full((NREG, NREG), np.nan)
g = pd.DataFrame(dict(o=o, d=d, t=df.dur_min.values)).groupby(["o", "d"]).t.agg(["median", "size"])
for (i, j), r in g.iterrows():
    if r["size"] >= 5:
        dur[i, j] = r["median"]
OUT.mkdir(exist_ok=True)
np.savez_compressed(OUT / "instance.npz", counts=cnt, lon=rlon, lat=rlat, names=np.array(rname, dtype="U80"), n_stations=nst, dur=dur,
                    meta=json.dumps(dict(source="Citi Bike NYC 2024-01 (https://s3.amazonaws.com/tripdata/202401-citibike-tripdata.zip)", box=BOX,
                                         raw_rows=int(tot), kept_rows=int(len(df)), n_stations=int(len(stn)), n_regions=NREG)))
print("per-day trips", cnt.sum((1, 2, 3)).tolist())
print("stations per region", nst.tolist())
