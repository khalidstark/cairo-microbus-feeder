"""Conformal intervals on hub demand, profit and rank (using the size-stratified spatial-block conformal factor from 07a) and on the revealed
paid-egress share (block-level split conformal). Reports where hub rankings are NOT statistically separable."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); sys.path.insert(0, "analysis_v2")
import econ
from sklearn.cluster import KMeans
from trips import load
C = json.load(open("analysis_v2/out/conformal_demand.json")); Z = pd.read_csv("analysis_v2/out/hub_zones_v2_revealed.csv")
p0 = dict(econ.BASE); out = {}
def prof(r, k): return econ.zone_econ(max(r, 0.5), k, p0)["profit_month"]
for alpha, key in ((0.1, "alpha0.1"), (0.2, "alpha0.2")):
    F = C["mondrian_large"][key]["factor"]
    lo = np.array([prof(r / F, k) for r, k in zip(Z.rides_day, Z.ride_km)]); hi = np.array([prof(r * F, k) for r, k in zip(Z.rides_day, Z.ride_km)]); mid = Z.profit_month.values
    n = len(Z); order = np.argsort(-mid); top = order[:20]
    # rank intervals: best possible rank = 1+#hubs whose lower > my upper ; worst = 1+#hubs whose upper > my lower
    best = np.array([1 + (lo > hi[i]).sum() for i in range(n)]); worst = np.array([1 + (hi > lo[i]).sum() - 1 for i in range(n)]) + 1
    conf_in = int((worst[top] <= 20).sum()); conf_out = int(((best > 20) & ~np.isin(np.arange(n), top)).sum())
    top_ovl = float(np.mean([(hi[order[k+1]] >= lo[order[k]]) for k in range(19)]))
    out[key] = dict(demand_factor=F, hubs_robustly_profitable_lower_gt0=int((lo > 0).sum()), hubs_profitable_at_median=int((mid > 0).sum()), hubs_possibly_profitable_upper_gt0=int((hi > 0).sum()),
                    top20_confidently_in_top20=conf_in, top20_not_separable=20 - conf_in, hubs_confidently_outside_top20=conf_out,
                    adjacent_rank_pairs_in_top20_with_overlapping_intervals=top_ovl,
                    best_hub=dict(name=str(Z.name[order[0]]), profit_median=float(mid[order[0]]), lo=float(lo[order[0]]), hi=float(hi[order[0]]), rank_range=[int(best[order[0]]), int(worst[order[0]])]))
    Z[f"profit_lo_{key}"] = lo; Z[f"profit_hi_{key}"] = hi; Z[f"rank_best_{key}"] = best; Z[f"rank_worst_{key}"] = worst
# conformal for the revealed paid-egress share (survey origin blocks of 3 km, >=30 microbus-family trips)
df = load(); m = df[df.core & (df.km > .3) & (df.km < 40) & df.has_micro].copy(); m["paid"] = m["last"].isin({"tuktuk", "taxi", "ride_hailing"}) & (m.nleg >= 2)
m["bx"] = (m.ox // 3000).astype(int); m["by"] = (m.oy // 3000).astype(int)
g = m.groupby(["bx", "by"]).agg(n=("paid", "size"), s=("paid", "mean"), x=("ox", "mean"), y=("oy", "mean")).reset_index(); g = g[g.n >= 30]
g["f"] = KMeans(5, random_state=0, n_init=5).fit_predict(g[["x", "y"]]); glob = m.paid.mean()
res = {"n_blocks": int(len(g)), "global_share": float(glob)}
for alpha in (0.1, 0.2):
    cov = []
    for f in range(5):
        c = g[g.f != f]; t = g[g.f == f]; sc_ = np.abs(c.s - c.s.mean()); q = np.quantile(sc_, min(1, np.ceil((len(sc_) + 1) * (1 - alpha)) / len(sc_)))
        cov.append(float((np.abs(t.s - c.s.mean()) <= q).mean()))
    qa = float(np.quantile(np.abs(g.s - g.s.mean()), min(1, np.ceil((len(g) + 1) * (1 - alpha)) / len(g))))
    res[f"alpha{alpha}"] = dict(heldout_cov_by_fold=cov, mean_cov=float(np.mean(cov)), halfwidth=qa, interval=[float(g.s.mean() - qa), float(g.s.mean() + qa)])
out["paid_egress_share_conformal"] = res
Z.to_csv("analysis_v2/out/hub_zones_v2_revealed_conformal.csv", index=False); json.dump(out, open("analysis_v2/out/conformal_hubs.json", "w"), indent=1); print(json.dumps(out, indent=1))
