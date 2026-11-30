"""Compare price of fast access of an e-bike hub egress with the incumbent paid egress (tuktuk, ASSUMED fare 5+3 EGP/km, 18 km/h + 3 min wait)
on the same trips/hub stops (H200, all candidate hubs). Anchors the prior on w (e-bike share of paid-egress demand)."""
import json, numpy as np, pandas as pd
D = pd.read_parquet("analysis_v2/out/cf_trips.parquet"); T = D[D.has_micro & D.tr3_ok.fillna(False).astype(bool) & D.eb_H200_99_min.notna()].copy()
km = T.eb_H200_km; eb_t = 2 + km / 15 * 60; tk_t = 3 + km / 18 * 60
eb_f = (8 + 1.5 * (km / 15 * 60 + 1)) * 0.85; tk_f = 5 + 3 * km
dT_eb = T.today_min - T.eb_H200_99_min; dT_tk = dT_eb + eb_t - tk_t
base = T.eb_H200_fare - T.today_fare
out = {}
for name, dT, f in (("ebike", dT_eb, eb_f), ("tuktuk", dT_tk, tk_f)):
    m = (dT >= 1); lam = ((f + base) / dT)[m]; out[name] = dict(median_lambda=float(lam.median()), median_fare=float(f[m].median()), median_dT=float(dT[m].median()), share_faster=float(m.mean()))
out["ebike_cheaper_per_minute_than_tuktuk_share"] = float((((eb_f + base) / dT_eb).where(dT_eb >= 1) < ((tk_f + base) / dT_tk).where(dT_tk >= 1)).mean())
out["ebike_faster_than_tuktuk_share"] = float((eb_t < tk_t).mean())
out["median_egress_km"] = float(km.median())
json.dump(out, open("analysis_v2/out/tuktuk_vs_ebike.json", "w"), indent=1); print(out)
