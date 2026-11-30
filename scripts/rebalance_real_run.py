"""Real-data sanity benchmark (Citi Bike NYC, Jan 2024) of the generic rebalancing simulator + baselines + HAGAS-style RL.
Stages:  python3 scripts/rebalance_real_run.py tune|train|eval|all [ppo_minutes]
REAL: trips (time, origin/destination, coordinates, duration). ASSUMED: capacities, fleet, vans, costs (see rl_rebalance/realdata/real_instance.py).
Outputs: outputs/rebalance_real_results.json, rl_rebalance/figs/real_*.png, rl_rebalance/realdata/{tuned.json,rl_real.pt,train.log}"""
import json, sys, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
RD = ROOT / "rl_rebalance/realdata"
sys.path.insert(0, str(ROOT / "rl_rebalance")); sys.path.insert(0, str(RD)); sys.path.insert(0, str(ROOT / "scripts"))
import sim, baselines as bl, rl, real_instance as ri
import rebalance_common as rc

FLEET_MAIN = 0.15
TRAIN_SEEDS = list(range(16))
KPIS = ["service_rate", "lost_trips", "reloc_km", "cost_egp", "profit_egp", "van_hours", "moved"]
logf = open(RD / "train.log", "a")
def log(s): print(s, flush=True); logf.write(s + "\n"); logf.flush()


def tune():
    tr, te, cnt = ri.build(FLEET_MAIN)
    t0 = time.time(); out = {}
    for name, cls, grid in [("threshold", bl.ThresholdPolicy, dict(a=[0.5, 1, 1.5, 2], La=[1, 2, 3], b=[0, 1, 2], hi=[0, 0.5, 1.0])),
                            ("mincostflow", bl.MinCostFlowPolicy, dict(La=[1, 2, 3], min_res=[0, 1, 2])),
                            ("or_mpc", bl.ORMPCPolicy, dict(H=[3, 5], alpha=[0.0, 0.3, 0.6], term=[0.25, 0.75]))]:
        kw, rows = rc.tune(cls, grid, tr, TRAIN_SEEDS, log=None)
        out[name] = dict(best=kw, n_configs=len(rows), profit_best=max(r[1] for r in rows), profit_worst=min(r[1] for r in rows))
        log(f"tuned {name}: {kw}  best {out[name]['profit_best']:.0f} worst {out[name]['profit_worst']:.0f}  t={time.time()-t0:.0f}s")
    out["meta"] = dict(train_seeds=TRAIN_SEEDS, objective="mean profit on resampled TRAIN days (Jan 1-24)", seconds=time.time() - t0)
    json.dump(out, open(RD / "tuned.json", "w"), indent=1)


def train(minutes):
    tr, te, cnt = ri.build(FLEET_MAIN)
    tuned = json.load(open(RD / "tuned.json"))
    teacher = bl.ORMPCPolicy(**tuned["or_mpc"]["best"])
    t0 = time.time()
    pol, info = rl.train(tr, "hagas", minutes=minutes, teacher=teacher, bc_rounds=3, bc_seeds=24, out=str(RD / "rl_real.pt"), log=log)
    info.pop("data", None)
    info["wall_min"] = (time.time() - t0) / 60
    json.dump({k: v for k, v in info.items()}, open(RD / "train_info.json", "w"))
    log(f"total training wall time {info['wall_min']:.1f} min")


def policies(inst, tuned, with_rl=True):
    p = {"none": bl.NonePolicy(), "threshold": bl.ThresholdPolicy(**tuned["threshold"]["best"]),
         "mincostflow": bl.MinCostFlowPolicy(**tuned["mincostflow"]["best"]), "or_mpc": bl.ORMPCPolicy(**tuned["or_mpc"]["best"])}
    if with_rl:
        p["rl_hagas"] = rl.RLPolicy.load(str(RD / "rl_real.pt"), inst)
    for k, v in p.items(): v.name = k
    return p


def replay(inst, cnt, pols, nseed=3):
    """Replay the REAL hourly trips of each held-out day (demand = observed trips). Returns per policy: dict kpi -> (n_days, nseed)."""
    res = {pn: {k: np.zeros((len(ri.TEST_DAYS), nseed)) for k in KPIS} for pn in pols}
    for di, d in enumerate(ri.TEST_DAYS):
        demand = np.repeat(cnt[d][None].astype(np.int64), nseed, 0)
        seeds = [3000 + 10 * di + s for s in range(nseed)]
        for pn, pol in pols.items():
            m, _ = sim.run_episode(inst, pol, seeds, None, demand=demand)
            for k in KPIS: res[pn][k][di] = m[k]
    return res


def ci_tab(arr_by_day, ref=None):
    """arr (n_days,nseed) -> bootstrap over days of per-day means."""
    x = arr_by_day.mean(1)
    mu, lo, hi = rc.boot_ci(x)
    return dict(mean=mu, lo=lo, hi=hi)


def evaluate():
    tr, te, cnt = ri.build(FLEET_MAIN)
    tuned = json.load(open(RD / "tuned.json"))
    pols = policies(te, tuned)
    t0 = time.time(); R = dict(meta={}, replay={}, resampled={}, sensitivity={}, per_day={})
    log("== replay of real held-out days"); rep = replay(te, cnt, pols)
    for pn in pols:
        R["replay"][pn] = {k: ci_tab(rep[pn][k]) for k in KPIS}
        R["per_day"][pn] = {k: rep[pn][k].mean(1).tolist() for k in KPIS}
        log(f"{pn}: " + ", ".join(f"{k}={R['replay'][pn][k]['mean']:.3f}" for k in ("service_rate", "lost_trips", "reloc_km", "cost_egp")))
    R["replay_paired_vs_or_mpc"] = {pn: {k: dict(zip(("mean_diff", "lo", "hi"), rc.boot_ci(rep[pn][k].mean(1) - rep["or_mpc"][k].mean(1))))
                                          for k in ("service_rate", "lost_trips", "cost_egp", "reloc_km")} for pn in pols if pn != "or_mpc"}
    R["replay_paired_rl_vs_threshold"] = {k: dict(zip(("mean_diff", "lo", "hi"), rc.boot_ci(rep["rl_hagas"][k].mean(1) - rep["threshold"][k].mean(1))))
                                          for k in ("service_rate", "lost_trips", "cost_egp", "reloc_km")}
    log("== resampled held-out demand (Poisson around real held-out days)")
    seeds = list(range(1000, 1042)); rs = {}
    for pn, pol in pols.items():
        m, _ = sim.run_episode(te, pol, seeds); rs[pn] = m
        R["resampled"][pn] = {k: dict(zip(("mean", "lo", "hi"), rc.boot_ci(m[k]))) for k in KPIS}
        log(f"{pn}: " + ", ".join(f"{k}={R['resampled'][pn][k]['mean']:.3f}" for k in ("service_rate", "lost_trips", "reloc_km", "cost_egp")))
    R["resampled_paired_vs_or_mpc"] = {pn: {k: dict(zip(("mean_diff", "lo", "hi"), rc.boot_ci(rs[pn][k] - rs["or_mpc"][k])))
                                             for k in ("service_rate", "lost_trips", "cost_egp", "reloc_km")} for pn in pols if pn != "or_mpc"}
    log("== sensitivity to the ASSUMED initial fleet (replay; same tuned params / same RL model, no retraining)")
    for ff in (0.10, 0.30):
        tr2, te2, cnt2 = ri.build(ff); p2 = policies(te2, tuned); r2 = replay(te2, cnt2, p2)
        R["sensitivity"][str(ff)] = {pn: {k: ci_tab(r2[pn][k]) for k in ("service_rate", "lost_trips", "reloc_km", "cost_egp")} for pn in p2}
        log(f"fleet_frac {ff}: " + "; ".join(f"{pn} sr={R['sensitivity'][str(ff)][pn]['service_rate']['mean']:.4f} cost={R['sensitivity'][str(ff)][pn]['cost_egp']['mean']:.0f}" for pn in p2))
    ti = json.load(open(RD / "train_info.json"))
    R["meta"] = dict(source="Citi Bike NYC 2024-01 trip data (REAL trips); capacities/fleet/van params ASSUMED", n_regions=tr.N, train_days="2024-01-01..24",
                     test_days="2024-01-25..31 (Thu..Wed, incl. Sat 27 / Sun 28)", test_day_trips=cnt[ri.TEST_DAYS].sum((1, 2, 3)).tolist(),
                     fleet_frac_main=FLEET_MAIN, fleet_total=int(tr.fleet0.sum()), cap_total=int(tr.cap.sum()), sim_params=tr.params.__dict__,
                     tuned=tuned, rl_train=dict(ppo_minutes=ti["minutes"], wall_min=ti["wall_min"], iters=ti["iters"], bc_seconds=ti["bc"]["seconds"],
                                                val_profit_start=ti["bc"]["val_profit_start"], best_val_profit=ti["best_val_profit"]),
                     replay_episodes="7 days x 3 seeds; CI = bootstrap over days", resampled_episodes=len(seeds), eval_seconds=time.time() - t0)
    json.dump(R, open(ROOT / "outputs/rebalance_real_results.json", "w"), indent=1)
    np.savez_compressed(RD / "per_episode.npz", **{f"replay|{pn}|{k}": rep[pn][k] for pn in pols for k in KPIS}, **{f"resampled|{pn}|{k}": rs[pn][k] for pn in pols for k in KPIS})
    figures(R, tr, te, cnt, ti)
    log(f"eval done {time.time()-t0:.0f}s")


def figures(R, tr, te, cnt, ti):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pn = list(R["replay"]); col = dict(none="#888", threshold="#e69f00", mincostflow="#56b4e9", or_mpc="#009e73", rl_hagas="#cc3311")
    FIG = ROOT / "rl_rebalance/figs"; FIG.mkdir(exist_ok=True)
    # 1 bars with CI
    fig, ax = plt.subplots(1, 4, figsize=(15, 3.6))
    for a, (k, t) in zip(ax, [("service_rate", "service rate"), ("lost_trips", "lost trips / day"), ("reloc_km", "van km / day"), ("cost_egp", "total cost, USD / day")]):
        for sec, off, hatch in (("replay", -0.2, ""), ("resampled", 0.2, "//")):
            for i, p in enumerate(pn):
                d = R[sec][p][k]; mu = d["mean"]; lo = d["lo"]; hi = d["hi"]
                a.bar(i + off, mu, 0.38, color=col[p], hatch=hatch, alpha=0.9 if sec == "replay" else 0.55, yerr=[[mu - lo], [hi - mu]], capsize=2, ecolor="k")
        a.set_xticks(range(len(pn))); a.set_xticklabels([p.replace("_", "\n") for p in pn], fontsize=8); a.set_title(t, fontsize=10)
        if k == "service_rate": a.set_ylim(0.9, 1.003)
    fig.suptitle("Citi Bike Jan 2024, 50 regions, held-out days: solid = replayed real trips, hatched = resampled demand (95% CI)", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / "real_kpis.png", dpi=140); plt.close(fig)
    # 2 per-day lost trips
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
    days = ["Thu 25", "Fri 26", "Sat 27", "Sun 28", "Mon 29", "Tue 30", "Wed 31"]
    for p in pn:
        ax[0].plot(days, R["per_day"][p]["lost_trips"], "o-", color=col[p], label=p)
        ax[1].plot(days, R["per_day"][p]["cost_egp"], "o-", color=col[p], label=p)
    ax[0].set_yscale("symlog", linthresh=10); ax[0].set_title("lost trips per held-out day (replay)"); ax[1].set_title("cost per held-out day, USD (replay)"); ax[0].legend(fontsize=8)
    for a in ax: a.tick_params(axis="x", labelsize=8)
    fig.tight_layout(); fig.savefig(FIG / "real_per_day.png", dpi=140); plt.close(fig)
    # 3 map
    dep = cnt[ri.TRAIN_DAYS].sum((0, 3)).sum(0); arr = cnt[ri.TRAIN_DAYS].sum((0, 2)).sum(0)
    net = (arr - dep) / (arr + dep)
    fig, ax = plt.subplots(figsize=(4.8, 6.2))
    sc = ax.scatter(tr.lonlat[:, 0], tr.lonlat[:, 1], s=dep / dep.max() * 400 + 8, c=net, cmap="coolwarm", vmin=-0.2, vmax=0.2, edgecolor="k", linewidth=0.4)
    plt.colorbar(sc, label="(arrivals - departures) / total, train days"); ax.set_aspect(1 / np.cos(np.radians(40.75)))
    ax.set_title("50 regions (size = departures)", fontsize=9); ax.set_xlabel("lon"); ax.set_ylabel("lat")
    fig.tight_layout(); fig.savefig(FIG / "real_map.png", dpi=140); plt.close(fig)
    # 4 training curve
    cv = ti["curve"]; fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))
    ax[0].plot([c["it"] for c in cv], [c["profit"] for c in cv]); ax[0].set_title("PPO train-episode profit (USD)"); ax[0].set_xlabel("iteration")
    vv = [(c["it"], c["val_profit"]) for c in cv if "val_profit" in c]
    ax[1].plot(*zip(*vv), "o-"); ax[1].axhline(ti["bc"]["val_profit_start"], ls="--", c="gray", label="after imitation start"); ax[1].set_title("validation profit (resampled train days)"); ax[1].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(FIG / "real_training.png", dpi=140); plt.close(fig)
    # 5 hourly demand profile weekday vs weekend
    fig, ax = plt.subplots(figsize=(5.5, 3.2))
    wk = [d for d in range(31) if d % 7 not in (5, 6)]; we = [d for d in range(31) if d % 7 in (5, 6)]
    ax.plot(cnt[wk].sum((2, 3)).mean(0), label="weekday"); ax.plot(cnt[we].sum((2, 3)).mean(0), label="weekend"); ax.legend(); ax.set_xlabel("hour"); ax.set_title("trips per hour (all 50 regions)", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / "real_hourly.png", dpi=140); plt.close(fig)


if __name__ == "__main__":
    st = sys.argv[1]; mins = float(sys.argv[2]) if len(sys.argv) > 2 else 18.0
    if st in ("tune", "all"): tune()
    if st in ("train", "all"): train(mins)
    if st in ("eval", "all"): evaluate()
