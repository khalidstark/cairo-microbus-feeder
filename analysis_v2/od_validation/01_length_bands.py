"""A1/A3/A4: trip-length band validation (Scale Fidelity Profile style), displacement gap, band-correction factors with spatial-block CV,
temporal rhythm, failure breakdown by purpose/income. Run from repo root: python analysis_v2/od_validation/01_length_bands.py"""
from odv_common import *
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
rng = np.random.default_rng(1)
D = load(); n = len(D["km"]); NB = len(BLAB); HB = 0.25; NH = int(40 / HB)
Dm = D["Dm"]; bandcell = band_of(np.minimum(Dm, 39.999))  # n x cells, int
win = (Dm > 0.3) & (Dm < 40)
print("trips", n, "cells", Dm.shape[1])

def stats(th, idx, chunk=800):
    """per-trip model quantities: window-normalised band mass, expected km, log P(true dest), histogram (unwindowed-conditional on window)."""
    Mb = np.zeros((len(idx), NB), "float64"); Ek = np.zeros(len(idx)); lpt = np.zeros(len(idx)); H = np.zeros((len(idx), NH), "float32")
    Mfull = np.zeros((len(idx), NB))
    for s in range(0, len(idx), chunk):
        ii = idx[s:s + chunk]; P = np.exp(logP_rows(D, th, ii)).astype("float64")
        lpt[s:s + chunk] = np.log(P[np.arange(len(ii)), D["dj"][ii]])
        W = win[ii]; Pw = P * W; Z = Pw.sum(1, keepdims=True); Pw /= Z
        dd = Dm[ii]; Ek[s:s + chunk] = (Pw * dd).sum(1)
        for b in range(NB):
            Mb[s:s + chunk, b] = (Pw * (bandcell[ii] == b)).sum(1)
            Mfull[s:s + chunk, b] = (P * (bandcell[ii] == b)).sum(1)
        hb = np.minimum((dd / HB).astype(int), NH - 1)
        for r in range(len(ii)): H[s + r] = np.bincount(hb[r], weights=Pw[r], minlength=NH)
    return dict(Mb=Mb, Ek=Ek, lpt=lpt, H=H, Mfull=Mfull)

def w1(h_a, h_b): return float(np.abs(np.cumsum(h_a) - np.cumsum(h_b)).sum() * HB)
def surv_hist(km): return np.bincount(np.minimum((km / HB).astype(int), NH - 1), minlength=NH) / len(km)

allidx = np.arange(n); th0 = np.array(CAL)
S = stats(th0, allidx)
km = D["km"]; kmc = Dm[allidx, D["dj"]]  # survey distance snapped to destination cell centre
sb = np.bincount(band_of(km), minlength=NB) / n; sbc = np.bincount(band_of(np.minimum(kmc, 39.99)), minlength=NB) / n
mb = S["Mb"].mean(0)
# bootstrap CI: survey share and model share (origins resampled)
bs_s = np.zeros((1000, NB)); bs_m = np.zeros((1000, NB)); bandsurv = band_of(km)
for r in range(1000):
    ix = rng.integers(0, n, n); bs_s[r] = np.bincount(bandsurv[ix], minlength=NB) / n; bs_m[r] = S["Mb"][ix].mean(0)
ci_s = np.percentile(bs_s, [2.5, 97.5], axis=0); ci_m = np.percentile(bs_m, [2.5, 97.5], axis=0)
Hm = S["H"].mean(0); Hs = surv_hist(km)
res = dict(n_trips=n, beta=CAL[0], w_pop=CAL[1], w_poi=CAL[2])
res["bands"] = {BLAB[b]: dict(survey=float(sb[b]), survey_ci95=[float(ci_s[0, b]), float(ci_s[1, b])], survey_cellsnapped=float(sbc[b]),
                              model=float(mb[b]), model_ci95=[float(ci_m[0, b]), float(ci_m[1, b])], gap_pp=float((mb[b] - sb[b]) * 100),
                              ratio_model_over_survey=float(mb[b] / sb[b]), model_outside_survey_ci=bool(mb[b] < ci_s[0, b] or mb[b] > ci_s[1, b])) for b in range(NB)}
res["W1_km"] = w1(Hm, Hs); res["mean_km"] = dict(survey=float(km.mean()), model=float(S["Ek"].mean()), survey_median=float(np.median(km)))
res["total_variation_bands"] = float(0.5 * np.abs(mb - sb).sum())
# W1 noise floor: survey-vs-survey bootstrap (half-sample split)
fl = []
for r in range(200):
    p = rng.permutation(n); fl.append(w1(surv_hist(km[p[:n // 2]]), surv_hist(km[p[n // 2:]])))
res["W1_split_half_noise_km"] = float(np.mean(fl))
print(json.dumps(res["bands"], indent=0)[:1500]); print("W1", res["W1_km"], "noise", res["W1_split_half_noise_km"])

# ---- band correction c_b with spatial-block CV
def fit_c(Mb, target, it=200):
    c = np.ones(NB)
    for _ in range(it):
        m = (Mb * c); m = (m / m.sum(1, keepdims=True)).mean(0); c *= (target / m) ** 0.7
    return c / c[0]
def corr_nll(lpt, Mfull, dj_band, c):
    return -(lpt + np.log(c[dj_band]) - np.log((Mfull * c).sum(1))).mean()
def corr_Mb(Mb, c): m = Mb * c; return m / m.sum(1, keepdims=True)
fold = folds(D); cv = dict(base_nll=0, corr_nll=0, base_band_mae=[], corr_band_mae=[], base_1p5_3=[], corr_1p5_3=[], surv_1p5_3=[], base_W1=[], corr_W1=[], c=[], fold_beta=[])
true_band = band_of(np.minimum(kmc, 39.999)); tot = 0
for f in range(5):
    tr = np.where(fold != f)[0]; te = np.where(fold == f)[0]
    th_f, _ = fit(D, tr, th0, maxiter=40); cv["fold_beta"].append(float(th_f[0]))
    St = stats(th_f, tr); Se = stats(th_f, te)
    tgt = np.bincount(band_of(km[tr]), minlength=NB) / len(tr)
    c = fit_c(St["Mb"], tgt); cv["c"].append(c.tolist())
    cv["base_nll"] += -Se["lpt"].sum(); cv["corr_nll"] += -(Se["lpt"] + np.log(c[true_band[te]]) - np.log((Se["Mfull"] * c).sum(1))).sum(); tot += len(te)
    st = np.bincount(band_of(km[te]), minlength=NB) / len(te); mb0 = Se["Mb"].mean(0); mb1 = corr_Mb(Se["Mb"], c).mean(0)
    cv["base_band_mae"].append(float(np.abs(mb0 - st).mean() * 100)); cv["corr_band_mae"].append(float(np.abs(mb1 - st).mean() * 100))
    cv["base_1p5_3"].append(float(mb0[1])); cv["corr_1p5_3"].append(float(mb1[1])); cv["surv_1p5_3"].append(float(st[1]))
    # corrected histogram: reweight each cell histogram by band factor (approx by band ratio on bins)
    Hc = Se["H"] * c[band_of((np.arange(NH) + .5) * HB)][None]; Hc = Hc / Hc.sum(1, keepdims=True)
    cv["base_W1"].append(w1(Se["H"].mean(0), surv_hist(km[te]))); cv["corr_W1"].append(w1(Hc.mean(0), surv_hist(km[te])))
    print("fold", f, "beta", th_f[0], "c", np.round(c, 2))
cv["base_nll"] /= tot; cv["corr_nll"] /= tot; cv["nll_gain_per_trip"] = cv["base_nll"] - cv["corr_nll"]
cv["mean_c"] = np.mean(cv["c"], 0).tolist()
for k in ("base_band_mae", "corr_band_mae", "base_1p5_3", "corr_1p5_3", "surv_1p5_3", "base_W1", "corr_W1"): cv[k + "_mean"] = float(np.mean(cv[k]))
c_full = fit_c(S["Mb"], sb); cv["c_full"] = c_full.tolist()
res["band_correction_cv"] = cv
# in-sample corrected shares
res["band_correction_insample_shares"] = {BLAB[b]: float(corr_Mb(S["Mb"], c_full).mean(0)[b]) for b in range(NB)}

# ---- onward flow from stop clusters: share of flow in 1.5-3 km (Euclid) base vs corrected
cl, cxy, w = clusters_xy(); dc = (np.hypot(cxy[:, [0]] - D["Xc"][:, 0][None], cxy[:, [1]] - D["Xc"][:, 1][None]) / 1000).astype("float32")
def onward(th, c, rmax):
    a = attr(D, th); P = np.exp(-th[0] * np.maximum(dc, .25)) * a[None]; bc = band_of(np.minimum(dc, 39.99)); P = P * c[bc]
    m = (dc > 0.3) & (dc < rmax); P = P * m; P /= P.sum(1, keepdims=True)
    return float((P * (bc == 1)).sum(1) @ w / w.sum())
res["onward_cluster_flow_1p5_3"] = {f"win_{r}km": dict(base=onward(th0, np.ones(NB), r), corrected=onward(th0, c_full, r)) for r in (15, 40)}
for r in (15, 40): d_ = res["onward_cluster_flow_1p5_3"][f"win_{r}km"]; d_["multiplier"] = d_["corrected"] / d_["base"]

# ---- failure breakdown by purpose / income
g = D["g"]; fail = {}
for col in ("trip_purpose", "income", "mode"):
    rows = {}
    for lv, ix in g.groupby(col).groups.items():
        ix = np.array(list(ix))
        if len(ix) < 80: continue
        sbg = np.bincount(band_of(km[ix]), minlength=NB) / len(ix); mbg = S["Mb"][ix].mean(0)
        rows[str(lv)] = dict(n=int(len(ix)), survey_mean_km=float(km[ix].mean()), model_mean_km=float(S["Ek"][ix].mean()),
                             survey_short_0_3=float(sbg[:2].sum()), model_short_0_3=float(mbg[:2].sum()), survey_1p5_3=float(sbg[1]), model_1p5_3=float(mbg[1]),
                             survey_long_12p=float(sbg[5:].sum()), model_long_12p=float(mbg[5:].sum()), nll_per_trip=float(-S["lpt"][ix].mean()))
    fail[col] = rows
res["failure_breakdown"] = fail
# refit per purpose (attraction weights/beta)
pp = {}
for lv in ("work", "home", "personal", "education"):
    ix = np.where(g.trip_purpose.values == lv)[0]
    if len(ix) < 200: continue
    th, f = fit(D, ix, th0, maxiter=45); pp[lv] = dict(n=int(len(ix)), beta=float(th[0]), w_pop=float(th[1]), w_poi=float(th[2]), nll_refit=float(f / len(ix)), nll_global_params=float(-S["lpt"][ix].mean()))
res["purpose_refit"] = pp; print(json.dumps(pp, indent=0))

# ---- temporal rhythm
hr = pd.to_datetime(g["survey_time"], format="%H:%M:%S", errors="coerce").dt.hour.values
sh = np.bincount(hr[~np.isnan(hr)].astype(int), minlength=24) / np.sum(~np.isnan(hr))
prof = cl[[f"h{h:02d}" for h in range(24)]].sum().values; prof = prof / prof.sum()
from scipy.stats import pearsonr, spearmanr
res["temporal"] = dict(survey_hour_share=sh.tolist(), model_hour_share=prof.tolist(), pearson=float(pearsonr(sh, prof)[0]), spearman=float(spearmanr(sh, prof)[0]),
    survey_am_peak_7_10=float(sh[7:10].sum()), model_am_7_10=float(prof[7:10].sum()), survey_pm_16_20=float(sh[16:20].sum()), model_pm_16_20=float(prof[16:20].sum()),
    survey_share_outside_6_22=float(sh[:6].sum() + sh[22:].sum()), hours_survey_peak=[int(x) for x in np.argsort(-sh)[:4]],
    note="survey_time is the interview timestamp (not necessarily trip start); model profile is the GTFS-based flat alighting, h06-h22 constant")
print(res["temporal"]["pearson"], np.round(sh, 3))
json.dump(res, open(HERE / "results_a1.json", "w"), indent=1)

# ---- figures
fig, ax = plt.subplots(1, 3, figsize=(13, 3.6)); x = np.arange(NB)
ax[0].bar(x - .2, sb * 100, .4, label="survey", yerr=[(sb - ci_s[0]) * 100, (ci_s[1] - sb) * 100], capsize=2); ax[0].bar(x + .2, mb * 100, .4, label="gravity model")
ax[0].bar(x + .2, corr_Mb(S["Mb"], c_full).mean(0) * 100, .4, fill=False, edgecolor="k", label="band-corrected"); ax[0].set_xticks(x); ax[0].set_xticklabels(BLAB, fontsize=7); ax[0].set_ylabel("% of trips"); ax[0].legend(fontsize=7); ax[0].set_title("Trip-length bands")
xs = (np.arange(NH) + .5) * HB; ax[1].plot(xs, np.cumsum(Hs), label="survey"); ax[1].plot(xs, np.cumsum(Hm), label="model"); ax[1].set_xlabel("km"); ax[1].set_title(f"CDF, W1={res['W1_km']:.2f} km"); ax[1].legend(fontsize=7)
ax[2].plot(range(24), sh * 100, "o-", label="survey time"); ax[2].plot(range(24), prof * 100, "s-", label="model alighting"); ax[2].set_xlabel("hour"); ax[2].set_title(f"Hourly profile r={res['temporal']['pearson']:.2f}"); ax[2].legend(fontsize=7)
plt.tight_layout(); plt.savefig(HERE / "fig_length_temporal.png", dpi=130)
