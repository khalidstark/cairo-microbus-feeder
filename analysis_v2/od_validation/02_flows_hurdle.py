"""A2: OD flow-level validation on 2 km / 5 km block aggregates (CPC, OD-CPF per APP_141 definition, Pearson/Spearman, zero-pair mass, self-consistency ceiling)
and a hurdle model (logistic existence + zero-truncated Poisson) compared against gravity expected flows under spatial-block CV.
Note: the paper cited as 'RES_141' is APP_141 (food-flow hurdle GCN); OD-CPF there = 2*sum min(x^,x) / (sum x^ + sum x) over all non-self pairs incl. zeros."""
from odv_common import *
from scipy import sparse
from scipy.stats import pearsonr, spearmanr
from sklearn.linear_model import LogisticRegression
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
rng = np.random.default_rng(2)
D = load(); n = len(D["km"]); th0 = np.array(CAL)

def block_flows(B):
    sc = D["sc"]; bx = (sc.x.values // B).astype(int); by = (sc.y.values // B).astype(int)
    key = pd.Series(list(zip(bx, by))).astype("category"); cb = key.cat.codes.values; nb = len(key.cat.categories)
    S = sparse.csr_matrix((np.ones(len(cb), "float32"), (np.arange(len(cb)), cb)), shape=(len(cb), nb))
    ob = ((D["o"][:, 0] // B).astype(int), (D["o"][:, 1] // B).astype(int))
    cats = {k: i for i, k in enumerate(key.cat.categories)}
    ob_i = np.array([cats.get(k, -1) for k in zip(*ob)])
    # origin blocks outside the cell footprint: map to nearest by creating own ids
    ok = ob_i >= 0
    Pb = np.zeros((n, nb), "float32")
    for s in range(0, n, 800):
        ii = np.arange(s, min(n, s + 800)); Pb[ii] = (S.T @ np.exp(logP_rows(D, th0, ii)).T.astype("float32")).T
    T = np.zeros((nb, nb)); np.add.at(T, (ob_i[ok], cb[D["dj"][ok]]), 1)
    cent = np.array([[(k[0] + .5) * B, (k[1] + .5) * B] for k in key.cat.categories]) / 1000
    return dict(Pb=Pb[ok], ob=ob_i[ok], T=T, nb=nb, cent=cent, cb=cb, S=S, ok=ok)

def cpc(E, T): return 2 * np.minimum(E, T).sum() / (E.sum() + T.sum())
def flow_metrics(E, T, mask=None):
    if mask is not None: E, T = E[mask], T[mask]
    e, t = E.ravel(), T.ravel(); pos = t > 0
    return dict(CPC=float(cpc(e, t)), pearson_all=float(pearsonr(e, t)[0]), spearman_all=float(spearmanr(e, t)[0]),
                pearson_log_pos=float(pearsonr(np.log1p(e[pos]), np.log1p(t[pos]))[0]), spearman_pos=float(spearmanr(e[pos], t[pos])[0]),
                model_mass_on_unobserved_pairs=float(e[~pos].sum() / e.sum()), frac_pairs_observed=float(pos.mean()), n_pairs=int(len(e)))

out = {}
for B in (2000, 5000):
    F = block_flows(B); nb = F["nb"]; ob = F["ob"]; uo = np.unique(ob)
    E = np.zeros((nb, nb)); np.add.at(E, ob, F["Pb"]); T = F["T"]
    rows = uo; Er, Tr = E[rows], T[rows]
    # self-consistency ceiling: sample n trips from the model itself, same origins
    cum = np.cumsum(F["Pb"].astype("float64"), 1); cum /= cum[:, [-1]]
    ceil = []; ceil_unobs = []; ceil_sp = []
    for r in range(20):
        dsim = (rng.random((len(ob), 1)) > cum).sum(1).clip(0, nb - 1); Ts = np.zeros((nb, nb)); np.add.at(Ts, (ob, dsim), 1)
        m = flow_metrics(Er, Ts[rows]); ceil.append(m["CPC"]); ceil_unobs.append(m["model_mass_on_unobserved_pairs"]); ceil_sp.append(m["spearman_all"])
    m = flow_metrics(Er, Tr); m.update(ceiling_CPC_mean=float(np.mean(ceil)), ceiling_CPC_sd=float(np.std(ceil)), ceiling_mass_on_unobserved=float(np.mean(ceil_unobs)), ceiling_spearman=float(np.mean(ceil_sp)),
                                       n_origin_blocks=int(len(uo)), n_dest_blocks=int(nb))
    # intra-block share
    m["intra_block_share_survey"] = float(np.trace(T) / T.sum()); m["intra_block_share_model"] = float(np.trace(E) / E.sum())
    # distance-stratified CPC (block centroid distance)
    dist = np.hypot(F["cent"][rows][:, None, 0] - F["cent"][None, :, 0], F["cent"][rows][:, None, 1] - F["cent"][None, :, 1])
    m["CPC_by_dist"] = {f"{a}-{b}km": float(cpc(Er[(dist >= a) & (dist < b)], Tr[(dist >= a) & (dist < b)])) for a, b in [(0, 3), (3, 8), (8, 15), (15, 60)]}
    m["flow_mass_by_dist_survey_vs_model"] = {f"{a}-{b}km": [float(Tr[(dist >= a) & (dist < b)].sum() / Tr.sum()), float(Er[(dist >= a) & (dist < b)].sum() / Er.sum())] for a, b in [(0, 3), (3, 8), (8, 15), (15, 60)]}
    out[f"block_{B // 1000}km"] = m; print(B, json.dumps(m)[:800])
    if B == 2000: F2 = F; E2, T2, rows2, dist2 = E, T, rows, dist

# ---------------- hurdle at 2 km blocks
F = F2; nb = F["nb"]; rows = rows2; nr = len(rows)
Er, Tr = E2[rows], T2[rows]; no = Tr.sum(1)                      # origin totals
Aj = (F["S"].T @ attr(D, th0).astype("float32")); Aj = Aj / Aj.sum()
cent = F["cent"]; dist = dist2; dkm = np.maximum(dist, 1.0)
X = np.stack([np.log(Er + 1e-4).ravel(), np.log(dkm).ravel(), np.log(Aj + 1e-9)[None].repeat(nr, 0).ravel(), np.log(no)[:, None].repeat(nb, 1).ravel(), (dist < 1e-6).ravel().astype(float)], 1)
y = Tr.ravel(); orow = np.repeat(np.arange(nr), nb); Efl = Er.ravel()
Xs = (X - X.mean(0)) / X.std(0)
def ztp_fit(Xp, yp):
    Z = np.c_[np.ones(len(Xp)), Xp]
    def f(b):
        mu = np.exp(np.clip(Z @ b, -8, 6)); return -(yp * np.log(mu) - mu - np.log1p(-np.exp(-mu) + 1e-12)).sum() + 1e-2 * (b[1:] ** 2).sum()
    return minimize(f, np.zeros(Z.shape[1]), method="L-BFGS-B").x
def ztp_pred(Xp, b): mu = np.exp(np.clip(np.c_[np.ones(len(Xp)), Xp] @ b, -8, 6)); return mu / (1 - np.exp(-mu))
def rescale(pred, orows, totals):
    out = pred.copy()
    for r in np.unique(orows):
        m = orows == r; s = pred[m].sum(); out[m] = pred[m] * totals[r] / s if s > 0 else pred[m]
    return out
# spatial-block folds on origin-block centroids
fo = KMeans(5, random_state=0, n_init=5).fit(cent[rows]).labels_; fr = fo[orow]
res = {k: np.zeros(len(y)) for k in ("grav", "hard", "soft", "hard_rs", "soft_rs")}
aucs = []
from sklearn.metrics import roc_auc_score
for f in range(5):
    tr = fr != f; te = ~tr
    lg = LogisticRegression(C=1.0, max_iter=500, class_weight=None).fit(Xs[tr], y[tr] > 0)
    pos = tr & (y > 0); b = ztp_fit(Xs[pos], y[pos])
    p = lg.predict_proba(Xs[te])[:, 1]; cnt = ztp_pred(Xs[te], b); aucs.append(roc_auc_score(y[te] > 0, p))
    res["grav"][te] = Efl[te]; res["soft"][te] = p * cnt; res["hard"][te] = (p > 0.5) * cnt
    ot = orow[te]; res["soft_rs"][te] = rescale(p * cnt, ot, no); res["hard_rs"][te] = rescale((p > 0.5) * cnt + 1e-12, ot, no)
hm = {}
for k, v in res.items():
    hm[k] = dict(CPC=float(cpc(v, y)), pearson=float(pearsonr(v, y)[0]), spearman=float(spearmanr(v, y)[0]), mass_on_unobserved=float(v[y == 0].sum() / v.sum()), frac_pairs_predicted_positive=float((v > 0.5).mean()))
# per-fold CPC
hm["per_fold_CPC"] = {k: [float(cpc(res[k][fr == f], y[fr == f])) for f in range(5)] for k in ("grav", "soft_rs", "hard_rs")}
hm["logistic_AUC_heldout_mean"] = float(np.mean(aucs)); hm["frac_pairs_observed"] = float((y > 0).mean())
# bootstrap over origin blocks for CPC difference (soft_rs - grav)
dd = []
for _ in range(300):
    ix = rng.integers(0, nr, nr); m = np.concatenate([np.arange(i * nb, (i + 1) * nb) for i in ix])
    dd.append(cpc(res["soft_rs"][m], y[m]) - cpc(res["grav"][m], y[m]))
hm["cpc_gain_soft_rs_minus_grav_bootstrap_ci95"] = [float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))]
out["hurdle_2km_spatialCV"] = hm; print(json.dumps(hm, indent=0))
json.dump(out, open(HERE / "results_a2.json", "w"), indent=1)

fig, ax = plt.subplots(1, 2, figsize=(9, 3.6)); e, t = Er.ravel(), Tr.ravel()
ax[0].scatter(e + .01, t + .01, s=2, alpha=.3); ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[0].plot([.01, 30], [.01, 30], "k--", lw=.7); ax[0].set_xlabel("model expected trips"); ax[0].set_ylabel("survey trips"); ax[0].set_title(f"2 km block pairs, CPC={out['block_2km']['CPC']:.2f}")
k = ["grav", "soft_rs", "hard_rs"]; ax[1].bar(k, [hm[x]["CPC"] for x in k]); ax[1].axhline(out["block_2km"]["ceiling_CPC_mean"], color="r", ls="--", label="self-sample ceiling"); ax[1].set_title("Held-out CPC (spatial CV)"); ax[1].legend(fontsize=7)
plt.tight_layout(); plt.savefig(HERE / "fig_flows.png", dpi=130)
