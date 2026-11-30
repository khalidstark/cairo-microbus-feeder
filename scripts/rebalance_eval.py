"""Held-out evaluation of all policies: base / surge / outage, >= 20 seeds, bootstrap CIs, paired differences, replay frames.
ALL CAIRO DEMAND IS SIMULATED (calibrated gravity model; no Cairo trip records).
Outputs: outputs/rebalance_results.json, web/data/rebalance.json
Usage: python3 scripts/rebalance_eval.py [model.pt] [n_seeds]"""
import json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebalance_common as rc
import cairo_instance as ci, baselines as bl, rl, sim
ROOT = Path(__file__).resolve().parents[1]
MODEL = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "rl_rebalance/models/rl_hagas.pt")
NS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
EVAL = list(range(1000, 1000 + NS))
KPIS = ["service_rate", "lost_trips", "reloc_km", "cost_egp", "co2_kg", "profit_egp", "van_hours", "moved", "swaps"]
DISCLAIMER = ("All Cairo demand in this simulator is SIMULATED. Per-hub daily rides come from the revealed-behaviour demand model "
              "(the paid last-leg share observed in the TfC survey times an ASSUMED 8% share won by the feeder; "
              "analysis_v2/out/hub_zones_v2_revealed.csv, 59 hubs), destinations from the gravity model calibrated to TfC survey trips, "
              "and the hourly pattern is an ASSUMED commuter peak shape (the survey's interview times follow interviewer shifts and "
              "cannot give an hourly demand profile). There are no Cairo micromobility trip records; "
              "results show relative policy performance inside the model, not forecasts of real service levels.")

def make_policies(inst):
    tuned = json.load(open(ROOT / "outputs/rebalance_tuned.json"))
    pols = {"none": bl.NonePolicy(), "threshold": bl.ThresholdPolicy(**tuned["threshold"]["best"]),
            "mincostflow": bl.MinCostFlowPolicy(**tuned["mincostflow"]["best"]), "or_mpc": bl.ORMPCPolicy(**tuned["or_mpc"]["best"]),
            "rl_hagas": rl.RLPolicy.load(MODEL, inst)}
    for k, v in pols.items(): v.name = k
    return pols, tuned

def main():
    t0 = time.time()
    inst = ci.load()
    pols, tuned = make_policies(inst)
    scen = ci.scenarios(inst)
    res = dict(meta=dict(disclaimer=DISCLAIMER, eval_seeds=[EVAL[0], EVAL[-1], len(EVAL)], n_hubs=inst.N, fleet=int(inst.fleet0.sum()),
                         tuned=tuned, model=Path(MODEL).name, sim_params=inst.params.__dict__, instance=inst.meta,
                         scenario_defs={k: v for k, v in scen.items()}), scenarios={})
    per = {}      # scen -> policy -> metrics arrays
    runtimes = {}
    for sc, sdef in scen.items():
        per[sc] = {}
        for pn, pol in pols.items():
            t = time.time()
            m, _ = sim.run_episode(inst, pol, EVAL, sdef)
            per[sc][pn] = m
            runtimes[f"{sc}/{pn}"] = time.time() - t
            print(sc, pn, {k: round(float(m[k].mean()), 3) for k in ("service_rate", "lost_trips", "cost_egp")}, f"{time.time()-t:.1f}s", flush=True)
    for sc in scen:
        res["scenarios"][sc] = {}
        for pn in pols:
            m = per[sc][pn]
            ent = dict(kpis={}, kpis_ci={}, kpis_sd={}, paired_vs={})
            for k in KPIS:
                mu, lo, hi = rc.boot_ci(m[k])
                ent["kpis"][k] = mu; ent["kpis_ci"][k] = [lo, hi]; ent["kpis_sd"][k] = float(np.std(m[k], ddof=1))
            for qn in pols:
                if qn == pn: continue
                ent["paired_vs"][qn] = {k: dict(zip(("mean_diff", "lo", "hi"), rc.boot_ci(m[k] - per[sc][qn][k]))) for k in ("service_rate", "lost_trips", "cost_egp", "profit_egp", "reloc_km", "co2_kg")}
            res["scenarios"][sc][pn] = ent
    # representative day per scenario: eval seed whose 'none' lost trips is closest to the scenario median
    web = dict(meta=dict(disclaimer=DISCLAIMER, n_eval_seeds=len(EVAL), kpis_are="mean over eval seeds; kpis_ci = bootstrap 95% CI [lo,hi]; frames = one representative simulated day (same demand for all policies)",
                         sim=dict(n_vans=inst.params.n_vans, van_cap=inst.params.van_cap, steps_per_hour=inst.params.steps_per_hour), source="SIMULATED demand",
                         frames_doc="frames[k]: h = hour 0..23; inv = vehicles per hub (all battery levels) at the END of hour h; lost = lost trips per hub during hour h; moves = [from_hub, to_hub, n] van relocations executed at the START of hour h (after clipping to inventory/van time); hub ids index web hubs[]",
                         scenario_doc=dict(base="typical simulated day with day-to-day noise", surge="x1.8 departures at 5 hubs (def.surge.hubs) 13:00-16:00, not in the forecast", outage="one hub closed all day (def.outage = hub id), its fleet moved to the nearest hub overnight; its demand is lost"),
                         policy_doc=dict(none="no relocation", threshold="greedy threshold rule, grid-searched on training days", mincostflow="rolling hourly min-cost-flow towards demand-proportional targets (earlier project logic)", or_mpc="rolling-horizon time-expanded LP with the demand forecast (docs/OR_MODEL_REBALANCING.md)", rl_hagas="HAGAS-style multi-agent PPO (imitation warm start from or_mpc + PPO); see docs/REBALANCING.md")),
               hubs=[dict(id=i, name=inst.names[i], lon=round(float(inst.lonlat[i, 0]), 5), lat=round(float(inst.lonlat[i, 1]), 5), cap=int(inst.cap[i]), fleet0=int(inst.fleet0[i])) for i in range(inst.N)],
               policies=list(pols), scenarios={})
    for sc, sdef in scen.items():
        lost = per[sc]["none"]["lost_trips"]
        rep = EVAL[int(np.argmin(np.abs(lost - np.median(lost))))]
        web["scenarios"][sc] = {"rep_seed": rep, "def": sdef}
        for pn, pol in pols.items():
            m, env = sim.run_episode(inst, pol, [rep], sdef, record=True)
            fr = [dict(h=f["h"], inv=[int(v) for v in f["inv"]], lost=[round(float(v), 1) for v in f["lost"]], moves=[list(mv) for mv in f["moves"]]) for f in env.frames]
            e = res["scenarios"][sc][pn]
            web["scenarios"][sc][pn] = dict(kpis={k: round(float(e["kpis"][k]), 4) for k in ("service_rate", "lost_trips", "reloc_km", "cost_egp", "co2_kg")},
                                           kpis_ci={k: [round(float(x), 4) for x in e["kpis_ci"][k]] for k in ("service_rate", "lost_trips", "reloc_km", "cost_egp", "co2_kg")},
                                           kpis_day={k: round(float(m[k][0]), 4) for k in ("service_rate", "lost_trips", "reloc_km", "cost_egp", "co2_kg")}, frames=fr)
    res["meta"]["runtimes_s"] = runtimes
    res["meta"]["total_s"] = time.time() - t0
    np.savez_compressed(ROOT / "rl_rebalance/_scratch/per_seed.npz", **{f"{sc}|{pn}|{k}": per[sc][pn][k] for sc in per for pn in per[sc] for k in KPIS})
    json.dump(res, open(ROOT / "outputs/rebalance_results.json", "w"), indent=1)
    json.dump(web, open(ROOT / "web/data/rebalance.json", "w"), separators=(",", ":"))
    print("web json KB", (ROOT / "web/data/rebalance.json").stat().st_size // 1024, f"total {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
