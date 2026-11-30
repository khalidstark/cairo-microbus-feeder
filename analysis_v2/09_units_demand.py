"""Re-run the gravity demand with the shared functional population units + hourly demand (/Users/khalid/projects/_shared_data/population).
Cell attraction: unit hourly 'attr' (AM 7-10, mid 10-16, PM 16-20) distributed to 250 m cells by existing cell weights (WorldPop pop for pop, POI/jobs score otherwise)."""
import sys, json, numpy as np, pandas as pd, geopandas as gpd
sys.path.insert(0, "scripts"); sys.path.insert(0, "/Users/khalid/projects/_shared_data/population")
import pop_api as pa, gravity, demand
from common import *
cl, gr, i, j, d, direct = gravity.load()
pts = gpd.GeoDataFrame(gr[["x", "y"]].copy(), geometry=gpd.points_from_xy(gr.x, gr.y), crs=32636)
uid = pa.assign_units(pts).values; gr = gr.copy(); gr["uid"] = uid
print("cells in a unit:", (uid >= 0).mean())
w0 = gr["pop"].values + 1e-6
def distribute(unit_series):
    u = pd.Series(unit_series); tot = pd.Series(w0).groupby(uid).transform("sum").values
    val = np.where(uid >= 0, u.reindex(uid).fillna(0).values * w0 / np.maximum(tot, 1e-9), 0.0); return val
vecs = {}
for per, hr in (("am", range(7, 10)), ("mid", range(10, 16)), ("pm", range(16, 20))):
    pr = pa.production_attraction(hr); vecs[per] = distribute(pr["attr"].astype(float)) + 1e-9
u = pa.load_units(); gr["pop_units"] = distribute(u.set_index("unit_id").pop_est)
print("pop total units vs worldpop in covered cells:", gr.pop_units.sum(), gr["pop"].sum())
beta0 = json.load(open(OUT/"flow_validation.json"))["beta0"]; MULT = json.load(open(OUT/"flow_validation.json"))["mult"]
Op = demand.period_O(cl); circ = demand.CIRC; dn = d * circ; inb = (dn >= 1500) & (dn <= 3000) & ~direct
rows = {}; kms = None
for k, m in enumerate(MULT):
    Tall = np.zeros(len(i))
    for p, O in Op.items():
        t, _ = gravity.fit_flows(beta0 * m, "exp", Dattr=vecs.get(p, vecs["mid"]), O=O); Tall += t
    band = np.bincount(j[inb], weights=Tall[inb], minlength=len(cl)); rows[f"f{k}"] = band
    if m == 1.0: kms = np.bincount(j[inb], weights=Tall[inb] * dn[inb] / 1000, minlength=len(cl)) / np.maximum(band, 1e-9); print("mult 1: band share", band.sum() / cl.alight_day.sum(), flush=True)
R = pd.DataFrame(rows); R["x"] = np.arange(len(cl)); R["km"] = kms; R.to_parquet("analysis_v2/out/band_units.parquet"); print(R.describe().T[["mean", "max"]])
