"""Compare JS solvers (greedy, CLIPPER K=2..16, +swap polish) against the exact MILP on the same scenarios. Writes outputs/clipper_benchmark.json and web/data/milp_lattice.json."""
import json, sys, numpy as np, clipper_milp as M
from common import *
js = json.load(open(sys.argv[1])); I = M.Inst(WEB/"candidates.json")
rows = []
for r in js:
    s = {k: v for k, v in r["s"].items() if k != "tag"}; m = M.solve(I, **s)
    if m["obj"] is None or m["obj"] <= 1: continue
    rows.append(dict(tag=r["s"]["tag"], s=s, milp=m["obj"], milp_ms=m["time"] * 1000, milp_sel=m.get("sel"), gap_milp=m["gap"], greedy=r["greedy"], clip=r["clip"], solve=r["solve"]))
def stat(sel, key):
    g = np.array([100 * (1 - key(r) / r["milp"]) for r in sel]); return dict(mean=float(g.mean()), p95=float(np.percentile(g, 95)), max=float(g.max()), min=float(g.min()))
out = {}
for tag in ["lattice", "random"]:
    sel = [r for r in rows if r["tag"] == tag]
    o = dict(n=len(sel), milp_ms_mean=float(np.mean([r["milp_ms"] for r in sel])), milp_ms_max=float(np.max([r["milp_ms"] for r in sel])),
             greedy_gap_pct=stat(sel, lambda r: r["greedy"]["obj"]), greedy_ms_mean=float(np.mean([r["greedy"]["ms"] for r in sel])), greedy_evals_mean=float(np.mean([r["greedy"]["evals"] for r in sel])))
    for K in [2, 4, 8, 16]:
        k = f"K{K}"
        o[k] = dict(gap_pct=stat(sel, lambda r: r["clip"][k]["obj"]), polish_gap_pct=stat(sel, lambda r: r["clip"][k]["polObj"]), ms_mean=float(np.mean([r["clip"][k]["ms"] for r in sel])),
                    evals_mean=float(np.mean([r["clip"][k]["evals"] for r in sel])), expansions_mean=float(np.mean([r["clip"][k]["expansions"] for r in sel])),
                    speedup_vs_greedy_time=float(np.mean([r["greedy"]["ms"] for r in sel]) / np.mean([r["clip"][k]["ms"] for r in sel])),
                    evals_reduction=float(np.mean([r["greedy"]["evals"] for r in sel]) / np.mean([r["clip"][k]["evals"] for r in sel])))
    o["app_solve"] = dict(gap_pct=stat(sel, lambda r: r["solve"]["obj"]), ms_mean=float(np.mean([r["solve"]["ms"] for r in sel])), ms_max=float(np.max([r["solve"]["ms"] for r in sel])),
                          frac_optimal=float(np.mean([r["solve"]["obj"] >= r["milp"] * (1 - 1e-6) for r in sel])))
    out[tag] = o
json.dump(out, open(OUT/"clipper_benchmark.json", "w"), indent=1)
# lattice table for the web app: key -> exact objective, n, selected ids, ms
lat = {}
for r in rows:
    if r["tag"] != "lattice": continue
    s = r["s"]; key = f'{s["spacing"]}|{s["cap"]}|{s["fare"]}|{s["capture"]}|{int(s["budget"])}'
    lat[key] = dict(o=round(r["milp"], 1), n=len(r["milp_sel"]), sel=r["milp_sel"], ms=round(r["milp_ms"], 1), g=round(r["greedy"]["obj"], 1), c=round(r["solve"]["obj"], 1))
json.dump(lat, open(WEB/"milp_lattice.json", "w"), separators=(",", ":"))
print(json.dumps(out, indent=1)); import os; print(os.path.getsize(WEB/"milp_lattice.json") / 1e3, "kB")
