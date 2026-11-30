"""Baseline policies (generic: depend only on sim.Instance / obs).

API: policy.reset(inst, env); policy.act(obs) -> (B,N,N) array of relocation flows (vehicles i->j this hour).
Policies: NonePolicy, ThresholdPolicy (greedy, grid-searched), MinCostFlowPolicy (rolling hourly target + transportation LP),
ORMPCPolicy (rolling-horizon time-expanded LP with forecast). All receive the SAME information:
the hourly forecast (expected OD rates), the current inventory, and a running demand correction factor obs["corr"].
"""
import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog


def eff_forecast(inst, open_mask):
    """Forecast rates after masking closed hubs (no demand from them; arrivals redirected to nearest open hub)."""
    rates = inst.rates_fc.copy()
    if open_mask.all():
        return rates
    for c in np.where(~open_mask)[0]:
        rates[:, c, :] = 0
        d = inst.dist_km[c].copy()
        d[~open_mask] = 1e9
        t = int(np.argmin(d))
        rates[:, :, t] += rates[:, :, c]
        rates[:, :, c] = 0
    return rates


class NonePolicy:
    name = "none"
    def reset(self, inst, env): self.N = inst.N
    def act(self, obs):
        return np.zeros((obs["avail"].shape[0], self.N, self.N))


class _Base:
    def reset(self, inst, env):
        self.inst = inst
        self.N = inst.N
        self._open_key = None
        p = inst.params
        # van minutes per vehicle moved (loaded leg + deadhead on the road part + load/unload share)
        self.tper = (inst.dist_km / p.van_speed_kmh * 60 * (1 + p.deadhead) + p.van_load_min) / p.van_cap

    def _fc(self, obs):
        om = obs["open"]
        key = om.tobytes()
        if key != self._open_key:
            self._rates = eff_forecast(self.inst, om)
            self._out = self._rates.sum(2)
            self._arr = self._rates.sum(1)
            self._P = self._rates / np.maximum(self._rates.sum(2, keepdims=True), 1e-9)
            self._open_key = key
        return self._rates, self._out, self._arr, self._P


class ThresholdPolicy(_Base):
    """Greedy threshold relocation. need_i = a * corr * (expected departures over next La hours) + b.
    Deficit if inv_i (available + in transit) < need_i; surplus if available_i > need_i*(1+hi) + b.
    Deficit hubs (largest first) are filled from the nearest surplus hubs until the van time budget is used."""
    name = "threshold"
    def __init__(self, a=1.0, La=2, b=1.0, hi=0.5):
        self.a, self.La, self.b, self.hi = a, La, b, hi
    def reset(self, inst, env):
        super().reset(inst, env)
        self.order = np.argsort(inst.dist_km, 1)
    def act(self, obs):
        inst, N = self.inst, self.N
        B = obs["avail"].shape[0]
        _, fo, _, _ = self._fc(obs)
        h = obs["hour"]
        hs = [(h + k) for k in range(self.La) if h + k < 24]
        out = np.zeros((B, N, N))
        for bb in range(B):
            exp_dep = (fo[hs].sum(0) if hs else np.zeros(N)) * obs["corr"][bb]
            need = np.where(obs["open"], self.a * exp_dep + self.b, 0.0)
            inv = obs["avail"][bb] + obs["pending"][bb]
            deficit = np.maximum(need - inv, 0)
            deficit = np.minimum(deficit, np.maximum(inst.cap - inv, 0))
            deficit[~obs["open"]] = 0
            surplus = np.maximum(obs["avail"][bb] - (need * (1 + self.hi) + self.b), 0)
            surplus[~obs["open"]] = 0
            budget, used = inst.budget_min, 0.0
            for j in np.argsort(-deficit):
                if deficit[j] < 0.5:
                    break
                for i in self.order[j]:
                    if i == j or surplus[i] < 1:
                        continue
                    q = int(min(surplus[i], np.ceil(deficit[j])))
                    q = min(q, int((budget - used) / self.tper[i, j]))
                    if q <= 0:
                        continue
                    out[bb, i, j] += q
                    used += q * self.tper[i, j]
                    surplus[i] -= q
                    deficit[j] -= q
                    if deficit[j] < 0.5:
                        break
        return out


class MinCostFlowPolicy(_Base):
    """Existing project logic (07b): min-cost flow between surplus and deficit zones on road distances, in a rolling hourly form.
    Target inventory = fleet share proportional to expected departures in the next La hours (corr-scaled); one step, no dynamics.
    Transportation LP: min sum d_ij x_ij + M*unmet s.t. supply/deficit balance and the van-time budget."""
    name = "mincostflow"
    def __init__(self, La=1, min_res=1):
        self.La, self.min_res = La, min_res
    def act(self, obs):
        inst, N = self.inst, self.N
        B = obs["avail"].shape[0]
        _, fo, _, _ = self._fc(obs)
        h = obs["hour"]
        hs = [h + k for k in range(self.La) if h + k < 24]
        out = np.zeros((B, N, N))
        for bb in range(B):
            w = (fo[hs].sum(0) if hs else np.zeros(N)) + 1e-3
            w = np.where(obs["open"], w, 0)
            inv = obs["avail"][bb] + obs["pending"][bb]
            tgt = np.maximum(self.min_res, w / w.sum() * inv.sum()) * obs["open"]
            tgt = np.minimum(tgt, inst.cap)
            diff = inv - tgt
            S = np.where(diff > 0.5, np.floor(np.minimum(diff, obs["avail"][bb])), 0)
            Dm = np.where(diff < -0.5, np.ceil(-diff), 0)
            si, dj = np.where(S > 0)[0], np.where(Dm > 0)[0]
            if len(si) == 0 or len(dj) == 0:
                continue
            ns, nd = len(si), len(dj)
            c = np.r_[inst.dist_km[np.ix_(si, dj)].ravel(), np.full(nd, 1e3)]      # x (ns*nd), unmet (nd)
            nv = ns * nd + nd
            A1 = sp.kron(sp.eye(ns), np.ones((1, nd)))                              # supply rows
            A1 = sp.hstack([A1, sp.csr_matrix((ns, nd))])
            A2 = sp.hstack([sp.kron(np.ones((1, ns)), sp.eye(nd)), sp.eye(nd)])     # demand rows (equality)
            A3 = sp.hstack([sp.csr_matrix(self.tper[np.ix_(si, dj)].ravel()[None, :]), sp.csr_matrix((1, nd))])
            res = linprog(c, A_ub=sp.vstack([A1, A3]).tocsr(), b_ub=np.r_[S[si], inst.budget_min],
                          A_eq=A2.tocsr(), b_eq=Dm[dj], bounds=(0, None), method="highs")
            if res.status != 0:
                continue
            x = res.x[:ns * nd].reshape(ns, nd)
            out[bb][np.ix_(si, dj)] = np.floor(x + 0.5)
        return out


class ORMPCPolicy(_Base):
    """Rolling-horizon time-expanded LP (model in docs/OR_MODEL_REBALANCING.md). Re-solved every hour from the observed state
    with the forecast (expected rates x corr); only the first hour's moves are executed, rounded to integers."""
    name = "or_mpc"
    def __init__(self, H=4, alpha=0.3, kappa=0.9, gamma=0.5, K=10, term=0.5, use_corr=True):
        self.H, self.alpha, self.kappa, self.gamma, self.K, self.term, self.use_corr = H, alpha, kappa, gamma, K, term, use_corr

    def reset(self, inst, env):
        super().reset(inst, env)
        N, K = self.N, min(self.K, self.N - 1)
        s = set((i, int(j)) for i in range(N) for j in inst.nn[i, :K])
        s |= set((j, i) for i, j in s)
        self.arcs = np.array(sorted(s))
        p = inst.params
        d = inst.dist_km[self.arcs[:, 0], self.arcs[:, 1]]
        self.cost_arc = d / p.van_cap * (1 + p.deadhead) * p.van_cost_km
        self.time_arc = self.tper[self.arcs[:, 0], self.arcs[:, 1]]

    def _solve(self, obs, bb):
        inst, p, N = self.inst, self.inst.params, self.N
        rates, fo, fa, P = self._fc(obs)
        h = obs["hour"]
        Hh = min(self.H, 24 - h)
        corr = obs["corr"][bb] if self.use_corr else 1.0
        A = len(self.arcs)
        ai, aj = self.arcs[:, 0], self.arcs[:, 1]
        ar = np.arange(A)
        per = A + 3 * N                       # x[A], served[N], s_next[N], over[N]
        nv = Hh * per + N                     # + final shortfall[N]
        ix = lambda t: t * per
        isv = lambda t: t * per + A
        isn = lambda t: t * per + A + N
        iov = lambda t: t * per + A + 2 * N
        ish = Hh * per
        c = np.zeros(nv)
        ub = np.full(nv, np.inf)
        s0 = obs["avail"][bb] + obs["pending"][bb]
        op = obs["open"]
        eq = [[], [], []]; beq = []
        ub_ = [[], [], []]; bub = []
        ne = nu = 0
        def put(L, r, cols, vals):
            L[0].extend(r); L[1].extend(cols); L[2].extend(vals)
        nN = np.arange(N)
        for t in range(Hh):
            D = fo[h + t] * corr
            c[ix(t):ix(t) + A] = self.cost_arc
            c[isv(t):isv(t) + N] = -inst.fare * (1 - p.fee)
            c[iov(t):iov(t) + N] = p.overflow_cost_hour * 0.5
            ub[isv(t):isv(t) + N] = D
            ub[ix(t):ix(t) + A] = np.where((~op[ai]) | (~op[aj]), 0, np.inf)
            jj, ii = np.nonzero(P[h + t] > 1e-6)
            pj = P[h + t][jj, ii]
            # dynamics: s_next - s_prev + out - in + served - kappa * sum_j served_j P_ji = 0
            put(eq, ne + nN, isn(t) + nN, np.ones(N))
            if t > 0:
                put(eq, ne + nN, isn(t - 1) + nN, -np.ones(N))
            put(eq, ne + ai, ix(t) + ar, np.ones(A))
            put(eq, ne + aj, ix(t) + ar, -np.ones(A))
            put(eq, ne + nN, isv(t) + nN, np.ones(N))
            put(eq, ne + ii, isv(t) + jj, -self.kappa * pj)
            beq += list(s0) if t == 0 else [0.0] * N
            ne += N
            # availability within the hour: served <= s_prev - out + gamma*in + alpha*kappa*arrivals
            put(ub_, nu + nN, isv(t) + nN, np.ones(N))
            if t > 0:
                put(ub_, nu + nN, isn(t - 1) + nN, -np.ones(N))
            put(ub_, nu + ai, ix(t) + ar, np.ones(A))
            put(ub_, nu + aj, ix(t) + ar, -self.gamma * np.ones(A))
            put(ub_, nu + ii, isv(t) + jj, -self.alpha * self.kappa * pj)
            bub += list(s0) if t == 0 else [0.0] * N
            nu += N
            # moves out <= inventory
            put(ub_, nu + ai, ix(t) + ar, np.ones(A))
            if t > 0:
                put(ub_, nu + nN, isn(t - 1) + nN, -np.ones(N))
            bub += list(s0) if t == 0 else [0.0] * N
            nu += N
            # van time budget
            put(ub_, [nu] * A, ix(t) + ar, self.time_arc)
            bub.append(inst.budget_min)
            nu += 1
            # overflow: s_next - over <= cap
            put(ub_, nu + nN, isn(t) + nN, np.ones(N))
            put(ub_, nu + nN, iov(t) + nN, -np.ones(N))
            bub += list(inst.cap.astype(float))
            nu += N
        tgt = (fo[h + Hh] * corr if h + Hh < 24 else np.zeros(N)) * op
        put(ub_, nu + nN, ish + nN, -np.ones(N))                      # -short - s_H <= -tgt
        put(ub_, nu + nN, isn(Hh - 1) + nN, -np.ones(N))
        bub += list(-tgt)
        nu += N
        c[ish:ish + N] = self.term * inst.fare * (1 - p.fee)
        Aeq = sp.csr_matrix((eq[2], (eq[0], eq[1])), shape=(ne, nv))
        Aub = sp.csr_matrix((ub_[2], (ub_[0], ub_[1])), shape=(nu, nv))
        res = linprog(c, A_ub=Aub, b_ub=np.array(bub), A_eq=Aeq, b_eq=np.array(beq),
                      bounds=np.c_[np.zeros(nv), ub], method="highs")
        return res.x[:A] if res.status == 0 else None

    def act(self, obs):
        B = obs["avail"].shape[0]
        out = np.zeros((B, self.N, self.N))
        for bb in range(B):
            x = self._solve(obs, bb)
            if x is not None:
                out[bb, self.arcs[:, 0], self.arcs[:, 1]] = np.floor(x + 0.5)
        return out
