"""Heat exposure of the WALK alternative on every hub's egress legs, and a labelled sensitivity of hub viability to heat.
Fills the hook in docs/OR_MODEL.md section 6. Reads the shared heat product READ-ONLY (/Users/khalid/projects/_shared_data/heat).

What LST is: Landsat 8/9 land-SURFACE temperature, summer (Jun-Sep 2021-25) median, overpass about 10:30-11:30 local.
It is not air temperature and not felt temperature. There is NO Cairo evidence linking heat to walking speed or mode choice,
so nothing here enters the base model: section B is a what-if with ASSUMED response parameters, reported as a sensitivity.

A. Exposure. For each of the 60,136 hub -> destination-cell pairs in the 1.5-3 km band the walk is sampled on the straight line
   (64 points; the network path is unknown, length = Euclid x 1.32 as everywhere in the project) at 1.3 m/s (heat_api speed).
   Hub values are flow-weighted (f2 = base-beta band flow) means over the hub's egress legs.
B. Sensitivity (ASSUMED, no evidence):
   B1 relative   rides_x *= 1 + eta * (E_x / E_mean - 1)          E = degC-minutes above 35 C; mean-preserving, tests RANKING only
   B2 absolute   perceived walk = walk * (1 + theta * u_x), u_x = sun-exposed share x share of path with LST > 45 C;
                 rides_x *= perceived/actual (unit elasticity of capture to perceived walk time, ASSUMED); summer daytime only,
                 annual blend with weight 1/6 (4 summer months x half of rides in daytime heat, ASSUMED).
Outputs: analysis_v2/out/heat_egress_hubs.csv, heat_sensitivity.json; web/data/heat.json (+ heat_lst.png raster overlay)."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); sys.path.insert(0, "/Users/khalid/projects/_shared_data/heat")
import econ, heat_api as h
from common import *
from scipy.stats import spearmanr

NS = 64; SPEED = h.WALK_SPEED_MS
PT = pd.read_parquet(PROC / "pairs_beta_grid.parquet"); cl = pd.read_parquet(PROC / "clusters.parquet")
Z = pd.read_csv("analysis_v2/out/hub_zones_v2_revealed.csv")
PT = PT[PT.x.isin(Z.x)].reset_index(drop=True)
hx, hy = cl.x.values[PT.x.astype(int)], cl.y.values[PT.x.astype(int)]
t = np.linspace(0, 1, NS)[None, :]
X = hx[:, None] + (PT.cx.values - hx)[:, None] * t; Y = hy[:, None] + (PT.cy.values - hy)[:, None] * t

# ---- A. exposure (vectorised version of heat_api.route_exposure; checked against it below)
p50 = h._sample("lst_summer_day_p50_30m.tif", X, Y); p90 = h._sample("lst_summer_day_p90_30m.tif", X, Y)
df, gx0, _ = h._cells()
ci = ((df.x.values - gx0) // h.CELL_M).astype(int); cj = (df.y.values // h.CELL_M).astype(int)
G = np.full((ci.max() + 2, cj.max() - cj.min() + 2), -1, np.int64); G[ci, cj - cj.min()] = np.arange(len(df))
qi = ((X - gx0) // h.CELL_M).astype(int); qj = (Y // h.CELL_M).astype(int) - cj.min()
ok = (qi >= 0) & (qi < G.shape[0]) & (qj >= 0) & (qj < G.shape[1]); k = np.where(ok, G[np.clip(qi, 0, G.shape[0] - 1), np.clip(qj, 0, G.shape[1] - 1)], -1)
def cellcol(c):
    v = np.append(df[c].values.astype("float64"), np.nan); return v[k]
shade = cellcol("shade_total_15h"); unc = cellcol("lst_unc_c")
walk_min = PT.dn.values / SPEED / 60.0
with np.errstate(invalid="ignore"), __import__("warnings").catch_warnings():
    __import__("warnings").simplefilter("ignore")
    P = pd.DataFrame(dict(x=PT.x.astype(int).values, f=PT.f2.values, walk_min=walk_min, coverage=np.isfinite(p50).mean(1),
        lst_mean=np.nanmean(p50, 1), lst_p90_mean=np.nanmean(p90, 1), hot45=np.nanmean(np.where(np.isfinite(p50), p50 > 45, np.nan), 1),
        hot50=np.nanmean(np.where(np.isfinite(p50), p50 > 50, np.nan), 1), shade=np.nanmean(shade, 1), unc=np.nanmean(unc, 1)))
P["sun_min"] = P.walk_min * (1 - P["shade"]); P["E"] = np.nanmean(np.clip(p50 - 35, 0, None), 1) * P.walk_min
# check against the published API on 20 random pairs
from shapely.geometry import LineString
rng = np.random.default_rng(3); chk = []
for i in rng.choice(len(PT), 20, replace=False):
    r = h.route_exposure(LineString([(hx[i], hy[i]), (PT.cx.values[i], PT.cy.values[i])]))
    chk.append((r["lst_p50_mean"] - P.lst_mean[i], r["shade_total_15h"] - P["shade"][i]))
chk = np.abs(np.array(chk, float)); api_check = dict(max_abs_diff_lst_c=float(np.nanmax(chk[:, 0])), max_abs_diff_shade=float(np.nanmax(chk[:, 1])))

def wavg(g, c):
    m = g[c].notna() & (g.f > 0); return np.average(g[c][m], weights=g.f[m]) if m.any() else np.nan
cols = ["walk_min", "lst_mean", "lst_p90_mean", "hot45", "hot50", "shade", "sun_min", "E", "unc", "coverage"]
H = P.groupby("x").apply(lambda g: pd.Series({c: wavg(g, c) for c in cols} | {"n_legs": len(g)}), include_groups=False).reset_index()
H["lst_hub"] = h._sample("lst_summer_day_p50_30m.tif", cl.x.values[H.x], cl.y.values[H.x])
Z = Z.merge(H, on="x", how="left")
Z["viable"] = Z.profit_month > 0
Z["E_q"] = pd.qcut(Z.E.rank(method="first"), 4, labels=False) + 1
Z.to_csv("analysis_v2/out/heat_egress_hubs.csv", index=False)

q = lambda s, p: float(np.nanquantile(s, p))
def dist(s): return dict(p10=q(s, .1), p50=q(s, .5), p90=q(s, .9), cv=float(np.nanstd(s) / np.nanmean(s)))
V, NV = Z[Z.viable], Z[~Z.viable]
out = dict(
    what_lst_is="Landsat 8/9 land-SURFACE temperature, summer median 2021-25, about 10:30 local. Not air temperature, not felt temperature.",
    n_hubs=int(len(Z)), n_pairs=int(len(P)), walk_speed_ms=SPEED, api_check=api_check, coverage_min=float(Z.coverage.min()),
    exposure_all_hubs={c: dist(Z[c]) for c in ["walk_min", "lst_mean", "hot45", "hot50", "shade", "sun_min", "E"]},
    exposure_viable={c: dist(V[c]) for c in ["lst_mean", "hot45", "shade", "sun_min", "E"]},
    exposure_not_viable={c: dist(NV[c]) for c in ["lst_mean", "hot45", "shade", "sun_min", "E"]},
    lst_unc_c_mean=float(Z.unc.mean()),
    spearman_E_vs_profit=float(spearmanr(Z.E, Z.profit_month, nan_policy="omit")[0]), spearman_lst_vs_profit=float(spearmanr(Z.lst_mean, Z.profit_month, nan_policy="omit")[0]),
    spearman_shade_vs_profit=float(spearmanr(Z["shade"], Z.profit_month, nan_policy="omit")[0]),
    viable_in_hottest_quartile=int((V.E_q == 4).sum()), viable_in_coolest_quartile=int((V.E_q == 1).sum()), n_viable=int(len(V)),
    hot_and_viable=[dict(x=int(r["x"]), name=r["name"], profit_month=round(r["profit_month"]), lst_mean=round(r["lst_mean"], 1), sun_min=round(r["sun_min"], 1), shade=round(r["shade"], 3), E=round(r["E"]))
                    for _, r in V[V.E_q == 4].sort_values("E", ascending=False).iterrows()])

# ---- B. sensitivity (ASSUMED response; no Cairo evidence)
p0 = dict(econ.BASE); r0 = Z.rides_day.values; km = Z.ride_km.values
def profit(r): return np.array([econ.zone_econ(a, b, p0)["profit_month"] if a >= .5 else -1e9 for a, b in zip(r, km)])
pr0 = profit(r0); assert abs(pr0 - Z.profit_month.values).max() < 1, "base profit not reproduced"
top0 = set(np.argsort(-pr0)[:20]); rank0 = pd.Series(-pr0).rank().values
def summarise(pr):
    top = set(np.argsort(-pr)[:20]); rk = pd.Series(-pr).rank().values; via = pr > 0
    return dict(n_viable=int(via.sum()), viable_jaccard=float((via & (pr0 > 0)).sum() / max(1, (via | (pr0 > 0)).sum())), top20_overlap=len(top & top0) / 20,
                spearman_profit_rank=float(spearmanr(pr, pr0)[0]), max_rank_shift_in_base_top20=int(np.abs(rk - rank0)[list(top0)].max()),
                top20_profit_month=float(np.sort(pr)[-20:].sum()), best_hub=str(Z.name.values[int(np.argmax(pr))]))
Em = np.average(Z.E.fillna(Z.E.mean()), weights=r0); En = (Z.E.fillna(Z.E.mean()) / Em).values
u = (1 - Z["shade"].fillna(Z["shade"].mean()).values) * Z.hot45.fillna(Z.hot45.mean()).values
sens = dict(note="ASSUMED response parameters. There is no Cairo evidence that heat changes mode choice or walking speed; this is a what-if, not a finding.",
            base=summarise(pr0), u_sun_x_hot45=dist(u), B1_relative={}, B2_absolute_summer_daytime={}, B2_annual_blend_weight_1_6={})
for eta in (0.5, 1.0, 2.0): sens["B1_relative"][f"eta_{eta}"] = summarise(profit(r0 * np.clip(1 + eta * (En - 1), 0.05, None)))
for th in (0.25, 0.5, 1.0):
    m = 1 + th * u
    sens["B2_absolute_summer_daytime"][f"theta_{th}"] = dict(summarise(profit(r0 * m)), rides_uplift_median=float(np.median(m) - 1))
    sens["B2_annual_blend_weight_1_6"][f"theta_{th}"] = dict(summarise(profit(r0 * (1 + (m - 1) / 6))), rides_uplift_median=float(np.median(m - 1) / 6))
# price of fast access with a heat-weighted walk minute, only for survey trips whose best option today is walking the whole way
D = pd.read_parquet("analysis_v2/out/cf_trips.parquet"); T = D[D.has_micro & D.tr3_ok.fillna(False).astype(bool) & D.eb_H200_99_min.notna()].copy()
T["dT"] = T.today_min - T.eb_H200_99_min; T["dC"] = (8 + 1.5 * (T.eb_H200_km / 15 * 60 + 1)) * 0.85 + (T.eb_H200_fare - T.today_fare)
ubar = float(np.average(u, weights=r0)); lam = {}
for th in (0, 0.25, 0.5, 1.0):
    dT = T.dT + np.where(T.today_is_walk.astype(bool), th * ubar * T.today_min, 0.0); f = T[(dT >= 1) & (T.dC > 0)]
    lam[f"theta_{th}"] = dict(median_lambda_egp_per_min=float((f.dC / dT[f.index]).median()), n=int(len(f)), walk_all_way_share=float(f.today_is_walk.mean()))
sens["price_of_fast_access_heat_weighted_walk"] = dict(note="perceived minutes of walk-all-the-way trips inflated by theta x mean u; transit+walk trips unchanged (egress walk minutes not separable)", mean_u=ubar, by_theta=lam)
out["sensitivity"] = sens
json.dump(out, open("analysis_v2/out/heat_sensitivity.json", "w"), indent=1, default=float)

# ---- web exports: per-hub exposure and a small raster overlay (EPSG:3857 so it lines up in the map)
web = {int(r.x): [round(float(r.lst_mean), 1), round(float(r.sun_min), 1), round(float(r["shade"]), 3), round(float(r.E)), int(r.E_q), round(float(r.walk_min), 1)] for _, r in Z.dropna(subset=["E"]).iterrows()}
import rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_bounds
from PIL import Image
m = 9000; b_utm = (cl.x.values[Z.x].min() - m, cl.y.values[Z.x].min() - m, cl.x.values[Z.x].max() + m, cl.y.values[Z.x].max() + m)
with rasterio.open("/Users/khalid/projects/_shared_data/heat/lst_summer_day_p50_30m.tif") as src:
    b3857 = transform_bounds(32636, 3857, *b_utm); res = 140.0
    Wd, Ht = int((b3857[2] - b3857[0]) / res), int((b3857[3] - b3857[1]) / res)
    dst = np.full((Ht, Wd), np.nan, "float32")
    reproject(rasterio.band(src, 1), dst, dst_transform=from_bounds(*b3857, Wd, Ht), dst_crs=3857, resampling=Resampling.average, src_nodata=np.nan, dst_nodata=np.nan)
LO, HI = 34.0, 54.0
stops = np.array([[38, 92, 140], [86, 160, 150], [226, 200, 110], [236, 140, 60], [214, 62, 50], [128, 20, 60]], float)   # cool -> hot, readable on dark and light basemaps
tt = np.clip((dst - LO) / (HI - LO), 0, 1); xi = np.nan_to_num(tt) * (len(stops) - 1); i0 = np.clip(np.floor(xi).astype(int), 0, len(stops) - 2); fr = (xi - i0)[..., None]
rgb = stops[i0] * (1 - fr) + stops[i0 + 1] * fr
img = np.dstack([rgb, np.where(np.isfinite(dst), 255, 0)]).astype("uint8")
Image.fromarray(img, "RGBA").quantize(colors=96, method=Image.Quantize.FASTOCTREE).save(WEB / "heat_lst.png", optimize=True)
bll = transform_bounds(3857, 4326, *b3857)
json.dump(dict(meta=dict(what="Landsat 8/9 land-surface temperature, summer (Jun-Sep 2021-25) median, about 10:30 local. Surface temperature: not air temperature, not felt temperature.",
                         source="GIW26 cairo-heat-walk shared product, 30 m, resampled to about 120 m", lo_c=LO, hi_c=HI, stops=stops.astype(int).tolist(), bounds=[round(v, 5) for v in bll],
                         hub_fields=["lst_mean_c", "sun_exposed_walk_min_15h", "shade_frac_15h", "exposure_degC_min_above_35", "exposure_quartile", "walk_min"],
                         exposure_p10_p50_p90=[round(q(Z.E, .1)), round(q(Z.E, .5)), round(q(Z.E, .9))], lst_p10_p50_p90=[round(q(Z.lst_mean, .1), 1), round(q(Z.lst_mean, .5), 1), round(q(Z.lst_mean, .9), 1)]),
               hubs=web), open(WEB / "heat.json", "w"), separators=(",", ":"))
import os
print(json.dumps({k: v for k, v in out.items() if k != "hot_and_viable"}, indent=1, default=float)); print("hot and viable:", len(out["hot_and_viable"]), [d["name"] for d in out["hot_and_viable"]][:12])
print("raster", img.shape, os.path.getsize(WEB / "heat_lst.png") / 1e3, "kB; heat.json", os.path.getsize(WEB / "heat.json") / 1e3, "kB")
