"""Grouping ablation: hagas (adaptive groups) vs static groups vs share_all vs independent agents.
Same data, same imitation warm start data, same PPO iterations; evaluated on 20 held-out base days. SIMULATED demand.
Usage: python3 scripts/rebalance_ablation.py [ppo_iters]"""
import json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebalance_common as rc
import cairo_instance as ci, rl, sim
ROOT = Path(__file__).resolve().parents[1]
iters = int(sys.argv[1]) if len(sys.argv) > 1 else 60
inst = ci.load()
z = np.load(ROOT / "rl_rebalance/_scratch/bc_data.npz")
data = (z["X"], z["Y"])
ev = list(range(1000, 1020))
out = dict(meta=dict(note="SIMULATED demand; same warm-start data and PPO iterations for every variant", ppo_iters=iters, eval_seeds=[ev[0], ev[-1], len(ev)]), variants={}, per_seed={})
for v in ["hagas", "static", "share_all", "independent"]:
    t = time.time()
    pol, info = rl.train(inst, v, iters=iters, bc_data=data, seed=1, log=lambda s: print(s, flush=True))
    m, _ = sim.run_episode(inst, pol, ev)
    out["variants"][v] = {k: dict(zip(("mean", "lo", "hi"), rc.boot_ci(m[k]))) for k in ("service_rate", "lost_trips", "cost_egp", "reloc_km", "profit_egp")}
    out["variants"][v]["train_seconds"] = time.time() - t
    out["variants"][v]["final_groups"] = int(len(set(info["groups"])))
    out["per_seed"][v] = m["profit_egp"].tolist()
    print(v, {k: round(out["variants"][v][k]["mean"], 3) for k in ("service_rate", "cost_egp")}, f"{time.time()-t:.0f}s", flush=True)
ref = np.array(out["per_seed"]["hagas"])
out["paired_profit_vs_hagas"] = {v: dict(zip(("mean_diff", "lo", "hi"), rc.boot_ci(np.array(out["per_seed"][v]) - ref))) for v in out["per_seed"] if v != "hagas"}
json.dump(out, open(ROOT / "outputs/rebalance_ablation.json", "w"), indent=1)
