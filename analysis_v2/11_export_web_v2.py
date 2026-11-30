"""Small summary of the v2 results (revealed vs wage capture, heat exposure and its labelled sensitivity) for the web app's Evidence drawer.
Reads analysis_v2/out/*.json, writes web/data/v2.json. Run after 06_montecarlo_v2.py and 10_heat_egress.py."""
import json
O = "analysis_v2/out/"; L = lambda f: json.load(open(O + f))
rv, wg, eg, ht = L("mc_v2_revealed.json"), L("mc_v2_wage.json"), L("revealed_egress.json"), L("heat_sensitivity.json")
blk = lambda m: dict(n_profitable=m["base_n_profitable"], portfolio_p5_p50_p95=[round(v) for v in m["profit_month_p5_p50_p95"]], prob_profit=round(m["prob_portfolio_profit_positive"], 3))
A, S = ht["exposure_all_hubs"], ht["sensitivity"]
pick = lambda d: {k: d[k] for k in ("n_viable", "top20_overlap", "spearman_profit_rank")}
out = dict(n_candidates=ht["n_hubs"], w_prior=0.08, paid_egress_share=eg["paid_egress"]["share"], revealed=blk(rv), wage=blk(wg),
           w_star_best=rv["w_star_best_hub"], w_star_top20_median=rv["w_star_quantiles_top20"]["0.5"],
           heat=dict(n_hubs=ht["n_hubs"], lst_p10=A["lst_mean"]["p10"], lst_p50=A["lst_mean"]["p50"], lst_p90=A["lst_mean"]["p90"], unc=ht["lst_unc_c_mean"],
                     walk_p50=A["walk_min"]["p50"], sun_p50=A["sun_min"]["p50"], shade_p50=A["shade"]["p50"], n_viable=ht["n_viable"], viable_hot=ht["viable_in_hottest_quartile"],
                     viable_cool=ht["viable_in_coolest_quartile"], spearman=ht["spearman_E_vs_profit"], base=pick(S["base"]), b1=pick(S["B1_relative"]["eta_1.0"]),
                     b2=pick(S["B2_absolute_summer_daytime"]["theta_0.5"]), b2y=pick(S["B2_annual_blend_weight_1_6"]["theta_0.5"])))
import pandas as _pd
_R = _pd.read_csv(O + "mc_v2_revealed_draws.csv")
out["mc"] = dict(N=rv["N"], profit_month_p5_p50_p95=[round(v) for v in rv["profit_month_p5_p50_p95"]], prob_portfolio_profit_positive=round(rv["prob_portfolio_profit_positive"], 3),
                 prob_if_w_le_8pct=round(float((_R[_R.d_w <= 0.08].profit_month > 0).mean()), 3), prob_if_w_ge_15pct=round(float((_R[_R.d_w >= 0.15].profit_month > 0).mean()), 3),
                 spearman_with_profit={k: round(v, 3) for k, v in rv["spearman_with_profit"].items()}, hubs_prob_gt_50=rv["hubs_prob_gt_50"], hubs_prob_gt_80=rv["hubs_prob_gt_80"],
                 base_vehicles=rv["base_vehicles_profitable"], base_capex=rv["base_capex_profitable"], base_rides=round(rv["base_rides_profitable"]))
out["milp_sweep"] = [dict(budget=m["budget"], hubs=m["milp_hubs"], milp=round(m["milp_profit"]), greedy_demand=round(m["greedy_demand"]), greedy_throughput=round(m["greedy_throughput"]), random=round(m["random"])) for m in L("milp_v2.json")]
json.dump(out, open("web/data/v2.json", "w"), indent=1); print(json.dumps(out, indent=1))

# Per-zone v2 values for the Explore sliders (web/data/zones.json): demand from revealed paid-egress behaviour at w = 8%.
# The app scales rides linearly in w and by fare^-elasticity, with the same economics as scripts/econ.py.
import sys, pandas as pd
sys.path.insert(0, "scripts")
import econ
V = pd.read_csv(O + "hub_zones_v2_revealed.csv").set_index("x")
zones = json.load(open("web/data/zones.json")); p0 = dict(econ.BASE); p16 = dict(econ.BASE, fare_mult=1.6)
for z in zones:
    r = V.loc[z["id"]]; rd = float(r.rides_day)
    z.setdefault("rides_day_v1", z["rides_day"]); z.setdefault("profit_month_v1", z["profit_month"])
    z["rides_day"] = round(rd, 4); z["ride_km"] = round(float(r.ride_km), 4); z["vehicles"] = int(r.vehicles); z["profit_month"] = round(float(r.profit_month)); z["prob_profit"] = round(float(r.prob_profit), 3)
    z["profit_premium"] = round(econ.zone_econ(rd * 1.6 ** -p0["elasticity"], z["ride_km"], p16)["profit_month"])
    z["breakeven_fare"] = round(float(econ.breakeven_fare(rd, z["ride_km"], p0)), 1)
json.dump(zones, open("web/data/zones.json", "w"), separators=(",", ":"))
print("zones.json: v2 profitable among the", len(zones), "shown:", sum(z["profit_month"] > 0 for z in zones))
