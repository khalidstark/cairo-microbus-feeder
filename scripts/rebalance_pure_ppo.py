"""Two reference points for the RL pipeline on the base scenario (SIMULATED demand): (a) pure PPO from scratch (no teacher, 12 min),
(b) imitation warm start only (BC on the stored teacher data, no PPO). Evaluated on the 30 held-out base days. Output outputs/rebalance_rl_refs.json"""
import json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebalance_common as rc
import cairo_instance as ci, rl, sim
ROOT = Path(__file__).resolve().parents[1]
inst = ci.load(); ev = list(range(1000, 1030)); out = {}
z = np.load(ROOT / "rl_rebalance/_scratch/bc_data.npz")
bc, _ = rl.train(inst, "hagas", iters=0, bc_data=(z["X"], z["Y"]), seed=0, log=print)
m, _ = sim.run_episode(inst, bc, ev); out["bc_only"] = {k: dict(zip(("mean", "lo", "hi"), rc.boot_ci(m[k]))) for k in ("service_rate", "lost_trips", "cost_egp", "reloc_km", "profit_egp")}; out["bc_only"]["per_seed_profit"] = m["profit_egp"].tolist()
print("bc_only", out["bc_only"]["service_rate"]["mean"], out["bc_only"]["cost_egp"]["mean"], flush=True)
t = time.time()
pol, info = rl.train(inst, "hagas", minutes=12.0, lr=3e-4, seed=0, log=print, out=str(ROOT / "rl_rebalance/_scratch/pure_ppo.pt"))
m, _ = sim.run_episode(inst, pol, ev); out["pure_ppo"] = {k: dict(zip(("mean", "lo", "hi"), rc.boot_ci(m[k]))) for k in ("service_rate", "lost_trips", "cost_egp", "reloc_km", "profit_egp")}
out["pure_ppo"].update(train_minutes=(time.time() - t) / 60, iters=info["iters"], per_seed_profit=m["profit_egp"].tolist())
print("pure_ppo", out["pure_ppo"]["service_rate"]["mean"], out["pure_ppo"]["cost_egp"]["mean"])
json.dump(out, open(ROOT / "outputs/rebalance_rl_refs.json", "w"), indent=1)
