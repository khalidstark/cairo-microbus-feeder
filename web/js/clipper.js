/* CLIPPER-style shortlisted greedy for hub siting, in plain JS (browser + node).
 * Idea from Teusch, Mueller, Sester, "CLIPPER: Replayable Shortlisted Optimization for Repeated Spatial Coverage Planning"
 * (SIGSPATIAL 2026): rank candidates once by singleton gain, form a bounded pool per proposal group each round,
 * recompute EXACT current marginal gains for the pool only, check every hard constraint before insertion,
 * and record a replay fingerprint. An online residual bound triggers a pool expansion (full scan) when a
 * truncated pool could hide a positive gain.
 *
 * Planning model (ours): demand points d = interchange clusters with onward rides w_d (rides/day).
 * Candidate hub e covers demand point d if walk distance (1.32 x Euclid) <= R. Objective (EGP/month, linearised):
 *   f(S) = sum_{d covered by S} w_d * m_d  -  |S| * fixed          ('profit' mode)
 *   f(S) = sum_{d covered by S} w_d                                ('rides'  mode)
 * m_d = 30*contribution_d - F_vehicle/umax. Hard constraints: excluded sites, locked sites, hub cap, capex budget,
 * minimum network spacing between hubs. */
(function (root) {
'use strict';
const CIRC = 1.32;
const EC = { capex: 26900, theft: 0.10, ops: 800, ins: 60, overhead: 400, reb: 2, fee: 0.03, zoneOpex: 1500, hubCapex: 15000, hubLife: 36 };
function fixedPerVehicle(life) { return EC.capex / life + (EC.capex * EC.theft) / 12 + EC.ops + EC.ins + EC.overhead; }
function contrib(km, fare) {                       // EGP per ride, same as scripts/econ.py ride_econ
  const rideMin = (km / 15) * 60 + 1;
  return (8 + 1.5 * rideMin) * 0.85 * fare * (1 - EC.fee) - 15 * (km / 30) - 0.1 - EC.reb;
}
const W0 = 0.08;                                    // share of paid last-leg riders won at which candidates.json r8 is computed (ASSUMED prior)
const DEFAULTS = { fare: 1, capture: W0, elast: 1.2, umax: 8, life: 24, R: 400, spacing: 0, cap: 60, budget: 0, mode: 'profit' };

/* ---- instance: inst = {n, x, y, q, km}; q = rides/day per unit of share won (r8 / 0.08, revealed-behaviour demand model) (Float64Array/Array) ; groups via k-means ---- */
function kmeansGroups(x, y, k, seed) {
  const n = x.length; let s = seed >>> 0 || 42;
  const rnd = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
  const cx = new Float64Array(k), cy = new Float64Array(k);
  for (let c = 0; c < k; c++) { const i = Math.floor(rnd() * n); cx[c] = x[i]; cy[c] = y[i]; }
  const g = new Int32Array(n);
  for (let it = 0; it < 25; it++) {
    for (let i = 0; i < n; i++) {
      let b = 0, bd = 1e30;
      for (let c = 0; c < k; c++) { const d = (x[i] - cx[c]) ** 2 + (y[i] - cy[c]) ** 2; if (d < bd) { bd = d; b = c; } }
      g[i] = b;
    }
    const sx = new Float64Array(k), sy = new Float64Array(k), cn = new Float64Array(k);
    for (let i = 0; i < n; i++) { sx[g[i]] += x[i]; sy[g[i]] += y[i]; cn[g[i]]++; }
    for (let c = 0; c < k; c++) if (cn[c]) { cx[c] = sx[c] / cn[c]; cy[c] = sy[c] / cn[c]; }
  }
  return g;
}
function makeInstance(raw, nGroups) {
  const n = raw.length, x = new Float64Array(n), y = new Float64Array(n), q = new Float64Array(n), km = new Float64Array(n);
  raw.forEach((r, i) => { x[i] = r.x; y[i] = r.y; q[i] = r.r8 / W0; km[i] = r.km; });
  return { n, x, y, q, km, group: kmeansGroups(x, y, nGroups || Math.max(1, Math.round(n / 62)), 42), nGroups: nGroups || Math.max(1, Math.round(n / 62)), _nb: new Map() };
}
/* neighbour lists within walk distance r (m); cached per r. Uses a grid so it also scales to ~60k candidates. */
function neighbours(inst, r) {
  const key = Math.round(r); if (inst._nb.has(key)) return inst._nb.get(key);
  const n = inst.n, eu = r / CIRC, cell = Math.max(eu, 1), gx = new Map();
  const cid = (i) => Math.floor(inst.x[i] / cell) * 100003 + Math.floor(inst.y[i] / cell);
  for (let i = 0; i < n; i++) { const k = cid(i); let a = gx.get(k); if (!a) gx.set(k, a = []); a.push(i); }
  const out = new Array(n);
  for (let i = 0; i < n; i++) {
    const cxi = Math.floor(inst.x[i] / cell), cyi = Math.floor(inst.y[i] / cell), list = [];
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
      const arr = gx.get((cxi + a) * 100003 + (cyi + b)); if (!arr) continue;
      for (const j of arr) if ((inst.x[i] - inst.x[j]) ** 2 + (inst.y[i] - inst.y[j]) ** 2 <= eu * eu) list.push(j);
    }
    out[i] = Int32Array.from(list);
  }
  inst._nb.set(key, out); return out;
}
/* ---- per-scenario derived arrays ---- */
function prepare(inst, pin) {
  const p = Object.assign({}, DEFAULTS, pin), n = inst.n;
  const wm = new Float64Array(n), w = new Float64Array(n), F = fixedPerVehicle(p.life);
  const demandMult = p.capture * Math.pow(p.fare, -p.elast);
  for (let d = 0; d < n; d++) {
    w[d] = inst.q[d] * demandMult;
    wm[d] = p.mode === 'rides' ? w[d] : w[d] * (30 * contrib(inst.km[d], p.fare) - F / p.umax);
    if (wm[d] <= 0) { wm[d] = 0; w[d] = 0; }          // riders that cost more than they pay are simply not served (matches the MILP)
  }
  const fix = p.mode === 'rides' ? 0 : EC.zoneOpex + EC.hubCapex / EC.hubLife;
  const cover = neighbours(inst, p.R);
  const conf = p.spacing > 0 ? neighbours(inst, p.spacing) : null;
  const excl = new Uint8Array(n), lock = new Uint8Array(n);
  (p.excluded || []).forEach((i) => { excl[i] = 1; }); (p.locked || []).forEach((i) => { lock[i] = 1; });
  return { p, w, wm, fix, cover, conf, excl, lock, vcap: EC.capex / p.umax };
}
function singleton(inst, P) {
  const n = inst.n, s = new Float64Array(n);
  for (let e = 0; e < n; e++) { let g = 0; const c = P.cover[e]; for (let k = 0; k < c.length; k++) g += P.wm[c[k]]; s[e] = g - P.fix; }
  return s;
}
function hash(arr) { let h = 2166136261; for (const v of arr) { h ^= v; h = Math.imul(h, 16777619) >>> 0; } return h.toString(16).padStart(8, '0'); }

/* state helper shared by all solvers */
function newState(inst, P) {
  const n = inst.n, st = { inst, P, cnt: new Int32Array(n), sel: [], inS: new Uint8Array(n), blocked: new Uint8Array(n), obj: 0, cost: 0, evals: 0, covRides: 0 };
  return st;
}
function addSite(st, e) {
  const P = st.P, c = P.cover[e]; let g = 0, gr = 0;
  for (let k = 0; k < c.length; k++) { const d = c[k]; if (st.cnt[d]++ === 0) { g += P.wm[d]; gr += P.w[d]; } }
  st.sel.push(e); st.inS[e] = 1; st.obj += g - P.fix; st.covRides += gr; st.cost += EC.hubCapex + P.vcap * gr;
  if (P.conf) { const q = P.conf[e]; for (let k = 0; k < q.length; k++) st.blocked[q[k]]++; }
}
function removeSite(st, e) {
  const P = st.P, c = P.cover[e]; let g = 0, gr = 0;
  for (let k = 0; k < c.length; k++) { const d = c[k]; if (--st.cnt[d] === 0) { g += P.wm[d]; gr += P.w[d]; } }
  st.sel.splice(st.sel.indexOf(e), 1); st.inS[e] = 0; st.obj -= g - P.fix; st.covRides -= gr; st.cost -= EC.hubCapex + P.vcap * gr;
  if (P.conf) { const q = P.conf[e]; for (let k = 0; k < q.length; k++) st.blocked[q[k]]--; }
}
function feasibleStatic(st, e) { const P = st.P; return !st.inS[e] && !P.excl[e] && !(P.conf && st.blocked[e] > 0); }
function gainOf(st, e) {          // exact marginal gain + marginal covered rides
  const P = st.P, c = P.cover[e]; let g = 0, gr = 0; st.evals++;
  for (let k = 0; k < c.length; k++) { const d = c[k]; if (st.cnt[d] === 0) { g += P.wm[d]; gr += P.w[d]; } }
  return [g - P.fix, gr];
}
function initLocks(st) { const P = st.P; for (let e = 0; e < st.inst.n; e++) if (P.lock[e]) addSite(st, e); }
function budgetOk(st, gr) { const B = st.P.p.budget; return !(B > 0) || st.cost + EC.hubCapex + st.P.vcap * gr <= B + 1e-9; }
function result(st, t0, extra) {
  const P = st.P, ids = st.sel.slice().sort((a, b) => a - b);
  return Object.assign({ sel: ids, obj: st.obj, covRides: st.covRides, cost: st.cost, n: ids.length, ms: performance_now() - t0, evals: st.evals, fingerprint: hash(ids) }, extra || {});
}
const performance_now = () => (typeof performance !== 'undefined' ? performance.now() : Number(process.hrtime.bigint()) / 1e6);

/* ---- full-set greedy (control). ratio=true ranks by gain per capex ---- */
function greedyFull(inst, P, ratio) {
  const t0 = performance_now(), st = newState(inst, P), n = inst.n; initLocks(st);
  while (st.sel.length < P.p.cap) {
    let best = -1, bs = 0;
    for (let e = 0; e < n; e++) {
      if (!feasibleStatic(st, e)) continue;
      const [g, gr] = gainOf(st, e); if (g <= 1e-9 || !budgetOk(st, gr)) continue;
      const sc = ratio ? g / (EC.hubCapex + P.vcap * gr) : g;
      if (sc > bs) { bs = sc; best = e; }
    }
    if (best < 0) break; addSite(st, best);
  }
  return result(st, t0);
}
/* ---- CLIPPER-F: fixed width K per proposal group, exact gains on the pool only ---- */
function clipper(inst, P, K, ratio, single) {
  const t0 = performance_now(), st = newState(inst, P), n = inst.n, G = inst.nGroups; initLocks(st);
  const sg = single || singleton(inst, P), order = [];
  for (let g = 0; g < G; g++) order.push([]);
  for (let e = 0; e < n; e++) order[inst.group[e]].push(e);
  for (let g = 0; g < G; g++) order[g].sort((a, b) => sg[b] - sg[a] || a - b);       // static singleton ranking, stable ties
  const ptr = new Int32Array(G); let expansions = 0;
  while (st.sel.length < P.p.cap) {
    let best = -1, bs = 0;
    for (let g = 0; g < G; g++) {                     // filter + backfill a bounded pool of K feasible candidates per group
      const o = order[g]; let taken = 0;
      while (ptr[g] < o.length && (st.inS[o[ptr[g]]] || P.excl[o[ptr[g]]] || sg[o[ptr[g]]] <= 1e-9)) ptr[g]++;   // permanently dead head (selected/excluded/never positive)
      for (let q = ptr[g]; q < o.length && taken < K; q++) {
        const e = o[q]; if (!feasibleStatic(st, e) || sg[e] <= 1e-9) continue; taken++;
        const [gn, gr] = gainOf(st, e); if (gn <= 1e-9 || !budgetOk(st, gr)) continue;
        const sc = ratio ? gn / (EC.hubCapex + P.vcap * gr) : gn;
        if (sc > bs) { bs = sc; best = e; }
      }
    }
    // pool exhausted without a feasible positive pick: a truncated pool could hide gain, so expand with a full exact scan (terminates for real)
    if (best < 0) {                        // pool exhausted but a residual could still be positive: expand with a full exact scan
      expansions++;
      for (let e = 0; e < n; e++) {
        if (!feasibleStatic(st, e) || sg[e] <= 1e-9) continue;
        const [gn, gr] = gainOf(st, e); if (gn <= 1e-9 || !budgetOk(st, gr)) continue;
        const sc = ratio ? gn / (EC.hubCapex + P.vcap * gr) : gn; if (sc > bs) { bs = sc; best = e; }
      }
    }
    if (best < 0) break; addSite(st, best);
  }
  return result(st, t0, { expansions, method: 'clipper' });
}
/* ---- 1-swap polish (exact marginals, same constraints) ---- */
function polish(inst, P, res, maxPass) {
  const t0 = performance_now(), st = newState(inst, P), n = inst.n; initLocks(st);
  res.sel.forEach((e) => { if (!st.inS[e]) addSite(st, e); });
  for (let pass = 0; pass < (maxPass || 3); pass++) {
    let improved = false;
    for (const e of st.sel.slice()) {
      if (P.lock[e]) continue;
      const before = st.obj; removeSite(st, e);
      let best = -1, bs = before - st.obj - 1e-6;       // must beat loss from removal (st.obj dropped by that amount)
      const thr = before; let bo = st.obj;
      for (let c = 0; c < n; c++) {
        if (c === e || !feasibleStatic(st, c)) continue;
        const [g, gr] = gainOf(st, c); if (!budgetOk(st, gr)) continue;
        if (st.obj + g > thr + 1e-6 && st.obj + g > bo + 1e-9) { bo = st.obj + g; best = c; }
      }
      if (best >= 0) { addSite(st, best); improved = true; } else addSite(st, e);
    }
    // also try to add / drop greedily after swaps
    for (let e = 0; e < n && st.sel.length < P.p.cap; e++) if (feasibleStatic(st, e)) { const [g, gr] = gainOf(st, e); if (g > 1e-9 && budgetOk(st, gr)) { addSite(st, e); improved = true; } }
    if (!improved) break;
  }
  const out = result(st, t0, { method: 'polish' }); out.ms += res.ms; out.evals += res.evals; return out;
}
/* ---- the interactive entry point: best of (gain, ratio) CLIPPER trajectories, then swap polish ---- */
function solve(inst, pin, opts) {
  const o = Object.assign({ K: 8, polish: true, ratio: 'auto' }, opts), P = prepare(inst, pin), t0 = performance_now(), sg = singleton(inst, P);
  let r = clipper(inst, P, o.K, false, sg);
  if (P.p.budget > 0 && o.ratio !== false) { const r2 = clipper(inst, P, o.K, true, sg); if (r2.obj > r.obj) r = r2; }
  const raw = r; if (o.polish) r = polish(inst, P, r, 3);
  r.ms = performance_now() - t0; r.greedyObj = raw.obj; r.P = P; return r;
}
/* exact profit of a set under the full (non-linearised) fleet model: each hub serves the demand it covers alone-by-assignment (first-come) */
function evaluateExact(inst, P, sel) {
  const n = inst.n, owner = new Int32Array(n).fill(-1), dd = new Float64Array(n).fill(1e30), F = fixedPerVehicle(P.p.life);
  sel.forEach((e, i) => { const c = P.cover[e]; for (let k = 0; k < c.length; k++) { const d = c[k], q = (inst.x[e] - inst.x[d]) ** 2 + (inst.y[e] - inst.y[d]) ** 2; if (q < dd[d]) { dd[d] = q; owner[d] = i; } } });
  const per = sel.map(() => ({ rides: 0, km: 0 }));
  for (let d = 0; d < n; d++) if (owner[d] >= 0) { const q = per[owner[d]]; q.rides += P.w[d]; q.km += P.w[d] * inst.km[d]; }
  let profit = 0, veh = 0, capex = 0, rides = 0;
  per.forEach((q) => {
    if (q.rides <= 0) { profit -= EC.zoneOpex + EC.hubCapex / EC.hubLife; return; }
    const km = q.km / q.rides, rideMin = (km / 15) * 60 + 1, c = contrib(km, P.p.fare), A = (q.rides * 0.12 / 60) * (rideMin + 8);
    const fleet = Math.max(2, Math.ceil(erlangFleet(A, 0.10) / 0.85), Math.ceil(q.rides / P.p.umax));
    profit += q.rides * 30 * c - fleet * F - EC.zoneOpex - EC.hubCapex / EC.hubLife; veh += fleet; capex += fleet * EC.capex + EC.hubCapex; rides += q.rides;
  });
  return { profit, vehicles: veh, capex, rides };
}
function erlangFleet(A, maxB) { let B = 1; for (let n = 1; n < 600; n++) { B = (A * B) / (n + A * B); if (B <= maxB) return n; } return 600; }
const api = { makeInstance, prepare, singleton, greedyFull, clipper, polish, solve, evaluateExact, erlangFleet, neighbours, DEFAULTS, EC, contrib, fixedPerVehicle, hash, CIRC };
if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Clipper = api;
})(typeof self !== 'undefined' ? self : this);
