"""Shared helpers for the rebalancing scripts (generic tuning, bootstrap CIs). Demand is SIMULATED (no Cairo trip records)."""
import itertools, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rl_rebalance"))
import sim


def tune(make_policy, grid, inst, train_seeds, scenario=None, objective="profit_egp", log=None):
    """Grid search on TRAINING seeds only. make_policy(**kw)->policy; grid: dict name->list. Returns best kw, table."""
    keys = list(grid)
    rows = []
    for vals in itertools.product(*[grid[k] for k in keys]):
        kw = dict(zip(keys, vals))
        t = time.time()
        m, _ = sim.run_episode(inst, make_policy(**kw), train_seeds, scenario)
        rows.append((kw, float(m[objective].mean())))
        if log:
            log(f"  {kw} -> {objective}={rows[-1][1]:.1f} ({time.time()-t:.1f}s)")
    best = max(rows, key=lambda r: r[1])
    return best[0], rows


def boot_ci(x, n=4000, seed=0, alpha=0.05):
    """Percentile bootstrap CI of the mean over seeds (paired differences: pass x = a - b)."""
    x = np.asarray(x, float)
    rg = np.random.default_rng(seed)
    idx = rg.integers(0, len(x), (n, len(x)))
    mu = x[idx].mean(1)
    return float(x.mean()), float(np.quantile(mu, alpha / 2)), float(np.quantile(mu, 1 - alpha / 2))
