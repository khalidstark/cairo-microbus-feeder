"""Run the calibrated gravity model on a beta grid; store X x Y-supercell band flows + validation of trip-length distribution."""
import json, numpy as np, pandas as pd, sys
import demand
from common import *
cal = json.load(open(OUT/"od_calibration.json")); b0 = cal["mix"]["beta"]
MULT = [0.5, 0.75, 1.0, 1.5, 2.5, 4.0]
res = {"beta0": b0, "mult": MULT, "validation": {}}
cl = pd.read_parquet(PROC/"clusters.parquet")
tabs = []
for k, m in enumerate(MULT):
    F = demand.flows(b0 * m, attr="cal")
    T, dn, direct = F["T"], F["dn"], F["direct"]; tot = T.sum()
    inband_all = (dn >= 1500) & (dn <= 3000); eu = (F['d'] >= 1500) & (F['d'] <= 3000)
    res["validation"][str(m)] = dict(beta=b0*m, share_band_all=float(T[inband_all].sum()/tot), share_euclid_1p5_3_all=float(T[eu].sum()/tot), row_sum_check=None, share_band_notdirect=float(T[F["inband"]].sum()/tot),
        mean_euclid_km=float((T*F["d"]).sum()/tot/1000), share_direct=float(T[direct].sum()/tot))
    P = demand.pairs(F); P["k"] = k; tabs.append(P); print(m, res["validation"][str(m)], len(P), flush=True)
    if m == 1.0:   # trip length histogram for validation vs survey
        bands = [0, 1500, 3000, 5000, 8000, 12000, 20000, 1e9]
        h = pd.cut(pd.Series(F["dn"]), bands, labels=False); w = pd.Series(T).groupby(h).sum() / tot
        res["model_length_bands_net"] = {str(bands[i]): float(w.get(i, 0)) for i in range(len(bands)-1)}
        ab = demand.attr_vectors(F["gr"], "cal")
        # band flows when 'uniform' and 'pop_only' attraction (ablation material) at the same beta
        res["x_band_total"] = None
allp = pd.concat(tabs)
W_ = allp.pivot_table(index=["x","ysc"], columns="k", values="flow", fill_value=0).reset_index()
W_.columns = ["x","ysc"] + [f"f{k}" for k in range(len(MULT))]
meta = allp.groupby(["x","ysc"]).agg(dn=("dn","mean"), cx=("lon_cell","mean"), cy=("lat_cell","mean")).reset_index()
W_ = W_.merge(meta, on=["x","ysc"])
W_.to_parquet(PROC/"pairs_beta_grid.parquet"); json.dump(res, open(OUT/"flow_validation.json","w"), indent=1)
print(len(W_))
