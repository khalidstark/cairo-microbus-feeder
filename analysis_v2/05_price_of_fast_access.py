"""Price of fast access (APP_183) for Cairo: lambda = extra cost / minutes saved, e-bike feeder vs today's transit+walk, taxi vs transit.
Wage-based value of time from survey income bands (CAPMAS 2023: 205 h/month). Outputs analysis_v2/out/price_of_fast_access.json."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "analysis_v2")
from trips import INC_MID
D = pd.read_parquet("analysis_v2/out/cf_trips.parquet"); tt = pd.read_csv("analysis_v2/out/tomtom_car_sample.csv")
rng = np.random.default_rng(7); out = {}
# ---- car model from real TomTom calls
tt["circ"] = tt.len_m / 1000 / tt.km; tt["kmh"] = tt.len_m / 1000 / (tt.time_s / 3600)
out["tomtom"] = dict(n=len(tt), circ_median=float(tt.circ.median()), kmh_by_dep={k: float(v) for k, v in tt.groupby("dep").kmh.median().items()})
CAR_KMH = tt.groupby("dep").kmh.median().to_dict(); CIRC_CAR = float(tt.circ.median())
dep = np.where(D.hour < 11, "08:00", np.where(D.hour >= 15, "17:30", "13:00"))
car_km = D.km * CIRC_CAR; D["car_min"] = car_km / pd.Series(dep).map(CAR_KMH).values * 60 + 4.0       # +4 min hail/park/walk (ASSUMED)
# White-taxi meter, Cairo governorate tariff of March 2026: EGP 15 flag-fall including the first km, EGP 4 per further km
# (reported by Masrawy, 3 Nov 2026, https://www.masrawy.com/news/news_economy/details/2026/11/3/3072996/). Waiting charges are not in the
# source and are left out, so this is a lower bound; the same article quotes ride-hailing apps at EGP 74-110 for a ~7 km trip (meter: 39),
# i.e. about 1.9-2.8x the meter, reported below as a sensitivity. (Was: the 2019 UberX card 7.25 + 2.7/km + 0.4/min, unscaled.)
D["taxi_fare"] = 15.0 + 4.0 * np.maximum(0.0, car_km - 1.0)
D["tuk_min"] = D.km * 1.32 / 18 * 60 + 3.0; D["tuk_fare"] = 5.0 + 3.0 * D.km * 1.32                  # tuktuk fare ASSUMED (no Cairo source found)
def ebike_fare(km): return (8 + 1.5 * (km / 15 * 60 + 1)) * 0.85
# ---- trip counterfactual (transit users)
T = D[D.has_micro & D.tr3_ok.fillna(False)].copy()
res = {}
res["n_transit_trips"] = len(T)
for K in (1, 3):
    s = D[D.has_micro & D[f"tr{K}_ok"].fillna(False).astype(bool)]
    res[f"transit_K{K}"] = dict(feasible_share=float(D[D.has_micro][f"tr{K}_ok"].fillna(False).astype(bool).mean()), transfer_share=float((s[f"tr{K}_rides"] >= 2).mean()),
        median_min=float(s[f"tr{K}_min"].median()), median_access_m=float(s[f"tr{K}_access_m"].median()), median_walk_m=float(s[f"tr{K}_walk_m"].median()), median_fare=float(s[f"tr{K}_fare"].median()))
res["today"] = dict(median_min=float(T.today_min.median()), walk_whole_way_share=float(T.today_is_walk.mean()), median_walk_min=float(T.t_walk.median()))
# ---- income / VOT with imputation
inc = D.inc_mid.dropna(); wage_hr = lambda m: m / 205.0
def vot_min(frac=0.5):
    w = D.inc_mid.copy(); miss = w.isna(); w[miss] = rng.choice(inc.values, miss.sum()); return frac * wage_hr(w) / 60       # EGP per minute
lam_all = {}; E = {}
for hs in ("H51", "H200", "HALL"):
    for Kc in (1, 3, 99):
        col = f"eb_{hs}_{Kc}_min"; sub = T[T[col].notna()]
        dT = sub.today_min - sub[col]
        e = dict(trips_with_hub_option=float(len(sub) / len(T)), ebike_faster_ge1min=float((dT >= 1).mean()) * len(sub) / len(T), ebike_faster_ge5min=float((dT >= 5).mean()) * len(sub) / len(T),
                 median_dT_min_if_faster=float(dT[dT >= 1].median()) if (dT >= 1).any() else None)
        E[f"{hs}_K{Kc}"] = e
res["ebike_by_hubset_K"] = E
# main scenario: H200, all candidate hubs, eligibility >= 5 min saved, egress >= 0.3 km
for hs in ("H51", "H200", "HALL"):
    s = T[T[f"eb_{hs}_99_min"].notna()].copy(); s["dT"] = s.today_min - s[f"eb_{hs}_99_min"]
    s["dC"] = ebike_fare(s[f"eb_{hs}_km"]) + (s[f"eb_{hs}_fare"] - s.today_fare)
    f = s[(s.dT >= 1) & (s.dC > 0)].copy(); f["lam"] = f.dC / f.dT
    q = f.lam.quantile([.1, .25, .5, .75, .9]).round(3).to_dict()
    vot = vot_min(0.5).loc[f.index]; vot1 = vot_min(1.0).loc[f.index]
    n_all = len(T)
    res[f"lambda_{hs}"] = dict(n=len(f), share_of_transit_trips=len(f) / n_all, lambda_egp_per_min_quantiles={str(k): v for k, v in q.items()}, median_dT=float(f.dT.median()),
        lambda_egp_per_hour_median=float(f.lam.median() * 60), wtp_share_vot50=float((f.lam <= vot).sum() / n_all), wtp_share_vot100=float((f.lam <= vot1).sum() / n_all),
        wtp_share_among_eligible_vot50=float((f.lam <= vot).mean()), wtp_share_among_eligible_vot100=float((f.lam <= vot1).mean()),
        high_value_share=float(((f.dT >= f.dT.quantile(.75)) & (f.lam <= f.lam.quantile(.25))).sum() / n_all))
# VOT distribution
v = vot_min(0.5) * 60; res["vot_egp_per_hour_50pct_wage"] = {str(k): float(x) for k, x in v.quantile([.1, .5, .9, .99]).items()}
res["mean_wage_hr_answered"] = float(wage_hr(inc.mean()))
# ---- car / taxi vs transit
C = D[D.has_micro & D.tr3_ok.fillna(False).astype(bool)].copy(); C["dT"] = C.tr3_min - C.car_min; C["dC"] = C.taxi_fare - C.tr3_fare
c = C[(C.dT >= 1) & (C.dC > 0)]; c = c.assign(lam=c.dC / c.dT)
res["taxi_vs_transit"] = dict(taxi_faster_share=float((C.dT >= 1).mean()), median_dT=float(c.dT.median()), lambda_median_egp_per_min=float(c.lam.median()), lambda_q25_q75=[float(c.lam.quantile(.25)), float(c.lam.quantile(.75))],
        wtp_share_vot50=float((c.lam <= vot_min(.5).loc[c.index]).sum() / len(C)))
# observed taxi/ride-hail/private car takers: are their implied lambdas above the VOT? (revealed value of time check)
car_modes = D[D["mode"].isin(["taxi", "ride_hailing"]) & D.tr3_ok.fillna(False).astype(bool)].copy()
car_modes["dT"] = car_modes.tr3_min - car_modes.car_min; car_modes["dC"] = car_modes.taxi_fare - car_modes.tr3_fare
cm = car_modes[(car_modes.dT >= 1) & (car_modes.dC > 0)]; cm = cm.assign(lam=cm.dC / cm.dT)
res["observed_taxi_takers_lambda_egp_per_min_median"] = float(cm.lam.median()); res["n_observed_taxi_takers"] = int(len(car_modes))
res["observed_taxi_takers_vot_median_egp_per_min"] = float(vot_min(1.0).loc[cm.index].median())
res["taxi_fare_source"] = "White-taxi meter, Cairo tariff of March 2026: 15 EGP incl. first km + 4 EGP/km (Masrawy 2026-11-03); waiting excluded (lower bound)"
for mult in (1.9, 2.8):   # ride-hailing quotes in the same article: 74-110 EGP for a ~7 km trip vs 39 on the meter
    c2 = C.assign(dC=C.taxi_fare * mult - C.tr3_fare); c2 = c2[(c2.dT >= 1) & (c2.dC > 0)]
    k2 = car_modes.assign(dC=car_modes.taxi_fare * mult - car_modes.tr3_fare); k2 = k2[(k2.dT >= 1) & (k2.dC > 0)]
    res[f"ridehail_x{mult}"] = dict(taxi_vs_transit_lambda_median=float((c2.dC / c2.dT).median()), observed_takers_lambda_median=float((k2.dC / k2.dT).median()))
out.update(res); json.dump(out, open("analysis_v2/out/price_of_fast_access.json", "w"), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
