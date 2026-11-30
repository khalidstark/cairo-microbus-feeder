"""Exact MILP (HiGHS) for the same hub-siting model the browser solves, used as the optimality reference.
   max  sum_d wm_d u_d - fix * sum_e z_e     u_d <= sum_{e covers d} z_e,  sum z <= cap,
        capex: hubCapex*sum z + vcap*sum w_d u_d <= budget,  z_a + z_b <= 1 within spacing,  z_e = 0 excluded, = 1 locked.
Imports the JS constants through a tiny duplicate (kept in sync; verified by comparing objective values in clipper_bench.py)."""
import numpy as np, json, time, math
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix, csr_matrix, hstack, vstack
CIRC = 1.32
EC = dict(capex=26900, theft=0.10, ops=800, ins=60, overhead=400, reb=2, fee=0.03, zoneOpex=1500, hubCapex=15000, hubLife=36)
W0 = 0.08   # share of paid last-leg riders won at which candidates.json r8 is computed (ASSUMED prior)
DEF = dict(fare=1, capture=W0, elast=1.2, umax=8, life=24, R=400, spacing=0, cap=60, budget=0, mode="profit")
def contrib(km, fare):
    rm = km / 15 * 60 + 1
    return (8 + 1.5 * rm) * 0.85 * fare * (1 - EC["fee"]) - 15 * (km / 30) - 0.1 - EC["reb"]
def Fveh(life): return EC["capex"] / life + EC["capex"] * EC["theft"] / 12 + EC["ops"] + EC["ins"] + EC["overhead"]
class Inst:
    def __init__(self, path):
        r = json.load(open(path)); self.n = len(r)
        self.x = np.array([a["x"] for a in r]); self.y = np.array([a["y"] for a in r]); self.q = np.array([a["r8"] for a in r]) / W0
        self.km = np.array([a["km"] for a in r]); self.raw = r
        from scipy.spatial import cKDTree
        self.tree = cKDTree(np.c_[self.x, self.y]); self._nb = {}
    def pairs(self, r):
        k = round(r)
        if k not in self._nb:
            pr = self.tree.query_pairs(r / CIRC, output_type="ndarray"); self._nb[k] = pr
        return self._nb[k]
def prep(I, **kw):
    p = dict(DEF, **kw); F = Fveh(p["life"])
    w = I.q * p["capture"] * p["fare"] ** (-p["elast"])
    wm = w if p["mode"] == "rides" else w * (30 * contrib(I.km, p["fare"]) - F / p["umax"])
    pos = wm > 0; w = np.where(pos, w, 0.0); wm = np.where(pos, wm, 0.0)
    fix = 0.0 if p["mode"] == "rides" else EC["zoneOpex"] + EC["hubCapex"] / EC["hubLife"]
    return p, w, wm, fix
def solve(I, tl=60, **kw):
    p, w, wm, fix = prep(I, **kw); n = I.n
    pr = I.pairs(p["R"]); a = np.r_[np.arange(n), pr[:, 0], pr[:, 1]]; b = np.r_[np.arange(n), pr[:, 1], pr[:, 0]]   # (e covers d) incl. self
    # u_d - sum_{e covers d} z_e <= 0   rows indexed by d, cols z_e (a=e? symmetric so use a as d, b as e)
    A1 = coo_matrix((np.r_[np.ones(n), -np.ones(len(a))], (np.r_[np.arange(n), a], np.r_[n + np.arange(n), b])), shape=(n, 2 * n)).tocsr()
    rows = [A1]; lo = [np.full(n, -np.inf)]; hi = [np.zeros(n)]
    rows.append(csr_matrix((np.ones(n), (np.zeros(n, int), np.arange(n))), shape=(1, 2 * n))); lo.append([-np.inf]); hi.append([p["cap"]])
    if p["budget"] > 0:
        rows.append(csr_matrix((np.r_[np.full(n, EC["hubCapex"]), (EC["capex"] / p["umax"]) * w], (np.zeros(2 * n, int), np.r_[np.arange(n), n + np.arange(n)])), shape=(1, 2 * n))); lo.append([-np.inf]); hi.append([p["budget"]])
    if p["spacing"] > 0:
        sp = I.pairs(p["spacing"])
        if len(sp):
            m = len(sp); rows.append(coo_matrix((np.ones(2 * m), (np.r_[np.arange(m), np.arange(m)], np.r_[sp[:, 0], sp[:, 1]])), shape=(m, 2 * n)).tocsr()); lo.append(np.full(m, -np.inf)); hi.append(np.ones(m))
    A = vstack(rows).tocsr(); c = np.r_[np.full(n, fix), -wm]
    lb = np.zeros(2 * n); ub = np.r_[np.ones(n), np.ones(n)]
    for e in kw.get("excluded", []) or []: ub[e] = 0
    for e in kw.get("locked", []) or []: lb[e] = 1
    t = time.time()
    res = milp(c, constraints=LinearConstraint(A, np.concatenate(lo), np.concatenate(hi)), integrality=np.r_[np.ones(n), np.zeros(n)], bounds=Bounds(lb, ub), options=dict(time_limit=tl, mip_rel_gap=1e-6))
    dt = time.time() - t
    if res.x is None: return dict(obj=None, time=dt, status=res.status)
    sel = np.flatnonzero(res.x[:n] > .5)
    return dict(obj=float(-res.fun), sel=sel.tolist(), time=dt, gap=getattr(res, "mip_gap", None), status=int(res.status), n=len(sel), rides=float(np.sum(w[np.unique(np.r_[sel, np.concatenate([[b_ for a_, b_ in zip(a, b) if b_ in set(sel)][:0]])]) ]) * 0) if False else None)
