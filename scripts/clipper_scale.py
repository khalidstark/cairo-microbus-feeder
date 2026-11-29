"""Scaling experiment: tile the real 994-candidate instance onto a grid of disjoint copies (60 km apart) up to ~60k candidates (the CLIPPER paper's scale)."""
import json, subprocess, sys, numpy as np, clipper_milp as M
from common import *
raw = json.load(open(WEB/"candidates.json")); res = []; tmp = "/private/tmp/claude-501/-Users-khalid-Downloads/0f972ab7-65c2-4d40-98cc-eef08f56f6ef/scratchpad/tile.json"
for copies in [1, 4, 16, 60]:
    side = int(np.ceil(np.sqrt(copies))); T = []
    for c in range(copies):
        for r in raw: T.append(dict(r, x=r["x"] + (c % side) * 60000, y=r["y"] + (c // side) * 60000))
    json.dump(T, open(tmp, "w")); cap = 60 * copies
    o = json.loads(subprocess.run(["node", "clipper_scale.js", tmp, str(cap)], capture_output=True, text=True, check=True).stdout)
    I = M.Inst(tmp); m = M.solve(I, tl=120, cap=cap, spacing=500)
    o["milp"] = dict(obj=m["obj"], s=m["time"], gap=m["gap"], status=m["status"]); res.append(o); print(json.dumps(o), flush=True)
json.dump(res, open(OUT/"clipper_scaling.json", "w"), indent=1)
