"""Estimate network/Euclid circuity of the pedestrian network around top interchanges (used to convert band to Euclid)."""
import sys, json, numpy as np, pandas as pd
import walknet
from common import *
cl = pd.read_parquet(PROC/"clusters.parquet").head(80); gr = pd.read_parquet(PROC/"grid250.parquet")
rng = np.random.default_rng(1); rows = []
for _, r in cl.iterrows():
    d = np.hypot(gr.x - r.x, gr.y - r.y); cand = gr[(d > 1000) & (d < 3200) & (gr["pop"] + gr.A_poi / 100 > 50)]
    if len(cand) < 5: continue
    c = cand.sample(min(30, len(cand)), random_state=1)
    nd = walknet.walk_dist((r.x, r.y), np.c_[c.x, c.y], limit=7000)
    e = np.hypot(c.x - r.x, c.y - r.y).values
    rows += list(zip([r.cl]*len(c), e, nd))
df = pd.DataFrame(rows, columns=["cl", "euc", "net"]); df = df[np.isfinite(df.net)]; df["circ"] = df.net / df.euc
out = dict(n=len(df), median=float(df.circ.median()), p10=float(df.circ.quantile(.1)), p90=float(df.circ.quantile(.9)), mean=float(df.circ.mean()))
print(out); json.dump(out, open(OUT/"circuity.json", "w"), indent=1)
