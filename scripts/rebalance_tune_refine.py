"""Second tuning pass (training seeds only): the first-pass optimum of threshold / or_mpc sat on the grid edge, so refine.
Updates outputs/rebalance_tuned.json. Demand is SIMULATED."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebalance_common as rc
import cairo_instance as ci, baselines as bl
ROOT = Path(__file__).resolve().parents[1]
inst = ci.load(); train = list(range(16))
logf = open(ROOT / "rl_rebalance/_scratch/tune.log", "a")
def log(s): print(s, flush=True); logf.write(s + "\n"); logf.flush()
res = json.load(open(ROOT / "outputs/rebalance_tuned.json"))
for name, cls, grid in [("threshold", bl.ThresholdPolicy, dict(a=[0.8, 1.0, 1.2, 1.5], La=[1, 2], b=[0, 0.5, 1], hi=[0, 0.25])),
                        ("or_mpc", bl.ORMPCPolicy, dict(H=[2, 3, 4], alpha=[0.0, 0.15], term=[0.0, 0.1, 0.25]))]:
    kw, rows = rc.tune(cls, grid, inst, train, log=log)
    pb = max(r[1] for r in rows)
    res[name]["refined"] = dict(best=kw, profit_best=pb, n_configs=len(rows))
    if pb > res[name]["profit_best"]:
        res[name]["best"], res[name]["profit_best"] = kw, pb
    res[name]["n_configs"] += len(rows)
    log(f"refined {name}: {res[name]}")
json.dump(res, open(ROOT / "outputs/rebalance_tuned.json", "w"), indent=1)
