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
json.dump(out, open("web/data/v2.json", "w"), indent=1); print(json.dumps(out, indent=1))
