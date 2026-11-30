"""Figures for the rebalancing study. All demand is SIMULATED (no Cairo trip records) and every figure says so."""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "rl_rebalance/figs"; FIG.mkdir(exist_ok=True)
res = json.load(open(ROOT / "outputs/rebalance_results.json"))
web = json.load(open(ROOT / "web/data/rebalance.json"))
POL = ["none", "threshold", "mincostflow", "or_mpc", "rl_hagas"]
LAB = {"none": "No rebalancing", "threshold": "Threshold (tuned)", "mincostflow": "Min-cost flow", "or_mpc": "OR rolling LP", "rl_hagas": "RL (HAGAS-style)"}
COL = {"none": "#9a9a9a", "threshold": "#d9a441", "mincostflow": "#5b8fb9", "or_mpc": "#2a6f4e", "rl_hagas": "#b5483a"}
SCN = ["base", "surge", "outage"]
CAP = "SIMULATED demand (59 hubs, revealed-behaviour model with an assumed share won and an assumed commuter peak; no Cairo trip records)."
BARS = " Error bars: bootstrap 95% CI over {n} held-out days."
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25, "figure.dpi": 130})
n = res["meta"]["eval_seeds"][2]

def foot(fig, extra="", bars=True):
    fig.text(0.01, 0.005, CAP + (BARS.format(n=n) if bars else "") + extra, fontsize=7, color="#555")

# 1 KPI bars
kp = [("service_rate", "Service rate (%)", 100), ("lost_trips", "Lost trips per day", 1), ("cost_egp", "Total cost (EGP/day)", 1), ("reloc_km", "Van km per day", 1), ("co2_kg", "Net CO2 (kg/day, negative = saving)", 1)]
fig, axs = plt.subplots(len(kp), 3, figsize=(11, 11), sharey="row")
for r, (k, t, sc_) in enumerate(kp):
    for c, s in enumerate(SCN):
        ax = axs[r, c]
        for i, p in enumerate(POL):
            e = res["scenarios"][s][p]
            m, (lo, hi) = e["kpis"][k] * sc_, [v * sc_ for v in e["kpis_ci"][k]]
            ax.bar(i, m, color=COL[p], yerr=[[m - lo], [hi - m]], capsize=3)
        ax.set_xticks(range(len(POL))); ax.set_xticklabels([LAB[p].split(" (")[0].replace("No rebalancing", "None").replace("OR rolling LP", "OR-MPC").replace("RL", "RL") for p in POL], rotation=25, fontsize=7)
        if r == 0: ax.set_title(s)
        if c == 0: ax.set_ylabel(t)
        if k == "service_rate": ax.set_ylim(70, 100)
fig.suptitle("Rebalancing policies on held-out simulated days", y=0.995)
fig.tight_layout(rect=(0, 0.015, 1, 0.99)); foot(fig); fig.savefig(FIG / "fig1_kpis.png"); plt.close(fig)

# 2 paired differences forest (cost): each policy vs or_mpc and rl vs others
fig, axs = plt.subplots(1, 3, figsize=(11, 3.4), sharey=True)
pairs = [("rl_hagas", "or_mpc"), ("rl_hagas", "mincostflow"), ("rl_hagas", "threshold"), ("rl_hagas", "none"), ("or_mpc", "mincostflow"), ("or_mpc", "none")]
for c, s in enumerate(SCN):
    ax = axs[c]
    for i, (a, b) in enumerate(pairs):
        d = res["scenarios"][s][a]["paired_vs"][b]["cost_egp"]
        ax.errorbar(d["mean_diff"], i, xerr=[[d["mean_diff"] - d["lo"]], [d["hi"] - d["mean_diff"]]], fmt="o", color=COL[a], capsize=3)
    ax.axvline(0, color="k", lw=0.8)
    ax.set_yticks(range(len(pairs))); ax.set_yticklabels([f"{LAB[a].split(' (')[0]} - {LAB[b].split(' (')[0]}" for a, b in pairs], fontsize=7)
    ax.set_title(s, fontsize=9); ax.set_xlabel("paired cost difference, EGP/day (<0: first policy cheaper)", fontsize=7)
fig.tight_layout(rect=(0, 0.04, 1, 1)); foot(fig, extra=" Paired bootstrap on identical demand days."); fig.savefig(FIG / "fig2_paired_cost.png"); plt.close(fig)

# 3 training curve + ablation
tc = ROOT / "rl_rebalance/models/train_hagas.json"
if tc.exists():
    sys.path.insert(0, str(ROOT / "rl_rebalance"))
    import cairo_instance as ci, baselines as bl, sim
    inst = ci.load(); tuned = json.load(open(ROOT / "outputs/rebalance_tuned.json"))
    vs = list(range(500, 512))
    ref = {n_: float(sim.run_episode(inst, pol, vs)[0]["profit_egp"].mean()) for n_, pol in [("none", bl.NonePolicy()), ("or_mpc", bl.ORMPCPolicy(**tuned["or_mpc"]["best"])), ("mincostflow", bl.MinCostFlowPolicy(**tuned["mincostflow"]["best"]))]}
    info = json.load(open(tc)); cv = info["curve"]
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.4))
    vv = [(c["t"] / 60, c["val_profit"]) for c in cv if "val_profit" in c]
    ax[0].plot([a_ for a_, _ in vv], [b_ for _, b_ in vv], "o-", ms=3, color=COL["rl_hagas"], label="RL after imitation start (validation days)")
    ax[0].axhline(info["bc"]["val_profit_start"], color="#caa", ls=":", label="imitation warm start only")
    for pn in ref: ax[0].axhline(ref[pn], color=COL[pn], ls="--", label=LAB[pn] + " (same days)")
    ax[0].set_xlabel("PPO fine-tuning minutes"); ax[0].set_ylabel("profit EGP/day (12 validation days)"); ax[0].legend(fontsize=6.5)
    x = [c["t"] / 60 for c in cv]; w = 8
    sm = lambda y: np.convolve(y, np.ones(w) / w, mode="valid")
    ax[1].plot(x[w - 1:], sm([c["profit"] for c in cv]), color=COL["rl_hagas"]); ax[1].set_xlabel("PPO fine-tuning minutes"); ax[1].set_ylabel("profit EGP/day (training batch, noisy)")
    fig.tight_layout(rect=(0, 0.04, 1, 1)); foot(fig, bars=False, extra=" Training and validation days are disjoint from the evaluation days."); fig.savefig(FIG / "fig3_training.png"); plt.close(fig)
ab = ROOT / "outputs/rebalance_ablation.json"
if ab.exists():
    A = json.load(open(ab))
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.4))
    names = list(A["variants"])
    for j, (k, t) in enumerate([("service_rate", "Service rate (%)"), ("cost_egp", "Total cost (EGP/day)")]):
        sc_ = 100 if k == "service_rate" else 1
        for i, v in enumerate(names):
            m, lo, hi = [A["variants"][v][k][q] * sc_ for q in ("mean", "lo", "hi")]
            ax[j].bar(i, m, yerr=[[m - lo], [hi - m]], capsize=3, color=COL["rl_hagas"] if v == "hagas" else "#c9a39c")
        ax[j].set_xticks(range(len(names))); ax[j].set_xticklabels(names, rotation=20, fontsize=8); ax[j].set_ylabel(t)
        if k == "service_rate": ax[j].set_ylim(70, 100)
    fig.suptitle("Grouping ablation (same training budget, base scenario, held-out days)", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95)); foot(fig); fig.savefig(FIG / "fig4_ablation.png"); plt.close(fig)

# 5 day timeline: lost trips per hour and vehicles moved per hour, base + surge
fig, axs = plt.subplots(2, 2, figsize=(11, 5.4), sharex=True)
for c, s in enumerate(["base", "surge"]):
    for p in POL:
        fr = web["scenarios"][s][p]["frames"]
        axs[0, c].plot([f["h"] for f in fr], np.cumsum([sum(f["lost"]) for f in fr]), color=COL[p], label=LAB[p])
        axs[1, c].plot([f["h"] for f in fr], [sum(m[2] for m in f["moves"]) for f in fr], color=COL[p])
    axs[0, c].set_title(f"{s} (representative simulated day, seed {web['scenarios'][s]['rep_seed']})", fontsize=9)
    axs[1, c].set_xlabel("hour of day")
axs[0, 0].set_ylabel("cumulative lost trips"); axs[1, 0].set_ylabel("vehicles relocated per hour")
axs[0, 0].legend(fontsize=7)
fig.tight_layout(rect=(0, 0.03, 1, 1)); foot(fig, bars=False, extra=" One representative simulated day, identical demand for all policies."); fig.savefig(FIG / "fig5_day_timeline.png"); plt.close(fig)

# 6 map of net daily flows (or_mpc vs rl) on base day
hubs = web["hubs"]
fig, axs = plt.subplots(1, 3, figsize=(12, 4.3), sharex=True, sharey=True)
lon = np.array([h["lon"] for h in hubs]); lat = np.array([h["lat"] for h in hubs])
for ax, p in zip(axs, ["none", "or_mpc", "rl_hagas"]):
    fr = web["scenarios"]["base"][p]["frames"]
    lost = np.sum([f["lost"] for f in fr], 0)
    ax.scatter(lon, lat, s=20 + 25 * lost, c=lost, cmap="Reds", edgecolor="#444", lw=0.4, zorder=3)
    F = {}
    for f in fr:
        for a, b, q in f["moves"]: F[(a, b)] = F.get((a, b), 0) + q
    mx = max(F.values()) if F else 1
    for (a, b), q in F.items():
        ax.annotate("", xy=(lon[b], lat[b]), xytext=(lon[a], lat[a]), arrowprops=dict(arrowstyle="->", color=COL[p], lw=0.4 + 2.2 * q / mx, alpha=0.6), zorder=2)
    ax.set_title(f"{LAB[p]}", fontsize=9); ax.set_aspect(1 / np.cos(np.radians(30)))
fig.suptitle("Base day: lost trips per hub (circle size/colour) and daily relocation flows (arrows)", fontsize=9); fig.tight_layout(rect=(0, 0.04, 1, 0.96)); foot(fig, bars=False, extra=" Hub positions are real (design B); flows are simulated."); fig.savefig(FIG / "fig6_map_flows.png"); plt.close(fig)
print("figures written", sorted(p.name for p in FIG.glob("*.png")))
