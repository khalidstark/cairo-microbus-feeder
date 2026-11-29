"""REVEALED-PREFERENCE evidence from the TfC OD survey: multi-leg mode chains record the egress mode after microbus/bus.
Share of microbus-family trips whose LAST leg is tuktuk / taxi / ride-hail (paid motorised egress) vs explicit walk vs nothing recorded.
Bootstrap CIs, by income / trip length / purpose, and a logit of paid egress on income and trip length."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "analysis_v2")
from trips import load
from sklearn.linear_model import LogisticRegression
df = load(); df = df[df.core & (df.km > 0.3) & (df.km < 40)]
m = df[df.has_micro & (df.nleg >= 1)].copy()
# egress after a transit leg: last leg differs from the transit mode and chain has >=2 legs
PAID = {"tuktuk", "taxi", "ride_hailing"}
m["paid_egress"] = m["last"].isin(PAID) & (m.nleg >= 2)
m["walk_egress"] = (m["last"] == "walk") & (m.nleg >= 2)
m["paid_access"] = m["first"].isin(PAID) & (m.nleg >= 2)
m["kband"] = pd.cut(m.km, [0, 3, 5, 8, 12, 20, 40])
rng = np.random.default_rng(0)
def boot(x):
    b = [x.values[rng.integers(0, len(x), len(x))].mean() for _ in range(500)]; return [float(v) for v in np.percentile(b, [2.5, 97.5])]
out = dict(n_microbus_family=len(m))
for c in ["paid_egress", "walk_egress", "paid_access"]:
    out[c] = dict(share=float(m[c].mean()), ci95=boot(m[c]))
out["tuktuk_last"] = float((m["last"] == "tuktuk").mean())
for key in ["kband", "income", "purpose"]:
    g = m.groupby(key, observed=True).agg(n=("paid_egress", "size"), paid_egress=("paid_egress", "mean"), walk_egress=("walk_egress", "mean"))
    out["by_" + key] = {str(k): dict(n=int(r.n), paid_egress=float(r.paid_egress), walk_egress=float(r.walk_egress)) for k, r in g.iterrows()}
# income imputation: answered bands only
ans = m[m.inc_mid.notna()]; out["income_answered_n"] = len(ans); out["income_answered_share"] = len(ans) / len(m)
ans = ans.assign(lw=np.log(ans.inc_mid), lk=np.log(ans.km))
X = ans[["lw", "lk"]].values; y = ans.paid_egress.values
lr = LogisticRegression(C=100).fit(X, y); out["logit_paid_egress"] = dict(coef_logwage=float(lr.coef_[0][0]), coef_logkm=float(lr.coef_[0][1]), icpt=float(lr.intercept_[0]))
# bootstrap of the income slope
sl = []
for _ in range(200):
    i = rng.integers(0, len(ans), len(ans)); sl.append(LogisticRegression(C=100).fit(X[i], y[i]).coef_[0][0])
out["logit_paid_egress"]["coef_logwage_ci95"] = [float(v) for v in np.percentile(sl, [2.5, 97.5])]
# hourly VOT table: CAPMAS 2023 average 205 working h/month; value of time = share x hourly wage
tab = {k: v / 205 for k, v in __import__("trips").INC_MID.items()}; out["hourly_wage_by_band_egp"] = tab
inc_dist = ans.income.value_counts(normalize=True).to_dict(); out["income_dist_answered"] = inc_dist
json.dump(out, open("analysis_v2/out/revealed_egress.json", "w"), indent=1); print(json.dumps(out, indent=1))
