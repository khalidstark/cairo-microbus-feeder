/* Rebalancing replay: animated hubs and van flows over one simulated day, policy selector, KPIs.
 * Data: data/rebalance.json written by scripts/rebalance_*.py. DEMAND IS SIMULATED (gravity model calibrated to real TfC OD trips), not observed rides. */
(function () {
'use strict';
const $ = (id) => document.getElementById(id);
const Cx = () => window.CFZ;
const POL = { none: ['No rebalancing', 'baseline', [150, 160, 175]], threshold: ['Threshold rule', 'tuned heuristic', [240, 170, 60]], mincostflow: ['Min-cost flow', 'rolling, forecast-free', [170, 120, 240]],
  or_mpc: ['OR rolling-horizon', 'time-expanded MILP', [52, 200, 246]], rl_hagas: ['HAGAS-style RL', 'multi-agent, grouped', [255, 110, 150]] };
const SCN = { base: 'Normal day', surge: 'Demand surge', outage: 'Hub outage' };
const st = { data: null, scn: 'base', pol: 'or_mpc', t: 0, playing: false, speed: 1, last: 0, loaded: false, hover: null };

function frameAt(frames, t) {                      // interpolated inventory at fractional hour t (frames[h] = end of hour h)
  t = Math.max(0, Math.min(23.999, t)); const h = Math.min(frames.length - 1, Math.floor(t)), f = t - h, a = h === 0 ? null : frames[h - 1], b = frames[h];
  return { h, f, a, b };
}
function cur() { const s = st.data.scenarios[st.scn]; return s[st.pol] || s[Object.keys(s)[0]]; }
const pct = (v) => (v * 100).toFixed(1) + '%';
const fmt = (v, d = 0) => (v == null ? '–' : Cx().nf0.format(Math.round(v * 10 ** d) / 10 ** d));
function ci(k, key) { const c = k.kpis_ci && k.kpis_ci[key]; return c ? ` ± ${key === 'service_rate' ? (((c[1] - c[0]) / 2) * 100).toFixed(1) + ' pt' : fmt((c[1] - c[0]) / 2)}` : ''; }

function build() {
  const panel = document.createElement('aside'); panel.id = 'rebPanel'; panel.className = 'glass modepanel'; panel.setAttribute('aria-label', 'Rebalancing replay');
  panel.innerHTML = `<div class="mp-head"><div><p class="eyebrow">Rebalance mode</p><h2>A day of rebalancing</h2></div><span class="ms-badge" id="rbBadge">simulated</span></div>
  <div class="mp-scroll"><p class="mp-lead">Replay one simulated day at the hubs that pay at the base assumptions (the same set as Explore). Hubs fill or drain, vans move vehicles back. Same demand for every policy.</p>
   <p class="disclaimer" id="rbDisc"></p>
   <div class="ctl"><div class="ctl-top"><label>Scenario</label></div><div class="seg" id="rbScn" role="group" aria-label="Scenario"></div></div>
   <div class="ctl"><div class="ctl-top"><label>Policy</label><output id="rbPolHint"></output></div><div class="pol-list" id="rbPol"></div></div>
   <div class="legend3" id="rbLegend"></div></div>`;
  document.body.appendChild(panel);
  const kp = document.createElement('section'); kp.id = 'rebKpis'; kp.className = 'glass xkpis'; kp.setAttribute('aria-live', 'polite'); document.body.appendChild(kp);
  const bar = document.createElement('section'); bar.id = 'rebBar'; bar.className = 'glass';
  bar.innerHTML = `<button class="play" id="rbPlay" aria-label="Play or pause"><svg viewBox="0 0 24 24"><path id="rbPlayIcon" d="M8 5v14l11-7z"/></svg></button><div class="clock num" id="rbClock">00:00</div>
   <div class="tl"><canvas id="rbCanvas" height="34"></canvas><input type="range" id="rbSlider" min="0" max="24" step="0.01" value="0" aria-label="Time of day"></div>
   <div class="speed" role="group" aria-label="Speed"><button data-sp="1" aria-pressed="true">1×</button><button data-sp="3" aria-pressed="false">3×</button><button data-sp="8" aria-pressed="false">8×</button></div>`;
  document.body.appendChild(bar);
  $('rbScn').innerHTML = Object.keys(st.data.scenarios).map((k) => `<button class="chip${k === st.scn ? ' on' : ''}" data-s="${k}">${SCN[k] || k}</button>`).join('');
  $('rbDisc').innerHTML = '<b>Simulated demand.</b> ' + Cx().esc((st.data.meta && st.data.meta.disclaimer) || 'No Cairo e-bike or scooter trip records exist. Demand comes from our demand model with an assumed share won and an assumed commuter peak. Not observed rides.');
  $('rbLegend').innerHTML = '<div class="lg3"><i class="sw" style="background:rgb(52,200,246)"></i><span><b>Hub fill</b>: cyan balanced, orange nearly empty, violet nearly full</span></div><div class="lg3"><i class="sw" style="background:rgb(255,70,70)"></i><span><b>Red pulse</b>: trips lost in that hour (no vehicle)</span></div><div class="lg3"><i class="sw" style="background:rgb(255,210,63)"></i><span><b>Gold arcs</b>: vans relocating vehicles (in 3D, column height = vehicles at the hub)</span></div>';
  $('rbScn').addEventListener('click', (e) => { const b = e.target.closest('[data-s]'); if (!b) return; st.scn = b.dataset.s; $('rbScn').querySelectorAll('.chip').forEach((c) => c.classList.toggle('on', c === b)); refresh(); });
  $('rbPlay').addEventListener('click', () => play(!st.playing));
  $('rbSlider').addEventListener('input', () => { st.t = +$('rbSlider').value; play(false); upd(); });
  bar.querySelectorAll('[data-sp]').forEach((b) => b.addEventListener('click', () => { st.speed = +b.dataset.sp; bar.querySelectorAll('[data-sp]').forEach((c) => c.setAttribute('aria-pressed', c === b)); }));
}
function refresh() {
  const s = st.data.scenarios[st.scn];
  $('rbPol').innerHTML = st.data.policies.filter((p) => s[p]).map((p) => {
    const k = s[p].kpis, c = POL[p] || [p, '', [200, 200, 200]];
    return `<button class="pol" data-p="${p}" aria-pressed="${p === st.pol}"><i style="background:rgb(${c[2].join(',')})"></i><span><b>${c[0]}</b><small>${c[1]}</small></span><span class="pv">${pct(k.service_rate)}</span></button>`;
  }).join('');
  $('rbPol').querySelectorAll('.pol').forEach((b) => b.addEventListener('click', () => { st.pol = b.dataset.p; refresh(); }));
  const k = cur().kpis, base = s.none ? s.none.kpis : null, d = (key, inv) => (base && st.pol !== 'none' ? `<span style="color:var(--${(k[key] - base[key]) * inv >= 0 ? 'gain' : 'loss'})">${k[key] - base[key] >= 0 ? '+' : '−'}${fmt(Math.abs(k[key] - base[key]))} vs none</span>` : 'EGP / simulated day'.slice(0, 0) + '');
  const cp = cur();
  $('rebKpis').innerHTML = [
    ['Service rate', pct(k.service_rate), 'of simulated trips served' + ci(cp, 'service_rate')], ['Lost trips', fmt(k.lost_trips), (base && st.pol !== 'none' ? d('lost_trips', -1) : 'no vehicle at hub') + ci(cp, 'lost_trips')],
    ['Relocation', fmt(k.reloc_km) + ' km', 'van distance'], ['Cost', (k.cost_egp / 1000).toFixed(1) + 'k', 'EGP incl. lost-trip penalty'], ['Net CO₂', fmt(k.co2_kg) + ' kg', 'per day, negative = saved']
  ].map((x, i) => `<div class="kpi${i === 2 || i === 4 ? ' hide-s' : ''}"><span class="k-l"${x[0] === 'Service rate' ? ' data-s="Service"' : ''}>${x[0]}</span><b>${x[1]}</b><span class="k-s">${x[2]}</span></div>`).join('');
  upd(); Cx().redraw();
}
function drawTimeline() {
  const cv = $('rbCanvas'); if (!cv || !st.data) return; const dpr = devicePixelRatio || 1, w = cv.clientWidth; cv.width = w * dpr; cv.height = 34 * dpr;
  const g = cv.getContext('2d'); g.scale(dpr, dpr); g.clearRect(0, 0, w, 34);
  const fr = cur().frames, lost = fr.map((f) => (f.lost || []).reduce((a, b) => a + b, 0)), mx = Math.max(1, ...lost), cs = getComputedStyle(document.documentElement);
  const bw = w / 24; g.fillStyle = cs.getPropertyValue('--loss').trim() || '#f0803c';
  lost.forEach((v, h) => { const bh = Math.max(1, (v / mx) * 28); g.globalAlpha = 0.85; g.fillRect(h * bw + 2, 32 - bh, bw - 4, bh); });
  g.globalAlpha = 1; g.fillStyle = cs.getPropertyValue('--muted').trim(); g.font = '9px sans-serif'; [0, 6, 12, 18].forEach((h) => g.fillText(String(h).padStart(2, '0'), h * bw + 2, 9));
}
function upd() {
  const hh = Math.floor(st.t), mm = Math.floor((st.t - hh) * 60); $('rbClock').textContent = String(Math.min(23, hh)).padStart(2, '0') + ':' + String(mm).padStart(2, '0');
  $('rbSlider').value = st.t; const sl = $('rbSlider'); sl.style.setProperty('--p', (st.t / 24) * 100 + '%'); drawTimeline();
}
function play(on) {
  st.playing = on; $('rbPlayIcon').setAttribute('d', on ? 'M7 5h4v14H7zM13 5h4v14h-4z' : 'M8 5v14l11-7z'); st.last = performance.now();
  if (on) Cx().kick();
}
function animating() { return st.loaded && true; }
function tick(now) { if (st.playing) { st.t = Math.max(0, st.t + Math.max(0, now - st.last) / 1000 * st.speed * 0.9); if (st.t >= 24) st.t = 0; upd(); } st.last = now; }

function layers(th, now) {
  if (!st.loaded) return [];
  tick(now);
  const D = window.deck, C = Cx(), dk = th === 'dark', hubs = st.data.hubs, fr = cur().frames, { h, f, a, b } = frameAt(fr, st.t);
  const invAt = (i) => { const prev = a ? a.inv[i] : hubs[i].fleet0, nxt = b.inv[i]; return prev + (nxt - prev) * f; };
  const fill = (i) => Math.max(0, Math.min(1.25, invAt(i) / Math.max(1, hubs[i].cap)));
  const col = (i) => { const x = fill(i); const bal = [52, 200, 246], low = [240, 128, 60], high = [150, 100, 235];
    const t = x < 0.5 ? (0.5 - x) / 0.5 : (x - 0.5) / 0.5, tgt = x < 0.5 ? low : high, k = Math.pow(Math.min(1, t), 1.1); return [0, 1, 2].map((j) => Math.round(bal[j] + (tgt[j] - bal[j]) * k)); };
  const pulse = C.REDUCED ? 0.5 : (Math.sin(now / 260) + 1) / 2;
  const moves = (b.moves || []).map((m) => ({ s: hubs[m[0]], t: hubs[m[1]], n: m[2] }));
  const L = [];
  const V3 = window.View3D, d3 = !!(V3 && V3.on), hs = V3 ? V3.hs() : 1, colH = (i) => (5 + 4 * Math.max(0, invAt(i))) * hs;
  moves.forEach((m) => { const km = C.haversine(m.s.lat, m.s.lon, m.t.lat, m.t.lon); m.path = V3 ? V3.arc([m.s.lon, m.s.lat], [m.t.lon, m.t.lat], 0, d3 ? (24 + 9 * km) * hs : 0, 24) : [[m.s.lon, m.s.lat], [m.t.lon, m.t.lat]]; m.ts = m.path.map((_, k) => 0.08 + 0.84 * (k / (m.path.length - 1))); });
  const mk = h + '|' + st.scn + st.pol + d3 + hs;
  if (d3) L.push(new D.PathLayer({ id: 'r-arcs3d', data: moves, getPath: (d) => d.path, getColor: [255, 210, 63, 120], getWidth: (d) => 1.5 + Math.min(5, d.n * 0.6), widthUnits: 'pixels', capRounded: true, jointRounded: true, updateTriggers: { getPath: mk } }));
  else L.push(new D.ArcLayer({ id: 'r-arcs', data: moves, getSourcePosition: (d) => [d.s.lon, d.s.lat], getTargetPosition: (d) => [d.t.lon, d.t.lat], getSourceColor: [255, 210, 63, 90], getTargetColor: [255, 210, 63, 230], getWidth: (d) => 1.5 + Math.min(5, d.n * 0.6), widthUnits: 'pixels', greatCircle: false, getHeight: 0.3 }));
  if (!C.REDUCED) L.push(new D.TripsLayer({ id: 'r-vans', data: moves, getPath: (d) => d.path, getTimestamps: (d) => d.ts, getColor: dk ? [255, 236, 150, 255] : [150, 100, 0, 255], widthUnits: 'pixels', getWidth: (d) => 3 + Math.min(5, d.n * 0.6), trailLength: 0.22, currentTime: f, fadeTrail: true, capRounded: true, jointRounded: true, updateTriggers: { getPath: mk, getTimestamps: mk } }));
  L.push(new D.ScatterplotLayer({ id: 'r-lost', data: hubs.map((hb, i) => ({ hb, l: (b.lost || [])[i] || 0 })).filter((d) => d.l > 0), getPosition: (d) => [d.hb.lon, d.hb.lat], radiusUnits: 'pixels', getRadius: (d) => 16 + Math.min(26, d.l * 1.4) + pulse * 6, filled: false, stroked: true, getLineColor: [255, 70, 70, 120 + pulse * 120], lineWidthUnits: 'pixels', getLineWidth: 2, updateTriggers: { getRadius: Math.round(pulse * 20), getLineColor: Math.round(pulse * 20) + '|' + st.t } }));
  const key = Math.round(st.t * 20) + st.scn + st.pol + th;
  if (d3) {
    L.push(new D.ScatterplotLayer({ id: 'r-foot', data: hubs, getPosition: (d) => [d.lon, d.lat], radiusUnits: 'meters', getRadius: V3.radius(7) * 1.8, getFillColor: (d, { index }) => [...col(index), 50], updateTriggers: { getFillColor: key, getRadius: C.map.getZoom() } }));
    L.push(new D.ColumnLayer({ id: 'r-hubs3d', data: hubs, pickable: true, diskResolution: 18, radius: V3.radius(7), extruded: true, getPosition: (d) => [d.lon, d.lat], getElevation: (d, { index }) => colH(index),
      getFillColor: (d, { index }) => [...col(index), 250], material: { ambient: 0.55, diffuse: 0.6, shininess: 24, specularColor: [60, 64, 70] }, autoHighlight: true, highlightColor: dk ? [255, 255, 255, 70] : [0, 0, 0, 50], updateTriggers: { getElevation: key + hs, getFillColor: key } }));
  } else {
    L.push(new D.ScatterplotLayer({ id: 'r-halo', data: hubs, getPosition: (d) => [d.lon, d.lat], radiusUnits: 'pixels', getRadius: (d, { index }) => 9 + 2.2 * Math.sqrt(hubs[index].cap), getFillColor: (d, { index }) => [...col(index), 46], updateTriggers: { getFillColor: key } }));
    L.push(new D.ScatterplotLayer({ id: 'r-hubs', data: hubs, pickable: true, getPosition: (d) => [d.lon, d.lat], radiusUnits: 'pixels', getRadius: (d, { index }) => 5 + 1.5 * Math.sqrt(Math.max(0, invAt(index))), getFillColor: (d, { index }) => [...col(index), 255], stroked: true,
      getLineColor: dk ? [255, 255, 255, 230] : [20, 30, 40, 230], lineWidthUnits: 'pixels', getLineWidth: 1.4, updateTriggers: { getRadius: key, getFillColor: key } }));
  }
  return L;
}
function hover(info) {
  const tip = $('tip');
  if (!info || info.index == null || info.index < 0 || !info.layer || (info.layer.id !== 'r-hubs' && info.layer.id !== 'r-hubs3d')) { tip.hidden = true; return; }
  const hb = st.data.hubs[info.index], { a, b, f } = frameAt(cur().frames, st.t), prev = a ? a.inv[info.index] : hb.fleet0, inv = prev + (b.inv[info.index] - prev) * f;
  tip.innerHTML = `<b>${Cx().esc(hb.name)}</b><span>${Math.round(inv)} of ${hb.cap} vehicles · ${(b.lost || [])[info.index] || 0} trips lost this hour</span>`; tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight; tip.style.left = Math.min(innerWidth - w - 8, info.x + 16) + 'px'; tip.style.top = Math.max(8, Math.min(innerHeight - h - 8, info.y + 16)) + 'px';
}
async function enter() {
  if (!st.data) {
    try { st.data = await fetch('data/rebalance.json').then((r) => r.json()); } catch (e) { return; }
    if (!st.data.scenarios[st.scn]) st.scn = Object.keys(st.data.scenarios)[0];
    if (!st.data.policies.includes(st.pol)) st.pol = st.data.policies[0];
    build(); st.loaded = true; window.addEventListener('resize', drawTimeline);
  }
  const C = Cx(), f = fitInfo();
  C.map.fitBounds(f.bounds, { padding: f.padding, maxZoom: f.maxZoom, duration: C.REDUCED ? 0 : 1100 });
  st.t = 0; refresh(); play(!C.REDUCED);
}
function fitInfo() {
  if (!st.loaded) return null;
  const C = Cx(), b = new maplibregl.LngLatBounds(), d3 = window.View3D && window.View3D.on, e = d3 ? 0.08 : 0;   // in 3D frame the core, not the two outlying hubs
  const q = (v, p) => v.slice().sort((x, y) => x - y)[Math.round(p * (v.length - 1))], lo = st.data.hubs.map((h) => h.lon), la = st.data.hubs.map((h) => h.lat);
  b.extend([q(lo, e), q(la, e)]); b.extend([q(lo, 1 - e), q(la, 1 - e)]);
  return { bounds: b, padding: C.isMobile() ? { top: 190, bottom: 200, left: 30, right: 30 } : { top: 110, bottom: 220, left: 400, right: 80 }, maxZoom: 12.6 };
}
function exit() { play(false); $('tip').hidden = true; }
window.Modes.register('rebal', { enter, exit, layers, hover, fitInfo, click() {}, animating, theme() { drawTimeline(); }, state: st });
})();
