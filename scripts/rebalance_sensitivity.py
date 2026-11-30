"""Sensitivity of the policy ranking to two ASSUMPTIONS of the simulated demand/operations: the commuter-peak (tidal) strength and the number of vans.
Policies keep the parameters tuned at tidal 3.5 / 4 vans (no re-tuning), 20 held-out base days. Output outputs/rebalance_sensitivity.json. SIMULATED demand."""
import json, sys, time, dataclasses
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebalance_common as rc
import cairo_instance as ci, baselines as bl, rl, sim
ROOT = Path(__file__).resolve().parents[1]
tuned = json.load(open(ROOT / "outputs/rebalance_tuned.json"))
ev = list(range(1000, 1020))
out = {}
def pols(inst):
    p = {"none": bl.NonePolicy(), "threshold": bl.ThresholdPolicy(**tuned["threshold"]["best"]), "mincostflow": bl.MinCostFlowPolicy(**tuned["mincostflow"]["best"]),
         "or_mpc": bl.ORMPCPolicy(**tuned["or_mpc"]["best"]), "rl_hagas": rl.RLPolicy.load(ROOT / "rl_rebalance/models/rl_hagas.pt", inst)}
    return p
cases = [("tidal0", dict(fname="cairo_instance_tidal0.npz"), {}), ("tidal1.5", dict(fname="cairo_instance_tidal1.5.npz"), {}), ("tidal3.5", {}, {})] + \
        [(f"vans{v}", {}, dict(n_vans=v)) for v in (1, 2, 8)]
for name, kw, pp in cases:
    inst = ci.load(params=dataclasses.replace(sim.SimParams(), **pp), **kw)
    out[name] = {}
    for pn, pol in pols(inst).items():
        m, _ = sim.run_episode(inst, pol, ev)
        out[name][pn] = {k: dict(zip(("mean", "lo", "hi"), rc.boot_ci(m[k]))) for k in ("service_rate", "lost_trips", "cost_egp", "reloc_km", "profit_egp")}
    print(name, {p: (round(v["service_rate"]["mean"], 3), round(v["cost_egp"]["mean"])) for p, v in out[name].items()}, flush=True)
json.dump(out, open(ROOT / "outputs/rebalance_sensitivity.json", "w"), indent=1)
