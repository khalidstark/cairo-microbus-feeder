"""Shared loader for OD validation: reproduces the trip filter and 500 m cell set of scripts/06_calibrate_od.py (no refit, no writes to scripts/outputs)."""
import sys, json, pathlib
sys.path.insert(0, "scripts")
import numpy as np, pandas as pd, geopandas as gpd
from scipy.optimize import minimize
from sklearn.cluster import KMeans
from common import RAW, PROC, OUT
HERE = pathlib.Path(__file__).resolve().parent
BANDS = [0, 1.5, 3, 5, 8, 12, 20, 40]
BLAB = ["0-1.5", "1.5-3", "3-5", "5-8", "8-12", "12-20", "20-40"]
TAHRIR = (31.236, 30.044)
CAL = json.load(open(OUT / "od_calibration.json"))["mix"]["params"]   # beta, w_pop, w_poi

def load():
    g = gpd.read_file(RAW / "tfc/trip_lines.json")
    modes = ["microbus", "minibus", "public_bus", "microbus, walk", "minibus, walk", "public_bus, walk"]
    g = g[g["mode"].isin(modes)].copy(); gp = g.to_crs(32636)
    o = np.array([l.coords[0][:2] for l in gp.geometry]); d = np.array([l.coords[-1][:2] for l in gp.geometry])
    def ll(xy): return gpd.GeoSeries(gpd.points_from_xy(xy[:, 0], xy[:, 1]), crs=32636).to_crs(4326)
    lo, ld = ll(o), ll(d)
    core = ((31.0 < lo.x) & (lo.x < 31.7) & (29.8 < lo.y) & (lo.y < 30.2) & (31.0 < ld.x) & (ld.x < 31.7) & (29.8 < ld.y) & (ld.y < 30.2)).values
    km = np.hypot(*(o - d).T) / 1000
    m = core & (km > 0.3) & (km < 40)
    o, d, km, g = o[m], d[m], km[m], g[m].reset_index(drop=True)
    gr = pd.read_parquet(PROC / "grid250.parquet")
    gr["sx"] = (gr.x // 500).astype(int); gr["sy"] = (gr.y // 500).astype(int)
    sc = gr.groupby(["sx", "sy"]).agg(pop=("pop", "sum"), poi=("A_poi", "sum"), jobs=("jobs", "sum")).reset_index()
    sc["x"] = (sc.sx + .5) * 500; sc["y"] = (sc.sy + .5) * 500
    key = {(a, b): i for i, (a, b) in enumerate(zip(sc.sx, sc.sy))}
    dj = np.array([key.get((int(x // 500), int(y // 500)), -1) for x, y in d]); ok = dj >= 0
    o, d, km, dj, g = o[ok], d[ok], km[ok], dj[ok], g[ok].reset_index(drop=True)
    Xc = sc[["x", "y"]].values
    Dm = (np.hypot(o[:, [0]] - Xc[:, 0][None], o[:, [1]] - Xc[:, 1][None]) / 1000).astype("float32")
    Pn, Jn, An = [sc[c].values / sc[c].sum() for c in ("pop", "poi", "jobs")]
    return dict(o=o, d=d, km=km, dj=dj, g=g, sc=sc, Xc=Xc, Dm=Dm, Pn=Pn, Jn=Jn, An=An)

def attr(D, th):
    wp, wj = th[1], th[2]
    return D["An"] + wp * D["Pn"] + wj * D["Jn"] + 1e-9

def logP_rows(D, th, idx, Dm=None):
    """log P(j|o) matrix for trips idx (float32). th = (beta, wp, wj) in natural units."""
    Dm = D["Dm"] if Dm is None else Dm
    a = attr(D, th)
    lf = (-th[0] * np.maximum(Dm[idx], 0.25) + np.log(a)[None]).astype("float32")
    lf -= lf.max(1, keepdims=True)
    return lf - np.log(np.exp(lf).sum(1, keepdims=True))

def nll(logth, D, idx, Dm=None):
    th = np.exp(logth)
    if len(th) == 1: th = np.r_[th, CAL[1], CAL[2]]
    Dm = D["Dm"] if Dm is None else Dm
    lp = logP_rows(D, th, idx, Dm)
    return -lp[np.arange(len(idx)), D["dj"][idx]].sum()

def fit(D, idx, th0=None, maxiter=60, form="mix"):
    th0 = np.log(CAL) if th0 is None else np.log(th0)
    if form == "beta": th0 = th0[:1]
    r = minimize(nll, th0, args=(D, idx), method="Nelder-Mead", options=dict(xatol=1e-2, fatol=1e-1, maxiter=maxiter))
    th = np.exp(r.x)
    if form == "beta": th = np.r_[th, CAL[1], CAL[2]]
    return th, r.fun

def band_of(km): return np.clip(np.digitize(km, BANDS) - 1, 0, len(BLAB) - 1)

def folds(D, k=5):
    return KMeans(k, random_state=0, n_init=5).fit(D["o"]).labels_

def clusters_xy():
    c = pd.read_parquet(PROC / "clusters.parquet")
    return c, c[["x", "y"]].values, c["alight_day"].values
