"""B: spatial regimes (SPiRe-style question: does the gravity mechanism differ by region?). Regime sets: (R2) old core (<=8 km of Tahrir) vs outer;
(R3) data-driven k-means (k=3) on origin-neighbourhood pop/jobs density. Per-regime refit of (beta, w_pop, w_poi) with the 06_calibrate_od nll, spatial-block CV held-out NLL,
LR test, cluster-bootstrap beta CI, and effect on onward 1.5-3 km share for stop clusters."""
from odv_common import *
from scipy.spatial import cKDTree
from scipy.stats import chi2
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
rng = np.random.default_rng(3)
D = load(); n = len(D["km"]); th0 = np.array(CAL); Dm = D["Dm"]; sc = D["sc"]
tx, ty = gpd.GeoSeries(gpd.points_from_xy([TAHRIR[0]], [TAHRIR[1]]), crs=4326).to_crs(32636).geometry[0].coords[0]
cl, cxy, cw = clusters_xy()
# neighbourhood density features (2 km radius, per km2) from the 500 m cells
tree = cKDTree(D["Xc"]); 
def feats(xy):
    ix = tree.query_ball_point(xy, 2000); a = (np.pi * 4.0)
    return np.array([[sc["pop"].values[i].sum() / a, sc["jobs"].values[i].sum() / a] for i in ix])
Fo, Fc = np.log1p(feats(D["o"])), np.log1p(feats(cxy))
km3 = KMeans(3, random_state=0, n_init=10).fit(Fo); order = np.argsort(km3.cluster_centers_.sum(1)); remap = {int(o): i for i, o in enumerate(order)}
reg = {"core8km": (lambda xy, F: (np.hypot(xy[:, 0] - tx, xy[:, 1] - ty) > 8000).astype(int)),
       "kmeans3": (lambda xy, F: np.array([remap[int(l)] for l in km3.predict(F)]))}
lab_o = {k: f(D["o"], Fo) for k, f in reg.items()}; lab_c = {k: f(cxy, Fc) for k, f in reg.items()}
for k in reg: print(k, np.bincount(lab_o[k]), "clusters", np.bincount(lab_c[k]))
fold = folds(D)
def nll_sub(th, idx):
    return nll(np.log(th), D, idx)
def share_band(th, xyd, w, rmax=15):
    a = attr(D, th); P = np.exp(-th[0] * np.maximum(xyd, .25)) * a[None]; m = (xyd > .3) & (xyd < rmax); P = P * m; P /= P.sum(1, keepdims=True)
    bc = band_of(np.minimum(xyd, 39.99)); return float((P * (bc == 1)).sum(1) @ w / w.sum())
dc = (np.hypot(cxy[:, [0]] - D["Xc"][:, 0][None], cxy[:, [1]] - D["Xc"][:, 1][None]) / 1000).astype("float32")
res = {"tahrir_utm": [tx, ty]}
th_g, nll_g = fit(D, np.arange(n), th0, maxiter=60)
res["global"] = dict(beta=float(th_g[0]), w_pop=float(th_g[1]), w_poi=float(th_g[2]), nll_per_trip=float(nll_g / n), onward_1p5_3_cluster_share_w15km=share_band(th_g, dc, cw))
for rk in reg:
    L = lab_o[rk]; K = L.max() + 1; out = dict(n_trips=[int(x) for x in np.bincount(L)], n_clusters=[int(x) for x in np.bincount(lab_c[rk])])
    # full fits
    fits = []; tot_mix = 0; tot_beta = 0; cl_share = []
    for r in range(K):
        ix = np.where(L == r)[0]
        th_r, f_r = fit(D, ix, th_g, maxiter=60); tot_mix += f_r
        # beta-only (shared attraction weights)
        thb, fb = fit(D, ix, th_g, maxiter=40, form="beta") if False else (None, None)
        sel = lab_c[rk] == r
        thB = th_g.copy()
        from scipy.optimize import minimize_scalar
        rb = minimize_scalar(lambda lb: nll(np.array([lb]), D, ix) if False else nll(np.log([np.exp(lb), th_g[1], th_g[2]]), D, ix), bounds=(np.log(.03), np.log(.6)), method="bounded", options=dict(xatol=1e-2))
        thB[0] = np.exp(rb.x); tot_beta += rb.fun
        # survey vs model 1.5-3 share in this regime
        sb = float((band_of(D["km"][ix]) == 1).mean())
        def msh(th):
            P = np.exp(logP_rows(D, th, ix)).astype("float64"); W = (Dm[ix] > .3) & (Dm[ix] < 40); P = P * W; P /= P.sum(1, keepdims=True)
            return float((P * (band_of(np.minimum(Dm[ix], 39.99)) == 1)).sum(1).mean()), float((P * Dm[ix]).sum(1).mean())
        mg, mkg = msh(th_g); mr, mkr = msh(th_r)
        gs = share_band(th_g, dc[sel], cw[sel]); rs = share_band(th_r, dc[sel], cw[sel]); rsb = share_band(thB, dc[sel], cw[sel])
        out[f"regime{r}"] = dict(n=int(len(ix)), beta=float(th_r[0]), w_pop=float(th_r[1]), w_poi=float(th_r[2]), beta_only_fit=float(thB[0]), nll_regime_fit=float(f_r / len(ix)), nll_global_params=float(nll_sub(th_g, ix) / len(ix)),
            survey_1p5_3=sb, model_1p5_3_global=mg, model_1p5_3_regime=mr, survey_mean_km=float(D["km"][ix].mean()), model_mean_km_global=mkg, model_mean_km_regime=mkr,
            cluster_onward_1p5_3_global=gs, cluster_onward_1p5_3_regime_full=rs, cluster_onward_1p5_3_regime_beta_only=rsb, multiplier_full=rs / gs, multiplier_beta_only=rsb / gs,
            beta_ratio=float(th_r[0] / th_g[0]))
        print(rk, r, {k: round(v, 3) for k, v in out[f"regime{r}"].items()})
    out["LR_mix"] = dict(stat=float(2 * (nll_g - tot_mix)), df=int(3 * (K - 1)), p_naive=float(chi2.sf(2 * (nll_g - tot_mix), 3 * (K - 1))))
    out["LR_beta_only"] = dict(stat=float(2 * (nll_g - tot_beta)), df=int(K - 1), p_naive=float(chi2.sf(2 * (nll_g - tot_beta), K - 1)))
    out["LR_note"] = "naive iid-trip p-values; survey trips are spatially clustered, so treat as upper bound on evidence; use the CV gain"
    # spatial-block CV
    cvg = np.zeros(n); cvr = np.zeros(n); cvb = np.zeros(n)
    for f in range(5):
        tr = np.where(fold != f)[0]; te = np.where(fold == f)[0]
        tg, _ = fit(D, tr, th_g, maxiter=40)
        for i in te: pass
        lpg = nll_rows = None
        # per-trip held-out nll
        def pernll(th, idx):
            lp = logP_rows(D, th, idx); return -lp[np.arange(len(idx)), D["dj"][idx]]
        cvg[te] = pernll(tg, te)
        for r in range(K):
            trr = tr[L[tr] == r]; ter = te[L[te] == r]
            if len(ter) == 0: continue
            tr_r, _ = fit(D, trr, tg, maxiter=40); cvr[ter] = pernll(tr_r, ter)
            rb = minimize_scalar(lambda lb: nll(np.log([np.exp(lb), tg[1], tg[2]]), D, trr), bounds=(np.log(.03), np.log(.6)), method="bounded", options=dict(xatol=1e-2))
            cvb[ter] = pernll(np.array([np.exp(rb.x), tg[1], tg[2]]), ter)
        print(rk, "fold", f, cvg[te].mean(), cvr[te].mean(), cvb[te].mean())
    out["cv_nll_per_trip"] = dict(global_=float(cvg.mean()), regime_mix=float(cvr.mean()), regime_beta_only=float(cvb.mean()),
        gain_mix=float(cvg.mean() - cvr.mean()), gain_beta_only=float(cvg.mean() - cvb.mean()),
        gain_by_fold_mix=[float(cvg[fold == f].mean() - cvr[fold == f].mean()) for f in range(5)], gain_by_fold_beta_only=[float(cvg[fold == f].mean() - cvb[fold == f].mean()) for f in range(5)])
    # cluster-bootstrap CI for beta (beta-only, shared attraction weights) per regime: resample 40 spatial blocks
    blk = KMeans(40, random_state=1, n_init=3).fit(D["o"]).labels_; bsb = {r: [] for r in range(K)}
    for b in range(30):
        pick = rng.integers(0, 40, 40); ix_all = np.concatenate([np.where(blk == k)[0] for k in pick])
        for r in range(K):
            ix = ix_all[L[ix_all] == r]
            rb = minimize_scalar(lambda lb: nll(np.log([np.exp(lb), th_g[1], th_g[2]]), D, ix), bounds=(np.log(.03), np.log(.6)), method="bounded", options=dict(xatol=2e-2)); bsb[r].append(float(np.exp(rb.x)))
    for r in range(K): out[f"regime{r}"]["beta_boot_ci90_blockbootstrap"] = [float(x) for x in np.percentile(bsb[r], [5, 95])]
    res[rk] = out; json.dump(res, open(HERE / "results_b.json", "w"), indent=1)

fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
for a, rk in zip(ax, reg):
    K = len(res[rk]["n_trips"]); bs = [res[rk][f"regime{r}"]["beta_only_fit"] for r in range(K)]; ci = np.array([res[rk][f"regime{r}"]["beta_boot_ci90_blockbootstrap"] for r in range(K)])
    a.errorbar(range(K), bs, yerr=[np.array(bs) - ci[:, 0], ci[:, 1] - np.array(bs)], fmt="o", capsize=3); a.axhline(th_g[0], color="r", ls="--", label="global"); a.set_title(f"beta per regime: {rk}"); a.set_xticks(range(K)); a.set_ylabel("beta /km"); a.legend(fontsize=7)
plt.tight_layout(); plt.savefig(HERE / "fig_regimes.png", dpi=130)
