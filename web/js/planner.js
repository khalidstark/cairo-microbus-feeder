/* Plan mode: instant hub re-solve in the browser (CLIPPER-style shortlisted greedy + swap polish), compared against the exact MILP
 * (precomputed lattice from scripts/clipper_milp.py, or live HiGHS-WASM on demand). Candidate = interchange cluster; see js/clipper.js. */
(function () {
'use strict';
const $ = (id) => document.getElementById(id);
const Cx = () => window.CFZ, CL = () => window.Clipper;
const W0 = 0.08;   // assumed share of paid last-leg riders won; candidates.json r8 is rides/day at this share
const DEF = { fare: 1, capture: W0, cap: 40, spacing: 0, budget: 0, R: 400, umax: 8, life: 24, elast: 1.2, mode: 'profit' };
const SL = [
  { k: 'fare', t: 'Fare level', min: 0.8, max: 2, step: 0.05, f: (v) => '×' + v.toFixed(2) },
  { k: 'capture', t: 'Riders won from tuktuk and taxi', min: 2, max: 30, step: 1, sc: 100, f: (v) => (v * 100).toFixed(0) + '%', hint: 'Share of today\'s paid last-leg riders who switch to the feeder. Assumed: 8% by default; it cannot be measured from data.' },
  { k: 'cap', t: 'Hub cap', min: 5, max: 80, step: 5, f: (v) => v + ' hubs' },
  { k: 'spacing', t: 'Minimum spacing', min: 0, max: 1500, step: 100, f: (v) => (v ? v + ' m' : 'off'), hint: 'Network distance between any two hubs.' },
  { k: 'budget', t: 'Capex budget', min: 0, max: 20, step: 1, sc: 1e-6, f: (v) => (v ? 'EGP ' + (v / 1e6).toFixed(0) + ' M' : 'unlimited') },
  { k: 'R', t: 'Pick-up radius', min: 0, max: 800, step: 50, f: (v) => v + ' m', hint: 'Riders alighting within this walk of a hub can use it; counted once.' }
];
const ADV = [
  { k: 'umax', t: 'Utilisation cap', min: 4, max: 12, step: 0.5, f: (v) => v.toFixed(1) + ' rides/veh/day' },
  { k: 'life', t: 'Vehicle life', min: 9, max: 48, step: 1, f: (v) => v + ' months' },
  { k: 'elast', t: 'Demand elasticity', min: 0.5, max: 2, step: 0.1, f: (v) => v.toFixed(1) }
];
const st = { ready: false, p: { ...DEF }, excl: new Set(), lock: new Set(), blocks: [], tool: 'hub', blockR: 1000, cand: null, inst: null, lattice: null,
  res: null, greedy: null, exact: null, exactBusy: false, exactLoaded: false, showDiff: false, hover: null, panelBuilt: false, dirty: false, timer: null, totalRides: 0 };

function r2(v) { return Math.round(v * 100) / 100; }
function pinOf() {
  const p = st.p, ex = new Set(st.excl);
  st.blocks.forEach((b) => { for (let i = 0; i < st.cand.length; i++) if (Cx().haversine(b.lat, b.lon, st.cand[i].lat, st.cand[i].lon) * 1000 <= b.r) ex.add(i); });
  st.lock.forEach((i) => ex.delete(i));
  return Object.assign({}, p, { excluded: [...ex], locked: [...st.lock] });
}
function latticeKey(pin) {
  const p = st.p;
  if (p.R !== 400 || p.umax !== 8 || p.life !== 24 || p.elast !== 1.2 || p.mode !== 'profit' || pin.excluded.length || pin.locked.length) return null;
  return [p.spacing, p.cap, r2(p.fare), r2(p.capture), Math.round(p.budget)].join('|');
}
function solve() {
  const C = CL(), pin = pinOf(), inst = st.inst;
  const P = C.prepare(inst, pin), t0 = performance.now();
  const res = C.solve(inst, pin, { K: 8 });
  const g = C.greedyFull(inst, res.P, false), gr = pin.budget > 0 ? C.greedyFull(inst, res.P, true) : null, G = gr && gr.obj > g.obj ? { ...gr, ms: g.ms + gr.ms } : g;
  const ev = C.evaluateExact(inst, res.P, res.sel);
  st.res = res; st.greedy = G; st.ev = ev; st.pin = pin; st.P = res.P;
  st.totalRides = 0; for (let d = 0; d < inst.n; d++) st.totalRides += res.P.w[d];
  const key = latticeKey(pin);
  st.lat = key && st.lattice ? st.lattice[key] : null;
  if (st.lat) { st.exact = { obj: st.lat.o, ms: st.lat.ms, sel: st.lat.sel, src: 'precomputed (Python HiGHS)' }; }
  else if (st.exact && st.exact.src !== 'live') st.exact = null;
  if (st.exact && st.exact.src === 'live' && st.exact.key !== JSON.stringify(pin)) st.exact = null;
  st.solveMs = performance.now() - t0;
  render(); Cx().redraw();
  if (!st.lat && st.exactLoaded) { clearTimeout(st.timer); st.timer = setTimeout(verifyLive, 450); }
}
let pending = false;
function schedule() { if (pending) return; pending = true; requestAnimationFrame(() => { pending = false; solve(); }); }

async function verifyLive() {
  if (st.exactBusy || !st.res) return;
  st.exactBusy = true; const key = JSON.stringify(st.pin); render();
  try {
    const P = CL().prepare(st.inst, st.pin), r = await window.ExactSolver.solveExact(st.inst, P, CL());
    st.exactLoaded = true;
    if (key === JSON.stringify(st.pin)) st.exact = { obj: r.obj, ms: r.ms, sel: r.sel, src: 'live', key };
    st.exactErr = null;
  } catch (e) { st.exactErr = String(e.message || e); }
  st.exactBusy = false; render(); Cx().redraw();
  if (key !== JSON.stringify(st.pin) && st.exactLoaded && !st.lat) verifyLive();
}

/* ---------- UI ---------- */
const nf = (v) => Cx().nf0.format(Math.round(v));
function buildPanel() {
  if (st.panelBuilt) return; st.panelBuilt = true;
  const mk = (s) => `<div class="ctl"><div class="ctl-top"><label for="pl_${s.k}">${s.t}</label><output id="po_${s.k}"></output></div><input type="range" id="pl_${s.k}" min="${s.min}" max="${s.max}" step="${s.step}">${s.hint ? `<p class="hint">${s.hint}</p>` : ''}</div>`;
  const panel = document.createElement('aside'); panel.id = 'planPanel'; panel.className = 'glass modepanel'; panel.setAttribute('aria-label', 'Planner');
  panel.innerHTML = `<div class="mp-head"><div><p class="eyebrow">Plan mode</p><h2>Instant hub planner</h2></div><span class="ms-badge" id="plBadge">–</span></div>
  <div class="mp-scroll">
   <p class="mp-lead">Change anything: the hub set is re-optimised in your browser in about a millisecond, then checked against the exact MILP.</p>
   ${SL.map(mk).join('')}
   <div class="ctl tools"><div class="ctl-top"><label>Edit the map</label><output id="plEx"></output></div>
     <div class="chips" role="group" aria-label="Map click action">
       <button class="chip on" data-tool="hub">Click a hub: exclude / pin</button><button class="chip" data-tool="area">Block an area</button></div>
     <div id="blockCtl" hidden><div class="ctl-top"><label for="pl_blockR">Block radius</label><output id="po_blockR"></output></div><input type="range" id="pl_blockR" min="300" max="3000" step="100"></div>
     <p class="hint" id="toolHint"></p><button id="plClear" class="link-btn">Clear exclusions and pins</button></div>
   <details class="adv"><summary>More assumptions</summary>${ADV.map(mk).join('')}
     <div class="ctl"><div class="ctl-top"><label>Objective</label></div><div class="chips"><button class="chip on" data-obj="profit">Profit / month</button><button class="chip" data-obj="rides">Rides covered</button></div></div></details>
   <div class="race" id="race"></div>
   <button id="plReset" class="link-btn">Reset to base assumptions</button>
  </div>`;
  document.body.appendChild(panel);
  const kp = document.createElement('section'); kp.id = 'planKpis'; kp.className = 'glass xkpis'; kp.setAttribute('aria-live', 'polite');
  document.body.appendChild(kp);
  [...SL, ...ADV].forEach((s) => {
    const el = $('pl_' + s.k), sc = s.sc || 1;
    el.addEventListener('input', () => { let v = +el.value / sc; if (s.k === 'budget') v = Math.round(v); else if (s.k !== 'capture') v = r2(v); st.p[s.k] = v; schedule(); });
  });
  $('pl_blockR').addEventListener('input', () => { st.blockR = +$('pl_blockR').value; labels(); Cx().redraw(); });
  panel.querySelectorAll('[data-tool]').forEach((b) => b.addEventListener('click', () => { st.tool = b.dataset.tool; panel.querySelectorAll('[data-tool]').forEach((c) => c.classList.toggle('on', c === b)); $('blockCtl').hidden = st.tool !== 'area'; labels(); Cx().redraw(); }));
  panel.querySelectorAll('[data-obj]').forEach((b) => b.addEventListener('click', () => { st.p.mode = b.dataset.obj; panel.querySelectorAll('[data-obj]').forEach((c) => c.classList.toggle('on', c === b)); schedule(); }));
  $('plClear').addEventListener('click', () => { st.excl.clear(); st.lock.clear(); st.blocks = []; schedule(); });
  $('plReset').addEventListener('click', () => { st.p = { ...DEF }; st.excl.clear(); st.lock.clear(); st.blocks = []; syncInputs(); schedule(); });
  panel.addEventListener('click', (e) => { if (e.target.id === 'btnVerify') verifyLive(); if (e.target.id === 'btnDiff') { st.showDiff = !st.showDiff; render(); Cx().redraw(); } });
  syncInputs();
}
function syncInputs() {
  [...SL, ...ADV].forEach((s) => { const el = $('pl_' + s.k); el.value = Math.round(st.p[s.k] * (s.sc || 1) * 1000) / 1000; });
  $('pl_blockR').value = st.blockR; labels();
}
function labels() {
  [...SL, ...ADV].forEach((s) => { const el = $('pl_' + s.k); $('po_' + s.k).textContent = s.f(st.p[s.k]); el.style.setProperty('--p', ((+el.value - s.min) / (s.max - s.min)) * 100 + '%'); });
  $('po_blockR').textContent = st.blockR >= 1000 ? (st.blockR / 1000).toFixed(1) + ' km' : st.blockR + ' m';
  const bl = $('pl_blockR'); bl.style.setProperty('--p', ((+bl.value - 300) / 2700) * 100 + '%');
  $('toolHint').textContent = st.tool === 'hub' ? 'Click a candidate on the map: once to exclude it, twice to pin it as mandatory, again to reset.' : 'Click the map to block every candidate within the radius (for example a no-go district).';
  $('plEx').textContent = [st.excl.size ? st.excl.size + ' excluded' : '', st.lock.size ? st.lock.size + ' pinned' : '', st.blocks.length ? st.blocks.length + ' blocked area' + (st.blocks.length > 1 ? 's' : '') : ''].filter(Boolean).join(' · ') || 'no edits';
}
function bar(label, ms, obj, ref, cls, note) {
  const gap = ref ? (1 - obj / ref) * 100 : null;
  return `<div class="rc ${cls}"><div class="rc-t"><b>${label}</b><span class="num">${ms < 10 ? ms.toFixed(2) : ms < 1000 ? ms.toFixed(0) : (ms / 1000).toFixed(2) + ' s'}${ms < 1000 ? ' ms' : ''}</span></div>
   <div class="rc-b"><i style="width:${ref ? Math.max(2, (obj / ref) * 100) : 100}%"></i></div>
   <div class="rc-s"><span>EGP ${nf(obj)} / month</span><span>${gap == null ? '' : gap < 0.005 ? 'optimal' : 'gap ' + gap.toFixed(2) + '%'}</span></div>${note ? `<div class="rc-n">${note}</div>` : ''}</div>`;
}
function render() {
  if (!st.res) return;
  const r = st.res, ex = st.exact, ref = ex ? ex.obj : null, ev = st.ev, P = st.P;
  $('plBadge').textContent = (r.ms < 10 ? r.ms.toFixed(1) : r.ms.toFixed(0)) + ' ms';
  const rides = ev.rides, cov = st.totalRides > 0 ? (r.covRides / st.totalRides) * 100 : 0;
  const speed = ex && ex.ms ? ex.ms / Math.max(0.01, r.ms) : null;
  $('planKpis').innerHTML = [
    ['Hubs', r.n, 'of ' + st.cand.length + ' candidates'], ['Rides / day', nf(rides), 'served by the plan'], ['Vehicles', nf(ev.vehicles), 'Erlang-B sized'],
    ['Capex', (ev.capex / 1e6).toFixed(1) + 'M', 'EGP'], ['Profit / month', (ev.profit >= 0 ? '+' : '−') + Cx().fmtK(Math.abs(ev.profit), false), 'EGP, full fleet model', 'Profit / mo'], ['Demand covered', cov.toFixed(0) + '%', 'of modelled onward rides', 'Covered']
  ].map((k, i) => `<div class="kpi${i === 2 || i === 3 ? ' hide-s' : ''}"><span class="k-l"${k[3] ? ` data-s="${k[3]}"` : ''}>${k[0]}</span><b${k[0] === 'Profit / month' ? ` style="color:var(--${ev.profit >= 0 ? 'gain' : 'loss'})"` : ''}>${k[1]}</b><span class="k-s">${k[2]}</span></div>`).join('');
  let h = bar('CLIPPER shortlist (this browser)', r.ms, r.obj, ref, 'a', r.greedyObj < r.obj - 1 ? `greedy ${nf(r.greedyObj)} then swap polish` : '');
  h += bar('Plain greedy, full scan', st.greedy.ms, st.greedy.obj, ref, 'b', st.greedy.evals > 0 ? nf(st.greedy.evals) + ' gain evaluations vs ' + nf(r.evals) : '');
  if (ex) h += bar('Exact MILP (HiGHS)', ex.ms, ex.obj, ref, 'c', ex.src === 'live' ? 'solved live in your browser (WebAssembly)' : 'precomputed offline for this setting' + (speed ? ' · CLIPPER ' + (speed >= 10 ? speed.toFixed(0) : speed.toFixed(1)) + '× faster' : ''));
  else h += `<div class="rc c off"><div class="rc-t"><b>Exact MILP (HiGHS)</b><span>${st.exactBusy ? 'solving…' : 'not precomputed'}</span></div><p class="rc-n">This setting is off the precomputed lattice. ${st.exactLoaded ? 'Solving live…' : 'Solve it exactly in your browser (HiGHS WebAssembly, about 3 MB, downloaded once).'}</p>${st.exactLoaded ? '' : '<button id="btnVerify" class="btn">Verify with exact MILP</button>'}${st.exactErr ? `<p class="rc-n err">${Cx().esc(st.exactErr)}</p>` : ''}</div>`;
  $('race').innerHTML = h;
  // overlap diff for the map
  st.diff = null;
  if (ex && ex.sel) { const a = new Set(r.sel), b = new Set(ex.sel); st.diff = { onlyClip: r.sel.filter((i) => !b.has(i)), onlyExact: ex.sel.filter((i) => !a.has(i)) }; if (st.diff.onlyClip.length || st.diff.onlyExact.length) $('race').insertAdjacentHTML('beforeend', `<p class="rc-n">${r.sel.length - st.diff.onlyClip.length} of ${ex.sel.length} exact hubs match (near-ties swap sites at almost equal profit). <button class="link-btn" id="btnDiff">${st.showDiff ? 'Hide' : 'Show'} differences on the map</button></p>`); else st.diff = null; }
  labels();
}

/* ---------- map ---------- */
function layers(th, now) {
  const D = window.deck, C = Cx(), dk = th === 'dark', gain = C.RAMPS[th].gain, loss = C.RAMPS[th].loss, gold = C.GOLD[th], rgba = C.rgba;
  if (!st.res) return [];
  const sel = new Set(st.res.sel), cand = st.cand, key = st.res.fingerprint + th + st.tool + st.excl.size + st.lock.size + st.blocks.length + (st.hover == null ? -1 : st.hover);
  const L = [];
  L.push(new D.ScatterplotLayer({ id: 'p-blocks', data: st.blocks, getPosition: (d) => [d.lon, d.lat], getRadius: (d) => d.r, radiusUnits: 'meters', getFillColor: rgba(loss, 34), stroked: true, getLineColor: rgba(loss, 200), lineWidthUnits: 'pixels', getLineWidth: 1.5 }));
  const covered = st.res.sel.map((i) => cand[i]), rm = st.p.R / 1.32;
  if (st.p.R > 0) L.push(new D.ScatterplotLayer({ id: 'p-cover', data: covered, getPosition: (d) => [d.lon, d.lat], getRadius: rm, radiusUnits: 'meters', getFillColor: rgba(gain, dk ? 30 : 36), stroked: true, getLineColor: rgba(gain, 90), lineWidthUnits: 'pixels', getLineWidth: 1, updateTriggers: { getRadius: st.p.R } }));
  L.push(new D.ScatterplotLayer({ id: 'p-cand', data: cand, pickable: true, getPosition: (d) => [d.lon, d.lat], radiusUnits: 'pixels', getRadius: (d, { index }) => (st.excl.has(index) ? 4 : 2.6),
    getFillColor: (d, { index }) => (st.excl.has(index) ? rgba(loss, 240) : rgba(dk ? [160, 172, 190] : [90, 105, 125], 150)), updateTriggers: { getFillColor: key, getRadius: key } }));
  const rideOf = (i) => cand[i].r8 / W0 * st.p.capture * Math.pow(st.p.fare, -st.p.elast);
  const V3 = window.View3D, d3 = !!(V3 && V3.on), colH = (i) => (6 + 0.8 * rideOf(i)) * (V3 ? V3.hs() : 1);
  if (d3) {
    L.push(new D.ColumnLayer({ id: 'p-sel3d', data: st.res.sel, pickable: true, diskResolution: 18, radius: V3.radius(6), extruded: true, getPosition: (i) => [cand[i].lon, cand[i].lat], getElevation: colH,
      getFillColor: (i) => (st.lock.has(i) ? rgba(gold, 255) : rgba(gain, 245)), material: { ambient: 0.55, diffuse: 0.6, shininess: 24, specularColor: [60, 64, 70] }, autoHighlight: true, highlightColor: dk ? [255, 255, 255, 70] : [0, 0, 0, 50],
      transitions: { getElevation: 300 }, updateTriggers: { getElevation: key + st.p.capture + st.p.fare + st.p.elast + Cx().map.getZoom(), getFillColor: key } }));
  } else {
    L.push(new D.ScatterplotLayer({ id: 'p-sel-halo', data: st.res.sel, getPosition: (i) => [cand[i].lon, cand[i].lat], radiusUnits: 'pixels', getRadius: (i) => 9 + 1.1 * Math.sqrt(rideOf(i)), getFillColor: rgba(gain, 60), transitions: { getRadius: 250 }, updateTriggers: { getRadius: key + st.p.capture + st.p.fare } }));
    L.push(new D.ScatterplotLayer({ id: 'p-sel', data: st.res.sel, pickable: true, getPosition: (i) => [cand[i].lon, cand[i].lat], radiusUnits: 'pixels', getRadius: (i) => 5.5 + 0.55 * Math.sqrt(rideOf(i)), getFillColor: rgba(gain, 255), stroked: true,
    getLineColor: (i) => (st.lock.has(i) ? rgba(gold, 255) : dk ? [255, 255, 255, 240] : [20, 30, 40, 240]), lineWidthUnits: 'pixels', getLineWidth: (i) => (st.lock.has(i) ? 3 : 1.6), updateTriggers: { getRadius: key + st.p.capture + st.p.fare, getLineColor: key, getLineWidth: key } }));
  }
  if (window.Modes) L.push(...window.Modes.hotRings(st.res.sel.map((i) => ({ id: cand[i].id, lon: cand[i].lon, lat: cand[i].lat, viable: true })), th));
  if (st.diff && st.showDiff) {
    L.push(new D.ScatterplotLayer({ id: 'p-d1', data: st.diff.onlyClip, getPosition: (i) => [cand[i].lon, cand[i].lat], radiusUnits: 'pixels', getRadius: 13, filled: false, stroked: true, getLineColor: rgba(loss, 255), lineWidthUnits: 'pixels', getLineWidth: 2.4 }));
    L.push(new D.ScatterplotLayer({ id: 'p-d2', data: st.diff.onlyExact, getPosition: (i) => [cand[i].lon, cand[i].lat], radiusUnits: 'pixels', getRadius: 13, filled: false, stroked: true, getLineColor: rgba(gold, 255), lineWidthUnits: 'pixels', getLineWidth: 2.4 }));
  }
  if (st.lock.size) L.push(new D.ScatterplotLayer({ id: 'p-lock', data: [...st.lock], getPosition: (i) => [cand[i].lon, cand[i].lat], radiusUnits: 'pixels', getRadius: 11, filled: false, stroked: true, getLineColor: rgba(gold, 255), lineWidthUnits: 'pixels', getLineWidth: 2 }));
  return L;
}
function click(info) {
  if (st.tool === 'area') {
    const c = info.coordinate; if (!c) return;
    st.blocks.push({ lon: c[0], lat: c[1], r: st.blockR }); schedule(); return;
  }
  if (!info || info.index == null || info.index < 0 || !info.layer) return;
  const id = info.layer.id; if (id !== 'p-cand' && id !== 'p-sel' && id !== 'p-sel3d') return;
  const i = id !== 'p-cand' ? info.object : info.index;
  if (st.lock.has(i)) st.lock.delete(i); else if (st.excl.has(i)) { st.excl.delete(i); st.lock.add(i); } else if (st.res.sel.includes(i) && !st.lock.has(i)) st.excl.add(i); else st.excl.add(i);
  schedule();
}
function heatLine(id) {
  const M = window.Modes, h = M && M.lay.heat ? M.heatOf(id) : null;
  return h ? `<span>Walk instead: ${h.walk.toFixed(0)} min over ${h.lst.toFixed(1)} °C surfaces, ${h.sun.toFixed(0)} min in sun${h.q === 4 ? ' · hottest quarter' : ''}</span>` : '';
}
function hover(info) {
  const tip = $('tip'), canvas = Cx().map.getCanvas();
  if (!info || info.index == null || info.index < 0 || !info.layer || (info.layer.id !== 'p-cand' && info.layer.id !== 'p-sel' && info.layer.id !== 'p-sel3d')) { tip.hidden = true; canvas.style.cursor = st.tool === 'area' ? 'crosshair' : ''; return; }
  const i = info.layer.id !== 'p-cand' ? info.object : info.index, c = st.cand[i], w = c.r8 / W0 * st.p.capture * Math.pow(st.p.fare, -st.p.elast);
  const status = st.lock.has(i) ? 'pinned' : st.excl.has(i) ? 'excluded' : st.res.sel.includes(i) ? 'in the plan' : 'not selected';
  tip.innerHTML = `<b>${Cx().esc(c.name)}</b><span>${status} · ${w.toFixed(0)} rides/day alone · click to ${st.excl.has(i) ? 'pin' : st.lock.has(i) ? 'reset' : 'exclude'}</span>` + heatLine(c.id); tip.hidden = false;
  canvas.style.cursor = st.tool === 'area' ? 'crosshair' : 'pointer';
  const tw = tip.offsetWidth, th = tip.offsetHeight; tip.style.left = Math.min(innerWidth - tw - 8, info.x + 16) + 'px'; tip.style.top = Math.max(8, Math.min(innerHeight - th - 8, info.y + 16)) + 'px';
}
async function enter() {
  buildPanel();
  if (!st.ready) {
    const get = (u) => fetch(u).then((r) => r.json());
    try {
      const [cand, lat] = await Promise.all([get('data/candidates.json'), get('data/milp_lattice.json')]);
      st.cand = cand; st.lattice = lat; st.inst = CL().makeInstance(cand); st.ready = true;
    } catch (e) { $('plBadge').textContent = 'data error'; return; }
  }
  solve();
  const C = Cx(), f = fitInfo();
  C.map.fitBounds(f.bounds, { padding: f.padding, maxZoom: f.maxZoom, duration: C.REDUCED ? 0 : 1100 });
}
/* what to frame: all candidates in the flat view, the chosen hubs in 3D (the columns are the subject there) */
function fitInfo() {
  if (!st.ready) return null;
  const C = Cx(), b = new maplibregl.LngLatBounds(), q = (a, p) => a.slice().sort((x, y) => x - y)[Math.floor(p * (a.length - 1))], d3 = window.View3D && window.View3D.on;
  const pts = d3 && st.res && st.res.sel.length ? st.res.sel.map((i) => st.cand[i]) : st.cand, lo = pts.map((c) => c.lon), la = pts.map((c) => c.lat), e = d3 ? 0 : 0.03;
  b.extend([q(lo, e), q(la, e)]); b.extend([q(lo, 1 - e), q(la, 1 - e)]);
  return { bounds: b, padding: C.isMobile() ? { top: 230, bottom: 150, left: 30, right: 30 } : { top: 110, bottom: 160, left: 420, right: 80 }, maxZoom: d3 ? 13 : 12 };
}
function exit() { $('tip').hidden = true; Cx().map.getCanvas().style.cursor = ''; }
window.Modes.register('plan', { enter, exit, layers, click, hover, fitInfo, theme() {}, state: st, solveNow: solve });
})();
