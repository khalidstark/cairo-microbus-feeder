"""Generic vectorised rebalancing simulator (numpy). No Cairo-specific code here.

See README_API.txt for the documented API. All demand in the Cairo instance is SIMULATED (see cairo_instance.py).

Model summary
- N regions (hubs / stations). B independent environments (seeds) are simulated in one batch.
- Time: dt = 60/steps_per_hour minutes (default 15 min). A day = 24 h. Decisions (relocation) are hourly.
- Vehicles: per region, integer counts per battery level k = 0..K-1 (k = 0: empty, unusable until swapped).
- Demand: Poisson trips per (origin, destination) pair per step, rate = hourly OD rate / steps_per_hour
  x day factor x origin factor (log-normal day-to-day noise => over-dispersed counts) x scenario modifiers.
  The demand tensor of a whole day is drawn from the seed ALONE (common random numbers across policies).
- A trip needs an available (level >= 1) vehicle at its origin; otherwise it is lost. Served trips move a vehicle
  to the destination region after `trip_lag` steps, draining battery. Vehicles above `cap` pay an overflow cost.
- Vans relocate vehicles between regions: fractional van loads (multi-stop consolidation), time budget
  n_vans*60 min per hour, km and cost counted with a deadhead factor. Moved vehicles arrive after a lag.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
import numpy as np


@dataclass
class SimParams:
    steps_per_hour: int = 4
    n_vans: int = 4
    van_cap: int = 12
    van_speed_kmh: float = 20.0
    van_load_min: float = 5.0          # load+unload minutes per van-load
    van_cost_km: float = 12.0          # EGP per van km
    deadhead: float = 1.0              # extra km factor (return leg); van_km = loaded_km * (1+deadhead)
    goodwill: float = 5.0              # EGP per lost trip on top of the lost fare
    swap_cost: float = 15.0            # EGP per battery swap
    battery: bool = True
    n_levels: int = 4
    range_km: float = 30.0
    swap_cap_step: int = 1             # swaps per hub per step
    overflow_cost_hour: float = 1.0    # EGP per vehicle above cap per hour
    day_sigma: float = 0.15            # log-normal sigma of the city-wide day factor
    hub_sigma: float = 0.15            # log-normal sigma of the per-origin day factor
    noise: bool = True
    # CO2 (assumptions, see docs/REBALANCING.md)
    co2_van_km: float = 0.25           # kg per van km (diesel van)
    co2_ebike_km: float = 0.012        # kg per e-bike km (0.78 kg/kWh x ~0.015 kWh/km)
    co2_displaced_pkm: float = 0.04    # kg per displaced passenger-km (microbus/taxi/walk mix)
    fee: float = 0.03


@dataclass
class Instance:
    """Arbitrary rebalancing instance.
    names: list[str] (N); lonlat (N,2); cap (N,) int; fleet0 (N,) int initial inventory
    rates: (24,N,N) or (D,24,N,N) hourly OD trip rates (trips/hour, mean) -- or realised counts if params.noise False
    rates_fc: (24,N,N) forecast the policies may use (default: mean of rates over days)
    dist_km: (N,N) van road distance; trip_km: (N,N) rider distance (battery); trip_lag: (N,N) int steps >= 1
    fare: (N,) EGP revenue per served trip starting at region i
    """
    names: list
    lonlat: np.ndarray
    cap: np.ndarray
    fleet0: np.ndarray
    rates: np.ndarray
    dist_km: np.ndarray
    trip_km: np.ndarray
    fare: np.ndarray
    trip_lag: np.ndarray = None
    rates_fc: np.ndarray = None
    params: SimParams = field(default_factory=SimParams)
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        self.cap = np.asarray(self.cap, int)
        self.fleet0 = np.asarray(self.fleet0, int)
        self.rates = np.asarray(self.rates, float)
        if self.rates.ndim == 3:
            self.rates = self.rates[None]
        N = len(self.names)
        assert self.rates.shape[1:] == (24, N, N), self.rates.shape
        if self.rates_fc is None:
            self.rates_fc = self.rates.mean(0)
        if self.trip_lag is None:
            self.trip_lag = np.ones((N, N), int)
        self.trip_lag = np.maximum(1, np.asarray(self.trip_lag, int))
        self.dist_km = np.asarray(self.dist_km, float)
        self.trip_km = np.asarray(self.trip_km, float)
        self.fare = np.asarray(self.fare, float)
        self.N = N
        # derived
        self.fc_out = self.rates_fc.sum(2)   # (24,N) expected departures per hour
        self.fc_arr = self.rates_fc.sum(1)   # (24,N) expected trip arrivals per hour
        p = self.params
        # van move time (min) per vehicle-load leg and lag in steps
        self.move_min = self.dist_km / p.van_speed_kmh * 60.0 + p.van_load_min       # loaded leg incl. load/unload
        self.move_lag = np.maximum(1, np.ceil(self.move_min / (60.0 / p.steps_per_hour))).astype(int)
        self.budget_min = p.n_vans * 60.0
        # neighbour lists (k nearest by van distance), used by RL and sparsified OR arcs
        d = self.dist_km + np.eye(N) * 1e9
        self.nn = np.argsort(d, 1)

    def van_time_min(self, moves):
        """Van minutes used by moves (...,N,N): fractional loads, loaded leg + deadhead on the road part."""
        p = self.params
        loads = moves / p.van_cap
        return (loads * (self.dist_km / p.van_speed_kmh * 60.0 * (1 + p.deadhead) + p.van_load_min)).sum((-1, -2))

    def van_km(self, moves):
        p = self.params
        return ((moves / p.van_cap) * self.dist_km * (1 + p.deadhead)).sum((-1, -2))


def _take_by_level(inv, n, rng):
    """Remove n (B,N) vehicles uniformly at random from levels>=1 of inv (B,N,K). Returns taken (B,N,K) ints."""
    B, N, K = inv.shape
    taken = np.zeros_like(inv)
    pool = inv[..., 1:].sum(-1)
    rem = np.minimum(n, pool)
    for k in range(K - 1, 0, -1):
        c = inv[..., k]
        if k == 1:
            t = rem
        else:
            other = pool - c
            t = rng.hypergeometric(c, other, rem)
        taken[..., k] = t
        rem = rem - t
        pool = pool - c
    return taken


class RebalEnv:
    """Batch of B days. Gym-like: obs = reset(seeds, scenario); obs, rew, done, info = step(moves)."""

    def __init__(self, inst: Instance, B: int = 8, H: int = 6, record: bool = False):
        self.inst = inst
        self.p = inst.params
        self.B = B
        self.N = inst.N
        self.H = H
        self.record = record
        self.K = self.p.n_levels if self.p.battery else 1
        self.sph = self.p.steps_per_hour

    # ------------------------------------------------------------------ reset
    def reset(self, seeds, scenario=None, demand=None):
        """seeds: list of B ints. scenario: None | dict(surge=dict(hubs, hours=(h0,h1), mult), outage=hub_index)."""
        inst, p, B, N, K = self.inst, self.p, self.B, self.N, self.K
        seeds = list(seeds)
        assert len(seeds) == B
        self.seeds = seeds
        self.scenario = scenario or {}
        sph = self.sph
        T = 24 * sph
        self.T = T
        # open mask / redirect for outage
        self.open = np.ones(N, bool)
        self.R = np.eye(N)
        out = self.scenario.get("outage")
        if out is not None:
            self.open[out] = False
            d = inst.dist_km[out].copy()
            d[~self.open] = 1e9
            tgt = int(np.argmin(d))
            self.R[out, out] = 0
            self.R[out, tgt] = 1
            self.redirect = tgt
        mult = np.ones((24, N))
        sg = self.scenario.get("surge")
        if sg is not None:
            h0, h1 = sg["hours"]
            for h in sg["hubs"]:
                mult[h0:h1, h] = sg["mult"]
        self.surge_mult = mult
        # demand draw from the seed alone (common random numbers)
        D = np.zeros((B, T, N, N), np.int16)
        self.fday = np.ones(B)
        for b, s in enumerate(seeds):
            rg = np.random.default_rng([int(s), 7919])
            day = rg.integers(inst.rates.shape[0])
            fd = 1.0
            fh = np.ones(N)
            if p.noise:
                fd = math.exp(rg.normal(0, p.day_sigma) - p.day_sigma ** 2 / 2)
                fh = np.exp(rg.normal(0, p.hub_sigma, N) - p.hub_sigma ** 2 / 2)
            self.fday[b] = fd
            lam = inst.rates[day] * (fd * fh[:, None])[None] * mult[:, :, None]       # (24,N,N)
            lam = np.repeat(lam, sph, 0) / sph                                     # (T,N,N)
            raw = rg.poisson(lam)
            D[b] = raw
        if demand is not None:     # realised hourly counts (B,24,N,N): spread over the steps of each hour (multinomial)
            demand = np.asarray(demand)
            for b, s in enumerate(seeds):
                rg = np.random.default_rng([int(s), 31337])
                for h in range(24):
                    D[b, h * sph:(h + 1) * sph] = np.moveaxis(rg.multinomial(demand[b, h].astype(np.int64), np.full(sph, 1.0 / sph)), -1, 0)
        if out is not None:
            self.closed_demand = D[:, :, out, :].sum((1, 2)).astype(float)   # trips lost because hub closed
            D[:, :, out, :] = 0
        else:
            self.closed_demand = np.zeros(B)
        self.Dm = D
        self.rng = np.random.default_rng([int(seeds[0]), 104729, B])
        # state
        self.inv = np.zeros((B, N, K), int)
        f0 = inst.fleet0.copy()
        if out is not None:
            f0[self.redirect] += f0[out]
            f0[out] = 0
        self.inv[:, :, K - 1] = f0[None]
        self.L = int(max(inst.trip_lag.max(), inst.move_lag.max())) + 2
        self.pipe = np.zeros((B, self.L, N, K), int)
        self.t = 0
        self.h = 0
        z = lambda: np.zeros(B)
        self.m = dict(served=z(), lost=z(), demand=z(), van_km=z(), van_min=z(), moved=z(), swaps=z(), overflow_vh=z(), revenue=z(),
                      ride_km=z(), lost_fare=z())
        self.hour_dem = np.zeros((B, N))
        self.hour_lost = np.zeros((B, N))
        self.cum_obs = np.zeros(B)
        self.cum_fc = np.zeros(B)
        self.frames = []
        return self._obs()

    # ------------------------------------------------------------------ obs
    def _obs(self):
        inst, B, N = self.inst, self.B, self.N
        h = self.h
        hs = (np.arange(h, h + self.H)) % 24
        valid = (np.arange(h, h + self.H) < 24).astype(float)
        fc_out = np.broadcast_to((inst.fc_out[hs] * valid[:, None])[None], (B, self.H, N)).copy()
        fc_arr = np.broadcast_to((inst.fc_arr[hs] * valid[:, None])[None], (B, self.H, N)).copy()
        pend = self.pipe.sum((1, 3))
        avail = self.inv[..., 1:].sum(-1) if self.K > 1 else self.inv[..., 0]
        corr = np.clip((self.cum_obs + 5.0) / (self.cum_fc + 5.0), 0.5, 2.0)
        return dict(hour=h, inv=self.inv.copy(), avail=avail, total=self.inv.sum(-1), pending=pend, cap=inst.cap, open=self.open.copy(),
                    last_dem=self.hour_dem.copy(), last_lost=self.hour_lost.copy(), fc_out=fc_out, fc_arr=fc_arr, corr=corr,
                    fleet0=inst.fleet0)

    # ------------------------------------------------------------------ moves
    def _clip_moves(self, moves):
        inst, p, B, N, K = self.inst, self.p, self.B, self.N, self.K
        m = np.floor(np.asarray(moves, float) + 1e-9)
        m = np.maximum(m, 0)
        idx = np.arange(N)
        m[:, idx, idx] = 0
        m[:, ~self.open, :] = 0
        m[:, :, ~self.open] = 0
        avail = self.inv[..., 1:].sum(-1) if K > 1 else self.inv[..., 0]
        row = m.sum(2)
        sc = np.where(row > 0, np.minimum(1.0, avail / np.maximum(row, 1e-9)), 1.0)
        m = np.floor(m * sc[:, :, None] + 1e-9)
        # destination room (soft cap respected by vans)
        room = np.maximum(inst.cap[None] - self.inv.sum(-1) - self.pipe.sum((1, 3)), 0)
        col = m.sum(1)
        sc = np.where(col > 0, np.minimum(1.0, room / np.maximum(col, 1e-9)), 1.0)
        m = np.floor(m * sc[:, None, :] + 1e-9)
        # van time budget
        tm = inst.van_time_min(m)
        for _ in range(3):
            over = tm > inst.budget_min + 1e-9
            if not over.any():
                break
            sc = np.where(over, inst.budget_min / np.maximum(tm, 1e-9) * 0.999, 1.0)
            m = np.floor(m * sc[:, None, None] + 1e-9)
            tm = inst.van_time_min(m)
        return m.astype(int)

    def _apply_moves(self, m):
        inst, p, B, N, K = self.inst, self.p, self.B, self.N, self.K
        out_n = m.sum(2)
        taken = _take_by_level(self.inv, out_n, self.rng)                       # (B,N,K)
        self.inv -= taken
        frac = taken / np.maximum(out_n, 1)[..., None]                          # (B,N,K)
        for lag in np.unique(inst.move_lag[m.sum(0) > 0]) if m.any() else []:
            mask = (inst.move_lag == lag)[None]
            ml = m * mask                                                       # (B,N,N)
            A = np.einsum("bij,bik->bjk", ml.astype(float), frac)               # expected arrivals by dest, level
            tot = ml.sum(1)                                                     # (B,N)
            self._schedule(lag, tot, A)
        self.m["moved"] += m.sum((1, 2))
        km = inst.van_km(m)
        mins = inst.van_time_min(m)
        self.m["van_km"] += km
        self.m["van_min"] += mins
        return km

    def _schedule(self, lag, tot, A):
        """Add `tot` (B,N) vehicles arriving in `lag` steps with level distribution proportional to A (B,N,K)."""
        B, N, K = self.B, self.N, self.K
        s = A.sum(-1, keepdims=True)
        pv = np.where(s > 0, A / np.maximum(s, 1e-12), 0.0)
        pv[..., K - 1] += np.where(s[..., 0] > 0, 0.0, 1.0)
        pv = pv / pv.sum(-1, keepdims=True)
        arr = self.rng.multinomial(np.rint(tot).astype(np.int64), pv)
        slot = (self.t + lag) % self.L
        self.pipe[:, slot] += arr

    # ------------------------------------------------------------------ step
    def step(self, moves=None):
        """Apply hourly relocation `moves` (B,N,N) (flows i->j, vehicles), then simulate the hour.
        Returns obs, agent_reward (B,N), done, info."""
        inst, p, B, N, K = self.inst, self.p, self.B, self.N, self.K
        before = {k: v.copy() for k, v in self.m.items()}
        mv_list = []
        if moves is None:
            moves = np.zeros((B, N, N))
        m = self._clip_moves(moves)
        km = self._apply_moves(m)
        if self.record:
            mv_list = [[(int(i), int(j), int(m[0, i, j])) for i, j in zip(*np.nonzero(m[0]))]]
        reloc_cost_b = km * p.van_cost_km
        hour_dem = np.zeros((B, N)); hour_lost = np.zeros((B, N)); hour_srv_rev = np.zeros((B, N)); hour_extra = np.zeros((B, N))
        # relocation cost attributed half to source and half to destination region
        rc_i = (m / p.van_cap * inst.dist_km * (1 + p.deadhead) * p.van_cost_km)
        hour_extra += 0.5 * (rc_i.sum(2) + rc_i.sum(1))
        h = self.h
        for sub in range(self.sph):
            t = self.t
            slot = t % self.L
            self.inv += self.pipe[:, slot]
            self.pipe[:, slot] = 0
            # swaps
            if p.battery and K > 1:
                sw = np.minimum(self.inv[..., 0], p.swap_cap_step)
                self.inv[..., 0] -= sw
                self.inv[..., K - 1] += sw
                self.m["swaps"] += sw.sum(1)
                hour_extra += sw * p.swap_cost
            # overflow cost
            over = np.maximum(self.inv.sum(-1) - inst.cap[None], 0)
            ov = over * (p.overflow_cost_hour / self.sph)
            hour_extra += ov
            self.m["overflow_vh"] += over.sum(1) / self.sph
            # demand
            d = self.Dm[:, t].astype(int)                                       # (B,N,N)
            Di = d.sum(2)
            avail = self.inv[..., 1:].sum(-1) if K > 1 else self.inv[..., 0]
            s_i = np.minimum(Di, avail)
            lost_i = Di - s_i
            pv = np.where(Di[..., None] > 0, d / np.maximum(Di, 1)[..., None], 0.0)
            pv[..., 0] += (Di == 0)                                             # dummy to keep valid pvals
            s_ij = self.rng.multinomial(s_i, pv)
            if K > 1:
                taken = _take_by_level(self.inv, s_i, self.rng)
            else:
                taken = s_i[..., None].copy()
            self.inv -= taken
            frac = taken / np.maximum(s_i, 1)[..., None]
            # arrivals grouped by lag; battery drain
            if K > 1:
                pdrop = np.minimum(1.0, inst.trip_km / (p.range_km / K))       # (N,N)
            for lag in np.unique(inst.trip_lag):
                mask = (inst.trip_lag == lag)
                sl = s_ij * mask[None]
                if not sl.any():
                    continue
                sl_to = np.einsum("bij,jk->bik", sl.astype(float), self.R) if self.R is not None else sl
                tot = sl_to.sum(1)
                if K > 1:
                    pd_ = pdrop * mask
                    A = np.zeros((B, N, K))
                    # origin->dest level mix: stay/drop split per origin, destination weights by trip share
                    w_stay = np.einsum("bij,ij->bij", sl.astype(float), 1 - pd_)
                    w_drop = np.einsum("bij,ij->bij", sl.astype(float), pd_)
                    w_stay = np.einsum("bij,jk->bik", w_stay, self.R)
                    w_drop = np.einsum("bij,jk->bik", w_drop, self.R)
                    A += np.einsum("bjd,bjk->bdk", w_stay, frac)                # stay at same level (j here = origin)
                    fr_dn = np.concatenate([frac[..., 1:], np.zeros((B, N, 1))], -1)
                    fr_dn[..., 0] += frac[..., 0]                               # level 0 cannot drop further (unused)
                    A += np.einsum("bjd,bjk->bdk", w_drop, fr_dn)
                else:
                    A = tot[..., None].astype(float)
                self._schedule(lag, tot, A)
            hour_dem += Di
            hour_lost += lost_i
            serv = s_i
            hour_srv_rev += serv * inst.fare[None]
            self.m["served"] += serv.sum(1)
            self.m["lost"] += lost_i.sum(1)
            self.m["demand"] += Di.sum(1)
            self.m["revenue"] += (serv * inst.fare[None]).sum(1)
            self.m["lost_fare"] += (lost_i * inst.fare[None]).sum(1)
            self.m["ride_km"] += np.einsum("bij,ij->b", s_ij.astype(float), inst.trip_km)
            self.t += 1
        self.h += 1
        self.hour_dem, self.hour_lost = hour_dem, hour_lost
        self.cum_obs += hour_dem.sum(1)
        self.cum_fc += inst.fc_out[h].sum() * np.ones(B)
        # per-agent reward (EGP): revenue after fee - goodwill*lost - relocation/swap/overflow share
        agent_r = hour_srv_rev * (1 - p.fee) - hour_lost * p.goodwill - hour_extra   # EGP per region, hour
        done = self.h >= 24
        info = dict(hour=h)
        if self.record:
            info["frame"] = dict(h=h, inv=self.inv.sum(-1)[0].tolist(), lost=hour_lost[0].tolist(), moves=mv_list[0] if mv_list else [])
            self.frames.append(info["frame"])
        return self._obs(), agent_r, done, info

    # ------------------------------------------------------------------ metrics
    def metrics(self):
        """Per-env KPIs (arrays of length B). cost_egp = relocation + swaps + overflow + lost revenue + goodwill (all in EGP)."""
        p, m = self.p, self.m
        lost_tot = m["lost"] + self.closed_demand
        dem_tot = m["demand"] + self.closed_demand
        reloc_cost = m["van_km"] * p.van_cost_km
        swap_cost = m["swaps"] * p.swap_cost
        over_cost = m["overflow_vh"] * p.overflow_cost_hour
        avg_fare = self.inst.fare.mean()
        lost_cost = m["lost_fare"] + self.closed_demand * avg_fare + lost_tot * p.goodwill
        cost = reloc_cost + swap_cost + over_cost + lost_cost
        profit = m["revenue"] * (1 - p.fee) - reloc_cost - swap_cost - over_cost - lost_tot * p.goodwill
        co2 = m["van_km"] * p.co2_van_km + m["ride_km"] * p.co2_ebike_km - m["ride_km"] * p.co2_displaced_pkm
        return dict(service_rate=m["served"] / np.maximum(dem_tot, 1), lost_trips=lost_tot, reloc_km=m["van_km"], van_hours=m["van_min"] / 60.0,
                    moved=m["moved"], swaps=m["swaps"], cost_egp=cost, profit_egp=profit, co2_kg=co2, served=m["served"], demand=dem_tot,
                    reloc_cost_egp=reloc_cost)


def run_episode(inst, policy, seeds, scenario=None, record=False, H=6, demand=None):
    """Run a policy over a batch of seeds; returns metrics dict (arrays len(seeds)) and env (for frames)."""
    env = RebalEnv(inst, B=len(seeds), H=H, record=record)
    obs = env.reset(seeds, scenario, demand)
    policy.reset(inst, env)
    done = False
    while not done:
        mv = policy.act(obs)
        obs, r, done, info = env.step(mv)
    return env.metrics(), env
