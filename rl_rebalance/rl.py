"""HAGAS-style multi-agent PPO for hub rebalancing (PyTorch, CPU).

Inspired by Nooshi & He (SIGSPATIAL 2026, RES_096). The authors' code is not public (repo holds only a README), so this is an
independent re-implementation of the ideas, simplified; differences are listed in docs/REBALANCING.md.

Agents: one per hub (region). Observation: local inventory/forecast/last-hour demand, M nearest neighbours, time, global context.
Action: per agent a vector a_k in [-1,1]^M over its M nearest neighbours (positive = send to neighbour, negative = pull from neighbour);
edge flow F_km = (a_km - a_mk)/2, vehicles moved k->m = floor(scale * max(F_km, 0)).
Architecture (global-local hierarchy): trunk (shared by all agents of a trunk group; here one global trunk) -> concat(learnable ID
embedding) -> policy head (shared inside a local group, own parameters per group) and a value head.
Grouping variants:  'hagas' (adaptive: k-means groups of agent behaviour embeddings, periodic re-clustering with split / merge,
new heads cloned from the old head of the majority of members), 'static' (k-means on static hub features, never changed),
'share_all' (one head, no ID embedding), 'independent' (own trunk and head per agent).
Reward per agent (EGP/30): local revenue - goodwill*lost - relocation/swap/overflow cost, mixed with the city mean (cooperation).
"""
import json, math, time
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import sim as simmod

torch.set_num_threads(4)
M_NB = 6
H_FC = 4
SCALE = 8.0


def static_features(inst):
    N = inst.N
    out_d = inst.rates_fc.sum((0, 2)); in_d = inst.rates_fc.sum((0, 1))
    ll = np.asarray(inst.lonlat, float)
    f = np.c_[np.log1p(inst.fleet0), np.log1p(out_d), (in_d - out_d) / (out_d + in_d + 1e-9), (ll - ll.mean(0)) / (ll.std(0) + 1e-9)]
    return (f - f.mean(0)) / (f.std(0) + 1e-9)


def build_obs(inst, o, nb):
    """Features (B,N,D) from a sim observation dict."""
    B, N = o["avail"].shape
    sc = (inst.fleet0 + 2.0)[None]
    h = o["hour"]
    K = o["inv"].shape[2]
    low = o["inv"][..., 1:max(2, K // 2 + 1)].sum(-1) if K > 1 else np.zeros((B, N))
    fo = o["fc_out"] * o["corr"][:, None, None]
    fa = o["fc_arr"]
    inv = o["avail"] + o["pending"]
    need2 = fo[:, :2].sum(1)
    feats = [o["avail"] / sc, o["pending"] / sc, o["total"] / inst.cap[None], low / sc, (inv - need2) / sc,
             o["last_dem"] / sc, o["last_lost"] / sc, (inst.cap[None] - o["total"]) / sc]
    feats += [fo[:, k] / sc for k in range(H_FC)] + [fa[:, k] / sc for k in range(H_FC)]
    nbv = (o["avail"] + o["pending"])[:, nb] / sc[:, nb]                     # (B,N,M)
    nbn = (inv - need2)[:, nb] / sc[:, nb]
    nbd = np.broadcast_to((inst.dist_km[np.arange(N)[:, None], nb] / 5.0)[None], (B, N, nb.shape[1]))
    nbo = o["open"][nb].astype(float)
    t = 2 * math.pi * h / 24
    g = [np.full((B, N), math.sin(t)), np.full((B, N), math.cos(t)), np.broadcast_to(o["open"].astype(float)[None], (B, N)),
         np.broadcast_to((o["avail"].sum(1) / inst.fleet0.sum())[:, None], (B, N)), np.broadcast_to((o["last_lost"].sum(1) / 20.0)[:, None], (B, N)),
         np.broadcast_to(o["corr"][:, None], (B, N)), np.full((B, N), h / 24.0)]
    x = np.concatenate([np.stack(feats, -1), nbv, nbn, nbd, np.broadcast_to(nbo[None], (B, N, nb.shape[1])), np.stack(g, -1)], -1)
    return x.astype(np.float32)


def actions_to_moves(a, nb, N):
    """a: (B,N,M) in [-1,1] -> moves (B,N,N)."""
    B = a.shape[0]
    f = np.zeros((B, N, N))
    rows = np.repeat(np.arange(N), nb.shape[1])
    cols = nb.reshape(-1)
    f[:, rows, cols] = a.reshape(B, -1)
    Fm = 0.5 * (f - f.transpose(0, 2, 1))
    return np.floor(SCALE * np.maximum(Fm - 0.1, 0) / 0.9 + 1e-9)


def teacher_targets(mv, nb, N):
    """Convert teacher relocation flows (B,N,N) into per-agent actions a (B,N,M) that reproduce them through actions_to_moves."""
    net = mv - mv.transpose(0, 2, 1)                                     # net vehicles k->m
    q = np.maximum(net, 0)
    Ft = np.where(q > 0, 0.1 + 0.9 * np.minimum(q + 0.5, SCALE) / SCALE, 0.0) - np.where(q.transpose(0, 2, 1) > 0, 0.1 + 0.9 * np.minimum(q.transpose(0, 2, 1) + 0.5, SCALE) / SCALE, 0.0)
    listed = np.zeros((N, N), bool)
    for k in range(N): listed[k, nb[k]] = True
    mult = np.where(listed.T, 1.0, 2.0)                                  # a_km counts once if m also lists k, else needs 2x
    A = np.clip(Ft * mult[None], -1, 1)
    return np.stack([A[:, k, nb[k]] for k in range(N)], 1)


class GroupedMLP(nn.Module):
    """Linear layers whose weights are selected per agent by a group index (parameter sharing inside groups)."""
    def __init__(self, G, dims, act_last=False):
        super().__init__()
        self.W = nn.ParameterList(); self.b = nn.ParameterList()
        for i, (a, b) in enumerate(zip(dims[:-1], dims[1:])):
            w = torch.empty(G, a, b)
            for g in range(G): nn.init.orthogonal_(w[g], gain=math.sqrt(2) if i < len(dims) - 2 else 0.01)
            self.W.append(nn.Parameter(w)); self.b.append(nn.Parameter(torch.zeros(G, b)))
        self.act_last = act_last
    def forward(self, x, idx):                 # x (B,N,D), idx (N,) long
        n = len(self.W)
        for i in range(n):
            x = torch.einsum("bni,nio->bno", x, self.W[i][idx]) + self.b[i][idx][None]
            if i < n - 1 or self.act_last: x = torch.tanh(x)
        return x


class Net(nn.Module):
    def __init__(self, N, D, variant, Gmax=8, hid=96, emb=16):
        super().__init__()
        self.N, self.variant = N, variant
        self.Gt = N if variant == "independent" else 1
        self.Gh = {"independent": N, "share_all": 1}.get(variant, Gmax)
        self.use_id = variant != "share_all"
        self.emb = nn.Embedding(N, emb)
        self.trunk = GroupedMLP(self.Gt, [D, hid, hid], act_last=True)
        self.head = GroupedMLP(self.Gh, [hid + emb, 64, M_NB])
        self.vhead = GroupedMLP(self.Gt, [hid + emb, 64, 1])
        self.log_std = nn.Parameter(torch.full((self.Gh, M_NB), -1.4))
        self.register_buffer("tidx", torch.zeros(N, dtype=torch.long) if variant != "independent" else torch.arange(N))
        self.register_buffer("hidx", torch.arange(N) if variant == "independent" else torch.zeros(N, dtype=torch.long))
        self.register_buffer("ids", torch.arange(N))
    def forward(self, x):
        h = self.trunk(x, self.tidx)
        e = self.emb(self.ids)[None].expand(x.shape[0], -1, -1) if self.use_id else torch.zeros(x.shape[0], self.N, self.emb.embedding_dim)
        z = torch.cat([h, e], -1)
        mu = self.head(z, self.hidx)
        ls = self.log_std[self.hidx][None].expand_as(mu)
        v = self.vhead(z.detach(), self.tidx)[..., 0]
        return mu, ls, v


def dagger_collect(inst, nb, teacher, net, seeds, scenario=None, student_mix=0.0, rng=None):
    """Roll out (teacher or student with prob student_mix per episode) and label every visited state with the teacher's action."""
    B = len(seeds); N = inst.N
    env = simmod.RebalEnv(inst, B=B)
    o = env.reset(seeds, scenario)
    teacher.reset(inst, env)
    X, Y = [], []
    done = False
    use_student = (rng.random(B) < student_mix) if student_mix > 0 else np.zeros(B, bool)
    while not done:
        mv_t = teacher.act(o)
        X.append(build_obs(inst, o, nb)); Y.append(teacher_targets(mv_t, nb, N).astype(np.float32))
        if use_student.any():
            with torch.no_grad():
                mu, _, _ = net(torch.from_numpy(X[-1]))
            mv_s = actions_to_moves(mu.clamp(-1, 1).numpy(), nb, N)
            mv = np.where(use_student[:, None, None], mv_s, mv_t)
        else:
            mv = mv_t
        o, _, done, _ = env.step(mv)
    return np.concatenate(X), np.concatenate(Y)


def bc_fit(net, X, Y, epochs=30, lr=1e-3, bs=256):
    opt = torch.optim.Adam([p for n_, p in net.named_parameters() if not n_.startswith("vhead") and n_ != "log_std"], lr=lr)
    Xt, Yt = torch.from_numpy(X), torch.from_numpy(Y)
    loss_v = 0
    for ep in range(epochs):
        perm = torch.randperm(len(Xt))
        tot = 0
        for mb in perm.split(bs):
            mu, _, _ = net(Xt[mb])
            loss = F.mse_loss(mu, Yt[mb])
            opt.zero_grad(); loss.backward(); opt.step(); tot += loss.item() * len(mb)
        loss_v = tot / len(Xt)
    return loss_v


def kmeans(X, k, iters=30, init=None, seed=0):
    rg = np.random.default_rng(seed)
    C = X[rg.choice(len(X), k, replace=False)] if init is None else init.copy()
    for _ in range(iters):
        lab = ((X[:, None] - C[None]) ** 2).sum(-1).argmin(1)
        for j in range(len(C)):
            if (lab == j).any(): C[j] = X[lab == j].mean(0)
    return lab, C


class RLPolicy:
    name = "rl_hagas"
    def __init__(self, net, nb, N):
        self.net, self.nb, self.N = net, nb, N
    def reset(self, inst, env): self.inst = inst
    @torch.no_grad()
    def act(self, obs):
        x = torch.from_numpy(build_obs(self.inst, obs, self.nb))
        mu, ls, v = self.net(x)
        a = mu.clamp(-1, 1).numpy()
        return actions_to_moves(a, self.nb, self.N)
    @staticmethod
    def load(path, inst):
        ck = torch.load(path, weights_only=True)
        nb = inst.nn[:, :M_NB]
        D = ck["D"]
        net = Net(inst.N, D, ck["variant"])
        net.load_state_dict(ck["state"])
        return RLPolicy(net, nb, inst.N)


def train(inst, variant="hagas", minutes=15.0, iters=None, seed=0, B=16, out=None, log=print, L0=6, regroup_every=12, val_seeds=None,
          teacher=None, bc_rounds=3, bc_seeds=24, bc_data=None, lr=1e-4, ft_logstd=-2.0, val_every=8):
    torch.manual_seed(seed); np.random.seed(seed)
    N = inst.N
    nb = inst.nn[:, :M_NB]
    env = simmod.RebalEnv(inst, B=B)
    o = env.reset(list(range(B)))
    D = build_obs(inst, o, nb).shape[-1]
    net = Net(N, D, variant)
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    sf = static_features(inst)
    rg = np.random.default_rng(seed)
    gh = np.zeros(N, int)
    if variant in ("hagas", "static"):
        gh, _ = kmeans(sf, L0, seed=seed)
        net.hidx.copy_(torch.from_numpy(gh))
    bc_info, data_out = {}, None
    tb = time.time()
    if teacher is not None or bc_data is not None:
        if bc_data is not None:
            Xd, Yd = bc_data
            l = bc_fit(net, Xd, Yd, epochs=40)
            log(f"[{variant}] BC on shared data {len(Xd)} samples: mse {l:.4f}")
            data_out = bc_data
        else:
            rgb = np.random.default_rng(seed + 1)
            Xs_, Ys_ = [], []
            for rd in range(bc_rounds):
                sd = [int(s_) for s_ in rgb.integers(10_000, 10_000_000, bc_seeds)]
                Xd, Yd = dagger_collect(inst, nb, teacher, net, sd, None, student_mix=0.0 if rd == 0 else 0.7, rng=rgb)
                Xs_.append(Xd); Ys_.append(Yd)
                l = bc_fit(net, np.concatenate(Xs_), np.concatenate(Ys_), epochs=25 if rd < bc_rounds - 1 else 40)
                log(f"[{variant}] DAgger round {rd}: {len(Xd)} new samples, bc mse {l:.4f}, t={time.time()-tb:.0f}s")
            data_out = (np.concatenate(Xs_), np.concatenate(Ys_))
        net.log_std.data.fill_(ft_logstd)
    bc_info = dict(seconds=time.time() - tb)
    vs = val_seeds or list(range(500, 512))
    def val():
        m, _ = simmod.run_episode(inst, RLPolicy(net, nb, N), vs)
        return float(m["profit_egp"].mean()), float(m["service_rate"].mean())
    import copy
    best_p, best_state = val()[0], copy.deepcopy(net.state_dict())
    bc_info["val_profit_start"] = best_p
    log(f"[{variant}] val profit at start of PPO: {best_p:.0f}")
    curve = []
    t0 = time.time()
    beh = np.zeros((N, M_NB + 3)); behn = 0
    it = 0
    ent_c = 0.0 if teacher is not None or bc_data is not None else 0.003
    while True:
        if iters is not None and it >= iters: break
        if iters is None and (time.time() - t0) / 60 > minutes: break
        seeds = [int(s) for s in rg.integers(10_000, 10_000_000, B)]
        o = env.reset(seeds)
        X, A, LP, V, R, M_ = [], [], [], [], [], []
        done = False
        tot_profit = 0.0
        while not done:
            x = torch.from_numpy(build_obs(inst, o, nb))
            with torch.no_grad():
                mu, ls, v = net(x)
                u = mu + torch.randn_like(mu) * ls.exp()
                lp = (-0.5 * ((u - mu) / ls.exp()) ** 2 - ls - 0.9189).sum(-1)
            a = u.clamp(-1, 1).numpy()
            o, r, done, _ = env.step(actions_to_moves(a, nb, N))
            rr = r / 30.0
            rr = 0.5 * rr + 0.5 * rr.mean(1, keepdims=True)
            X.append(x); A.append(u); LP.append(lp); V.append(v); R.append(torch.from_numpy(rr.astype(np.float32)))
            M_.append(mu)
        T = len(X)
        Xs, As, LPs, Vs, Rs = torch.stack(X), torch.stack(A), torch.stack(LP), torch.stack(V), torch.stack(R)    # (T,B,N,...)
        adv = torch.zeros_like(Rs); last = torch.zeros(B, N)
        for t in reversed(range(T)):
            nv = Vs[t + 1] if t + 1 < T else torch.zeros(B, N)
            delta = Rs[t] + 0.99 * nv - Vs[t]
            last = delta + 0.99 * 0.95 * last
            adv[t] = last
        ret = adv + Vs
        advn = (adv - adv.mean()) / (adv.std() + 1e-8)
        # behaviour embeddings for adaptive regrouping
        mu_t = torch.stack(M_)
        be = torch.cat([mu_t.mean((0, 1)), Rs.mean((0, 1))[:, None], Rs.std((0, 1))[:, None], Xs[..., 0].mean((0, 1))[:, None]], -1).numpy()
        beh += be; behn += 1
        for ep in range(4):
            perm = torch.randperm(T * B)
            for mb in perm.chunk(4):
                ti, bi = mb // B, mb % B
                mu, ls, v = net(Xs[ti, bi])
                u = As[ti, bi]
                lp = (-0.5 * ((u - mu) / ls.exp()) ** 2 - ls - 0.9189).sum(-1)
                ratio = (lp - LPs[ti, bi]).exp()
                ad = advn[ti, bi]
                pl = -torch.min(ratio * ad, ratio.clamp(0.8, 1.2) * ad).mean()
                vl = 0.5 * ((v - ret[ti, bi]) ** 2).mean()
                ent = (ls + 1.4189).sum(-1).mean()
                loss = pl + 0.5 * vl - ent_c * ent
                opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 0.5); opt.step()
        m = env.metrics()
        prof = float(m["profit_egp"].mean())
        curve.append(dict(it=it, t=time.time() - t0, profit=prof, service=float(m["service_rate"].mean()), lost=float(m["lost_trips"].mean()),
                          reloc_km=float(m["reloc_km"].mean()), groups=int(len(np.unique(net.hidx.numpy())))))
        if it % 10 == 0:
            log(f"[{variant}] it {it} t={time.time()-t0:.0f}s profit={prof:.0f} service={curve[-1]['service']:.3f} lost={curve[-1]['lost']:.0f} km={curve[-1]['reloc_km']:.0f} groups={curve[-1]['groups']}")
        it += 1
        if it % val_every == 0:
            vp, vsr = val(); curve[-1]["val_profit"] = vp; curve[-1]["val_service"] = vsr
            if vp > best_p:
                best_p, best_state = vp, copy.deepcopy(net.state_dict())
        if variant == "hagas" and it % regroup_every == 0:
            beh_m = beh / behn; beh[:] = 0; behn = 0
            Z = (beh_m - beh_m.mean(0)) / (beh_m.std(0) + 1e-9)
            Z = np.c_[Z, 0.7 * sf]
            old = net.hidx.numpy().copy()
            ngr = len(np.unique(old))
            # re-cluster (warm start from old group centroids), then split high-variance and merge close groups
            cents = np.array([Z[old == g].mean(0) for g in np.unique(old)])
            lab, C = kmeans(Z, ngr, init=cents)
            groups = [list(np.where(lab == g)[0]) for g in range(ngr) if (lab == g).any()]
            var = [((Z[g] - Z[g].mean(0)) ** 2).sum(1).mean() for g in groups]
            thr_split = 1.6 * np.median(var)
            new = []
            for g, v_ in zip(groups, var):
                if len(g) >= 8 and v_ > thr_split and len(groups) + (len(new) > 0) < 8:
                    l2, _ = kmeans(Z[g], 2, seed=it)
                    new += [[g[i] for i in range(len(g)) if l2[i] == 0], [g[i] for i in range(len(g)) if l2[i] == 1]]
                else:
                    new.append(g)
            new = [g for g in new if len(g) > 0]
            cent = np.array([Z[g].mean(0) for g in new])
            merged = True
            while merged and len(new) > 2:
                merged = False
                dm = ((cent[:, None] - cent[None]) ** 2).sum(-1) + np.eye(len(new)) * 1e9
                i, j = np.unravel_index(dm.argmin(), dm.shape)
                if dm[i, j] < 0.5 and len(new) > 3:
                    new[i] = new[i] + new[j]; del new[j]; cent = np.array([Z[g].mean(0) for g in new]); merged = True
            new = new[:8]
            newidx = np.zeros(N, int)
            with torch.no_grad():
                Wold = [w.data.clone() for w in net.head.W]; bold = [b.data.clone() for b in net.head.b]; lsold = net.log_std.data.clone()
                for gi, g in enumerate(new):
                    newidx[g] = gi
                    maj = np.bincount(old[g]).argmax()                    # clone the head of the majority of members
                    for w, wo in zip(net.head.W, Wold): w[gi] = wo[maj]
                    for b, bo in zip(net.head.b, bold): b[gi] = bo[maj]
                    net.log_std.data[gi] = lsold[maj]
            net.hidx.copy_(torch.from_numpy(newidx))
            opt = torch.optim.Adam(net.parameters(), lr=lr)
            log(f"  regroup: {ngr} -> {len(new)} groups, sizes {[len(g) for g in new]}")
    net.load_state_dict(best_state)
    info = dict(bc=bc_info, best_val_profit=best_p, variant=variant, iters=it, minutes=(time.time() - t0) / 60, curve=curve, groups=net.hidx.numpy().tolist(), D=D)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        torch.save(dict(state=net.state_dict(), variant=variant, D=D), out)
        json.dump({k: v for k, v in info.items() if k != 'data'}, open(str(out) + ".json", "w"))
    info['data'] = data_out
    return RLPolicy(net, nb, N), info
