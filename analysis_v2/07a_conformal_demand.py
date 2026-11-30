"""Spatial-block split-conformal intervals for the gravity demand model, with covariate-shift weighting.
Target: number of real survey microbus-family trips ending in each 3x3 km block, predicted by the calibrated model (beta 0.153, jobs+pop+poi attraction)
given each trip's real origin (cross-fitted beta per spatial fold). Score = |log((y+1)/(yhat+1))| on blocks with yhat>=3.
Calibrate on 4 spatial folds (k-means on block centroids), test coverage on the held-out fold, rotate; weighted variant (Tibshirani 2019) re-weights calibration
blocks to the covariate distribution of hub catchments (logistic density ratio on log yhat, log pop, distance to Tahrir).
Output: analysis_v2/out/conformal_demand.json (+ q factors used by 07b)."""
import sys, json, numpy as np, pandas as pd, geopandas as gpd
from scipy.optimize import minimize
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
sys.path.insert(0, "scripts")
from common import *
g = gpd.read_file(RAW/"tfc/trip_lines.json")
modes = ["microbus", "minibus", "public_bus", "microbus, walk", "minibus, walk", "public_bus, walk"]
g = g[g["mode"].isin(modes)].copy(); gp = g.to_crs(32636)
o = np.array([l.coords[0] for l in gp.geometry]); d = np.array([l.coords[-1] for l in gp.geometry])
ol = np.array([l.coords[0] for l in g.geometry]); dl = np.array([l.coords[-1] for l in g.geometry])
core = ((31.0 < ol[:,0]) & (ol[:,0] < 31.7) & (29.8 < ol[:,1]) & (ol[:,1] < 30.2) & (31.0 < dl[:,0]) & (dl[:,0] < 31.7) & (29.8 < dl[:,1]) & (dl[:,1] < 30.2))
km = np.hypot(*(o - d).T) / 1000; m = core & (km > 0.3) & (km < 40); o, d = o[m], d[m]
gr = pd.read_parquet(PROC/"grid250.parquet"); gr["sx"] = (gr.x // 500).astype(int); gr["sy"] = (gr.y // 500).astype(int)
sc = gr.groupby(["sx","sy"]).agg(pop=("pop","sum"), poi=("A_poi","sum"), jobs=("jobs","sum")).reset_index(); sc["x"] = (sc.sx + .5) * 500; sc["y"] = (sc.sy + .5) * 500
key = {(a, b): i for i, (a, b) in enumerate(zip(sc.sx, sc.sy))}
dj = np.array([key.get((int(x // 500), int(y // 500)), -1) for x, y in d]); ok = dj >= 0; o, d, dj = o[ok], d[ok], dj[ok]
cal = json.load(open(OUT/"od_calibration.json")); beta0, wp, wj = cal["mix"]["params"]
P, J, A_ = sc["pop"].values, sc.poi.values, sc.jobs.values; a = A_/A_.sum() + wp*P/P.sum() + wj*J/J.sum() + 1e-9
Dm = np.hypot(o[:, [0]] - sc.x.values[None], o[:, [1]] - sc.y.values[None]).astype("float32") / 1000
fold = KMeans(5, random_state=0, n_init=5).fit(o).labels_             # spatial folds by origin
def probs(beta, idx):
    f = np.exp(-beta * np.maximum(Dm[idx], 0.25)) * a[None]; return f / f.sum(1, keepdims=True)
def nll(th, idx):
    f = np.exp(-np.exp(th[0]) * np.maximum(Dm[idx], 0.25)) * a[None]; return -np.log(f[np.arange(len(idx)), dj[idx]] / f.sum(1)).sum()
BS = 3000
bid = lambda x, y: (np.floor(x / BS).astype(int), np.floor(y / BS).astype(int))
bx_c, by_c = bid(sc.x.values, sc.y.values); blk_of_cell = pd.Series(list(zip(bx_c, by_c)))
bkey = {k: i for i, k in enumerate(sorted(set(blk_of_cell)))}; cell_blk = np.array([bkey[k] for k in blk_of_cell]); nb = len(bkey)
yhat = np.zeros(nb); y = np.zeros(nb); yfold = np.zeros((nb, 5))
for f in range(5):                                           # cross-fitted: beta fitted without fold f, predictions for trips of fold f
    tr = np.where(fold != f)[0]; te = np.where(fold == f)[0]
    b = float(np.exp(minimize(nll, [np.log(beta0)], args=(tr,), method="Nelder-Mead", options=dict(xatol=1e-2, fatol=1e-1, maxiter=40)).x[0]))
    for s in range(0, len(te), 500):
        ii = te[s:s+500]; pr = probs(b, ii); yfold[:, f] += np.bincount(cell_blk, weights=pr.sum(0), minlength=nb)
yhat = yfold.sum(1)
y = np.bincount(cell_blk[dj], minlength=nb).astype(float)
cb = pd.DataFrame(dict(y=y, yhat=yhat)); cx = pd.Series(sc.x.values).groupby(cell_blk).mean().values; cy = pd.Series(sc.y.values).groupby(cell_blk).mean().values
cb["x"], cb["y_"] = cx, cy; cb["pop"] = pd.Series(P).groupby(cell_blk).sum().values; cb["jobs"] = pd.Series(A_).groupby(cell_blk).sum().values
cb["dist_c"] = np.hypot(cx - 0, cy - 0)
# distance to Tahrir in UTM36
import pyproj; tx, ty = pyproj.Transformer.from_crs(4326, 32636, always_xy=True).transform(31.236, 30.044); cb["dist_c"] = np.hypot(cx - tx, cy - ty) / 1000
use = cb[cb.yhat >= 3].copy(); use["score"] = np.abs(np.log((use.y + 1) / (use.yhat + 1))); use["signed"] = np.log((use.y + 1) / (use.yhat + 1))
bf = KMeans(5, random_state=1, n_init=5).fit_predict(use[["x", "y_"]].values); use["bfold"] = bf
# hub catchment covariates: blocks containing hub centroids' 1.5-3 km ring ~ use blocks of hubs (994 candidates)
cl = pd.read_parquet(PROC/"clusters.parquet"); hx, hy = pyproj.Transformer.from_crs(4326, 32636, always_xy=True).transform(cl.lon.values, cl.lat.values)
hb = np.array([bkey.get(k, -1) for k in zip(*bid(hx, hy))]); hb = hb[hb >= 0]
hub_cov = cb.iloc[hb].copy(); hub_cov = hub_cov[hub_cov.yhat > 0]
def feats(df): return np.c_[np.log(df.yhat + 1), np.log(df["pop"] + 1), df.dist_c.values]
lab = np.r_[np.zeros(len(use)), np.ones(len(hub_cov))]; clf = LogisticRegression(C=1.0, max_iter=500).fit(np.r_[feats(use), feats(hub_cov)], lab)
pp = clf.predict_proba(feats(use))[:, 1]; w = np.clip(pp / (1 - pp), 0, 20); w = w / w.mean()
def wq(s, w, alpha):
    o_ = np.argsort(s); s, w = s[o_], w[o_]; c = np.cumsum(w) / (w.sum() + w.max()); k = np.searchsorted(c, 1 - alpha); return s[min(k, len(s) - 1)]
res = {"n_blocks": int(len(use)), "block_km": BS/1000, "n_hub_blocks": int(len(hub_cov)), "median_signed_log_error": float(use.signed.median()), "ess_weights": float(w.sum()**2 / (w**2).sum())}
for alpha in (0.1, 0.2):
    cov, covw, qs, qws = [], [], [], []
    for f in range(5):
        c = use[use.bfold != f]; t = use[use.bfold == f]; wc = w[(use.bfold != f).values]
        q = float(np.quantile(c.score, min(1, np.ceil((len(c) + 1) * (1 - alpha)) / len(c)))); qw = float(wq(c.score.values, wc, alpha))
        cov.append(float((t.score <= q).mean())); covw.append(float((t.score <= qw).mean())); qs.append(q); qws.append(qw)
    qfull = float(np.quantile(use.score, min(1, np.ceil((len(use) + 1) * (1 - alpha)) / len(use)))); qwfull = float(wq(use.score.values, w, alpha))
    res[f"alpha{alpha}"] = dict(target=1 - alpha, heldout_fold_coverage=cov, mean_cov=float(np.mean(cov)), min_cov=float(np.min(cov)), mean_cov_weighted=float(np.mean(covw)), q_log=qfull, q_log_weighted=qwfull,
                                 factor_up=float(np.exp(qfull)), factor_down=float(np.exp(-qfull)))
# stratified by block size: error shrinks with expected count
use["size"] = pd.qcut(use.yhat, 3, labels=["small", "mid", "large"]); res["score_median_by_size"] = {k: float(v) for k, v in use.groupby("size", observed=True).score.median().items()}
res["q90_by_size"] = {k: float(v.score.quantile(.9)) for k, v in use.groupby("size", observed=True)}

# size-stratified (Mondrian) conformal: hubs aggregate large catchments, so use the 'large' stratum (top third of expected counts)
res["mondrian_large"] = {}
for alpha in (0.1, 0.2):
    cov = []; L = use[use["size"] == "large"]
    for f in range(5):
        c = L[L.bfold != f]; t = L[L.bfold == f]
        if len(t) == 0 or len(c) < 5: continue
        q = float(np.quantile(c.score, min(1, np.ceil((len(c) + 1) * (1 - alpha)) / len(c)))); cov.append(float((t.score <= q).mean()))
    qa = float(np.quantile(L.score, min(1, np.ceil((len(L) + 1) * (1 - alpha)) / len(L))))
    res["mondrian_large"][f"alpha{alpha}"] = dict(n=int(len(L)), heldout_cov_by_fold=cov, mean_cov=float(np.mean(cov)), q_log=qa, factor=float(np.exp(qa)))
use.to_csv("analysis_v2/out/conformal_blocks.csv", index=False)
json.dump(res, open("analysis_v2/out/conformal_demand.json", "w"), indent=1); print(json.dumps(res, indent=1))
