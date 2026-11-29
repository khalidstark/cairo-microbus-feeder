"""Calibrate gravity distance decay (and attraction weights) by maximum likelihood on the real TfC OD survey (2021-24).
P(dest cell j | origin o) = A_j f(d_oj) / sum_k A_k f(d_ok),  f = exp(-beta d). Trips: microbus/minibus/public_bus family, both ends in the
Greater Cairo urban core. Spatial cross-validation: 5 folds by origin longitude/latitude blocks (k-means on origins)."""
import numpy as np, pandas as pd, geopandas as gpd, json
from scipy.optimize import minimize
from sklearn.cluster import KMeans
from common import *
g = gpd.read_file(RAW/"tfc/trip_lines.json")
modes = ["microbus", "minibus", "public_bus", "microbus, walk", "minibus, walk", "public_bus, walk"]
g = g[g["mode"].isin(modes)].copy()
gp = g.to_crs(32636)
o = np.array([[l.coords[0][0], l.coords[0][1]] for l in gp.geometry]); d = np.array([[l.coords[-1][0], l.coords[-1][1]] for l in gp.geometry])
ll = lambda xy: gpd.GeoSeries(gpd.points_from_xy(xy[:,0], xy[:,1]), crs=32636).to_crs(4326)
core = (31.0 < ll(o).x.values) & (ll(o).x.values < 31.7) & (29.8 < ll(o).y.values) & (ll(o).y.values < 30.2)
core &= (31.0 < ll(d).x.values) & (ll(d).x.values < 31.7) & (29.8 < ll(d).y.values) & (ll(d).y.values < 30.2)
km = np.hypot(*(o - d).T) / 1000
m = core & (km > 0.3) & (km < 40)
o, d, km, g = o[m], d[m], km[m], g[m]
print("trips used", len(o), "of", len(gp), "mean km", km.mean(), "median", np.median(km))
gr = pd.read_parquet(PROC/"grid250.parquet")
# 500 m super-cells with population, POI score, TfC jobs
import geopandas as gpd
h = gpd.read_file(RAW/"tfc/cairo_population__employment_access___hexagons.json").to_crs(32636)
pts = gpd.GeoDataFrame(gr[["x","y"]].copy(), geometry=gpd.points_from_xy(gr.x, gr.y), crs=32636)
j = gpd.sjoin(pts, h[["geometry","jobs_count"]], how="left", predicate="within")
j = j[~j.index.duplicated()]; hexid = j.index_right.fillna(-1).astype(int).values
cnt = pd.Series(hexid).value_counts(); gr["jobs"] = np.where(hexid >= 0, j.jobs_count.fillna(0).values / pd.Series(hexid).map(cnt).values, 0.0)
print("jobs total allocated", gr.jobs.sum())
gr.to_parquet(PROC/"grid250.parquet")
gr["sx"] = (gr.x // 500).astype(int); gr["sy"] = (gr.y // 500).astype(int)
sc = gr.groupby(["sx","sy"]).agg(pop=("pop","sum"), poi=("A_poi","sum"), jobs=("jobs","sum")).reset_index()
sc["x"] = (sc.sx + .5) * 500; sc["y"] = (sc.sy + .5) * 500
Xc = sc[["x","y"]].values
key = {(a, b): i for i, (a, b) in enumerate(zip(sc.sx, sc.sy))}
dj = np.array([key.get((int(x // 500), int(y // 500)), -1) for x, y in d]); ok = dj >= 0
o, d, km, dj = o[ok], d[ok], km[ok], dj[ok]
D = np.sqrt((o[:, None, :] - Xc[None, :, :]) ** 2).astype("float32") if False else None
Dm = np.hypot(o[:, [0]] - Xc[:, 0][None], o[:, [1]] - Xc[:, 1][None]).astype("float32") / 1000
P, J, A_ = sc["pop"].values, sc.poi.values, sc.jobs.values
Pn, Jn, An = P / P.sum(), J / J.sum(), A_ / A_.sum()
def nll(th, idx, form):
    beta = np.exp(th[0]); wp = np.exp(th[1]) if len(th) > 1 else 0; wj = np.exp(th[2]) if len(th) > 2 else 0
    attr = {"pop": Pn, "jobs": An, "poi": Jn}
    if form == "pop": a = Pn
    elif form == "jobs": a = An + 1e-6
    elif form == "mix": a = An + wp * Pn + wj * Jn + 1e-9
    f = np.exp(-beta * np.maximum(Dm[idx], 0.25)) * a[None]
    num = f[np.arange(len(idx)), dj[idx]]; den = f.sum(1)
    return -np.log(num / den).sum()
res = {}
allidx = np.arange(len(o))
for form, th0 in [("pop", [np.log(0.2)]), ("jobs", [np.log(0.2)]), ("mix", [np.log(0.2), 0.0, 0.0])]:
    r = minimize(nll, th0, args=(allidx, form), method="Nelder-Mead", options=dict(xatol=1e-3, fatol=1e-2, maxiter=120))
    res[form] = dict(beta=float(np.exp(r.x[0])), nll=float(r.fun), n=len(allidx), params=[float(np.exp(v)) for v in r.x])
    print(form, res[form])
# spatial CV on mix and on beta-only models
km_ = KMeans(5, random_state=0, n_init=5).fit(o); fold = km_.labels_
cv = {}
for form, th0 in [("pop", [np.log(0.2)]), ("jobs", [np.log(0.2)]), ("mix", [np.log(0.2), 0.0, 0.0])]:
    tot = 0; betas = []
    for f in range(5):
        tr = np.where(fold != f)[0]; te = np.where(fold == f)[0]
        r = minimize(nll, th0, args=(tr, form), method="Nelder-Mead", options=dict(xatol=1e-2, fatol=1e-1, maxiter=60))
        tot += nll(r.x, te, form); betas.append(float(np.exp(r.x[0])))
    cv[form] = dict(cv_nll_per_trip=tot / len(o), fold_betas=betas)
# null: uniform destinations (beta=0, a=1): baseline
null = -np.log(1.0 / len(sc)) 
cv["null_uniform_nll_per_trip"] = float(null)
# beta-by-trip-length-band: CIs by bootstrap on mix model beta only
rng = np.random.default_rng(0); bs = []
th = np.log([res["mix"]["params"][0], res["mix"]["params"][1], res["mix"]["params"][2]])
for _ in range(20):
    idx = rng.choice(len(o), len(o) // 2, replace=True)
    r = minimize(nll, th, args=(idx, "mix"), method="Nelder-Mead", options=dict(xatol=1e-2, fatol=1e-1, maxiter=40)); bs.append(float(np.exp(r.x[0])))
res["bootstrap_beta_p5_p50_p95"] = list(np.percentile(bs, [5, 50, 95]))
# empirical trip-length distribution of microbus family (km bands) for the report
bands = [0, 1.5, 3, 5, 8, 12, 20, 40]; emp = pd.cut(pd.Series(km), bands).value_counts(normalize=True).sort_index()
res["empirical_length_bands"] = {str(k): float(v) for k, v in emp.items()}; res["median_km"] = float(np.median(km)); res["mean_km"] = float(km.mean()); res["n_trips"] = int(len(o))
res["cv"] = cv
json.dump(res, open(OUT/"od_calibration.json", "w"), indent=1); print(json.dumps(res, indent=1))
