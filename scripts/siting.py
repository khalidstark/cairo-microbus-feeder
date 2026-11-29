"""Zone siting as an exact MILP (HiGHS): pair-covering facility location.
Variables z_x (X zone open), y_j (Y zone open), w_p in [0,1] (pair p served; needs both ends open).
Objective  max  sum_p w_p r_p m   (m = net EGP per ride after vehicle fixed cost at utilisation u)  - sum fixed zone costs   [profit]
       or  max  sum_p w_p r_p      s.t. capex <= budget                                              [coverage / MCLP]"""
import numpy as np, time
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix
def solve(pairs_x, pairs_y, rides, nx, ny, zfix_x, zfix_y, net_per_ride, mode="profit", budget=None, capex_zone=None, capex_per_ride=0.0, kmax=None, tl=60):
    P = len(rides); n = nx + ny + P
    c = np.zeros(n)
    if mode == "profit":
        c[:nx] = zfix_x; c[nx:nx+ny] = zfix_y; c[nx+ny:] = -rides * net_per_ride     # minimise cost - gain
    else:
        c[nx+ny:] = -rides
    rows = 2 * P + (1 if (mode == "budget" and budget) else 0) + (1 if kmax else 0)
    A = lil_matrix((rows, n)); ub = np.zeros(rows); lb = np.full(rows, -np.inf)
    for p in range(P):
        A[2*p, nx+ny+p] = 1; A[2*p, pairs_x[p]] = -1
        A[2*p+1, nx+ny+p] = 1; A[2*p+1, nx+pairs_y[p]] = -1
    r = 2 * P
    if mode == "budget" and budget:
        A[r, :nx] = capex_zone[0]; A[r, nx:nx+ny] = capex_zone[1]; A[r, nx+ny:] = rides * capex_per_ride; ub[r] = budget; r += 1
    if kmax:
        A[r, :nx] = 1; ub[r] = kmax
    integ = np.r_[np.ones(nx + ny), np.zeros(P)]
    t = time.time()
    res = milp(c, constraints=LinearConstraint(A.tocsr(), lb, ub), integrality=integ, bounds=Bounds(0, 1), options=dict(time_limit=tl, mip_rel_gap=1e-4))
    out = dict(status=res.status, success=res.success, time=time.time() - t, gap=getattr(res, "mip_gap", None), obj=-res.fun if res.x is not None else None)
    if res.x is not None:
        out.update(zx=res.x[:nx] > .5, zy=res.x[nx:nx+ny] > .5, w=res.x[nx+ny:])
    return out
