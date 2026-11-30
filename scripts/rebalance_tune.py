"""Fair tuning of the baselines by grid search on TRAINING seeds (0..15) of the BASE scenario (same days RL trains on).
All demand is SIMULATED (no Cairo trip records). Output: outputs/rebalance_tuned.json"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebalance_common as rc
import cairo_instance as ci, baselines as bl
ROOT = Path(__file__).resolve().parents[1]
inst = ci.load()
train = list(range(16))
logf = open(ROOT / "rl_rebalance/_scratch/tune.log", "a")
def log(s): print(s, flush=True); logf.write(s + "\n"); logf.flush()
res = {}
t0 = time.time()
log("threshold"); kw, rows = rc.tune(bl.ThresholdPolicy, dict(a=[0.5, 1, 1.5, 2], La=[1, 2, 3], b=[0, 1, 2], hi=[0, 0.5, 1.0]), inst, train, log=None)
res["threshold"] = dict(best=kw, n_configs=len(rows), profit_best=max(r[1] for r in rows), profit_worst=min(r[1] for r in rows)); log(str(res["threshold"]))
log("mincostflow"); kw, rows = rc.tune(bl.MinCostFlowPolicy, dict(La=[1, 2, 3], min_res=[0, 1, 2]), inst, train, log=log)
res["mincostflow"] = dict(best=kw, n_configs=len(rows), profit_best=max(r[1] for r in rows), profit_worst=min(r[1] for r in rows)); log(str(res["mincostflow"]))
log("or_mpc"); kw, rows = rc.tune(bl.ORMPCPolicy, dict(H=[3, 5], alpha=[0.0, 0.3, 0.6], term=[0.25, 0.75]), inst, train, log=log)
res["or_mpc"] = dict(best=kw, n_configs=len(rows), profit_best=max(r[1] for r in rows), profit_worst=min(r[1] for r in rows)); log(str(res["or_mpc"]))
res["meta"] = dict(train_seeds=train, objective="mean profit_egp on training seeds, base scenario", seconds=time.time() - t0)
json.dump(res, open(ROOT / "outputs/rebalance_tuned.json", "w"), indent=1)
log(f"done {time.time()-t0:.0f}s")

