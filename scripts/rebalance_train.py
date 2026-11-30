"""Train the HAGAS-style multi-agent PPO policy on SIMULATED Cairo training days (no Cairo trip records exist).
Pipeline: (1) DAgger-style imitation warm start from the tuned OR rolling-LP teacher on training days (seeds disjoint from evaluation),
(2) PPO fine-tuning with the simulator reward, keeping the checkpoint with best validation profit (validation seeds 500..511).
Usage: python3 scripts/rebalance_train.py [ppo_minutes]"""
import json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rl_rebalance"))
import cairo_instance as ci, rl, baselines as bl
ROOT = Path(__file__).resolve().parents[1]
mins = float(sys.argv[1]) if len(sys.argv) > 1 else 12.0
inst = ci.load()
tuned = json.load(open(ROOT / "outputs/rebalance_tuned.json"))
teacher = bl.ORMPCPolicy(**tuned["or_mpc"]["best"])
logf = open(ROOT / "rl_rebalance/_scratch/train_hagas.log", "a")
def log(s): print(s, flush=True); logf.write(s + "\n"); logf.flush()
t0 = time.time()
pol, info = rl.train(inst, "hagas", minutes=mins, teacher=teacher, bc_rounds=4, bc_seeds=40, out=str(ROOT / "rl_rebalance/models/rl_hagas.pt"), log=log)
X, Y = info["data"]
np.savez_compressed(ROOT / "rl_rebalance/_scratch/bc_data.npz", X=X, Y=Y)
Path(ROOT / "rl_rebalance/models/train_hagas.json").write_text(json.dumps({k: v for k, v in info.items() if k != "data"}))
log(f"total training wall time {(time.time()-t0)/60:.1f} min")
