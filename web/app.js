/* Cairo feeder zones: static MapLibre + deck.gl app. No network calls beyond tiles, fonts, CDN scripts. */
(() => {
'use strict';

// ---------- constants ----------
const STYLES = {
  dark: 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json',
  light: 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json'
};
const W0 = 0.08; // base share of today's paid last-leg riders won by the feeder (revealed-behaviour model, analysis_v2)
const BASE = { fare: 1, capture: W0, umax: 8, life: 24, elast: 1.2 };
const EC = { capex: 26900, theft: 0.10, ops: 800, ins: 60, overhead: 400, reb: 2, fee: 0.03, zoneOpex: 1500, hubCapex: 15000, hubLife: 36 };
const RAMPS = {
  dark:  { loss: [240, 128, 60],  mid: [150, 158, 172], gain: [52, 200, 246] },
  light: { loss: [194, 65, 12],   mid: [120, 128, 140], gain: [10, 116, 184] }
};
const GOLD = { dark: [255, 210, 63], light: [217, 154, 0] };
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const $ = (id) => document.getElementById(id);
const isMobile = () => matchMedia('(max-width: 820px)').matches;

// ---------- economics (exact model from the brief) ----------
function erlangFleet(A, maxB) {
  let B = 1;
  for (let n = 1; n < 600; n++) { B = (A * B) / (n + A * B); if (B <= maxB) return n; }
  return 600;
}
function fixedPerVehicle(life) { return EC.capex / life + (EC.capex * EC.theft) / 12 + EC.ops + EC.ins + EC.overhead; }
function econ(z, p) {
  const rideMin = (z.ride_km / 15) * 60 + 1;
  const fare = (8 + 1.5 * rideMin) * 0.85 * p.fare;
  const c = fare * (1 - EC.fee) - 15 * (z.ride_km / 30) - 0.1 - EC.reb;
  const rides = (z.rides_day * p.capture) / W0 * Math.pow(p.fare, -(p.elast == null ? 1.2 : p.elast));
  const A = (rides * 0.12 / 60) * (rideMin + 8);
  const fleet = Math.max(2, Math.ceil(erlangFleet(A, 0.10) / (1 - 0.15)), Math.ceil(rides / p.umax));
  const F = fixedPerVehicle(p.life);
  const fixed = EC.zoneOpex + EC.hubCapex / EC.hubLife;
  const profit = rides * 30 * c - fleet * F - fixed;
  const needed = c > 0 ? (fleet * F + fixed) / (30 * c * fleet) : Infinity;
  return { rideMin, fare, c, rides, fleet, F, fixed, profit, needed, delivered: rides / fleet, capex: fleet * EC.capex + EC.hubCapex };
}

// ---------- state ----------
const S = {
  zones: [], arcs: {}, tt: [], kpis: null, routes: null,
  p: { ...BASE }, E: [], ver: 0,
  sel: null, pilot: false, pilotPrev: null,
  theme: 'dark', hover: null, medianKm: 2.3, maxAlight: 1, pilotIds: [], arcData: null
};
let map, overlay, raf = null, lastT = 0;


// ---------- formatting ----------
const MINUS = '−';
const nf0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1, minimumFractionDigits: 1 });
function fmtN(n) { return (n < 0 ? MINUS : '') + nf0.format(Math.abs(Math.round(n))); }
function fmtSigned(n) { return (n < 0 ? MINUS : n > 0 ? '+' : '') + nf0.format(Math.abs(Math.round(n))); }
function fmtK(n, signed = true) {
  const a = Math.abs(n), s = n < 0 ? MINUS : signed && n > 0 ? '+' : '';
  if (a >= 1e6) return s + (a / 1e6).toFixed(2) + 'M';
  if (a >= 1e3) return s + (a / 1e3).toFixed(a >= 1e5 ? 0 : 1) + 'k';
  return s + Math.round(a);
}
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// ---------- colour ----------
function profitT(p) {
  const s = Math.log10(1 + Math.abs(p) / 2000) / Math.log10(1 + 150000 / 2000);
  return Math.sign(p) * Math.min(1, s);
}
function colorFor(p, theme) {
  const r = RAMPS[theme], t = profitT(p), tgt = t < 0 ? r.loss : r.gain, k = Math.pow(Math.abs(t), 0.75);
  return [0, 1, 2].map((i) => Math.round(r.mid[i] + (tgt[i] - r.mid[i]) * k));
}
const rgba = (c, a) => [c[0], c[1], c[2], a];

// ---------- geo helpers ----------
const M_LAT = 111320;
function ringPath(lon, lat, rM, n = 120) {
  const out = [];
  for (let i = 0; i <= n; i++) {
    const a = (i / n) * Math.PI * 2;
    out.push([lon + (rM * Math.cos(a)) / (M_LAT * Math.cos((lat * Math.PI) / 180)), lat + (rM * Math.sin(a)) / M_LAT]);
  }
  return out;
}
function curve(a, b, bend = 0.22, n = 28) {
  const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, dx = b[0] - a[0], dy = b[1] - a[1];
  const c = [mx - dy * bend, my + dx * bend], pts = [];
  for (let i = 0; i <= n; i++) {
    const t = i / n, u = 1 - t;
    pts.push([u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1]]);
  }
  return pts;
}
function haversine(a, b, c, d) {
  const R = 6371, r = Math.PI / 180, dLat = (c - a) * r, dLon = (d - b) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

// context for the mode modules (js/modes.js, planner.js, rebalance.js)
window.CFZ = { kick: () => kick(), S, $, RAMPS, GOLD, REDUCED, isMobile, esc, fmtK, fmtN, fmtSigned, nf0, rgba, ringPath, curve, haversine, pad: () => pad(),
  get map() { return map; }, get overlay() { return overlay; }, fitInfo: () => fitInfo(), redraw: () => setLayers(performance.now()), recompute: () => recompute(), theme: () => S.theme };

// ---------- boot ----------
async function boot() {
  const q = new URLSearchParams(location.search);
  let theme = q.get('theme');
  if (theme !== 'light' && theme !== 'dark') {
    try { theme = localStorage.getItem('cfz-theme'); } catch (e) { theme = null; }
  }
  if (theme !== 'light' && theme !== 'dark') theme = matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  S.theme = theme;
  document.documentElement.dataset.theme = theme;

  const get = (u) => fetch(u).then((r) => r.text()).then((t) => JSON.parse(t.replace(/(-?)\b(Infinity|NaN)\b/g, 'null')));
  [S.zones, S.arcs, S.tt, S.kpis, S.routes, S.v2] = await Promise.all([
    get('data/zones.json'), get('data/arcs.json'), get('data/tomtom.json'), get('data/kpis.json'), get('data/routes.geojson'), get('data/v2.json').catch(() => null)
  ]);
  S.byId = new Map(S.zones.map((z) => [z.id, z]));
  S.maxAlight = Math.max(...S.zones.map((z) => z.alight_day));
  const kms = S.zones.map((z) => z.ride_km).sort((a, b) => a - b);
  S.medianKm = kms[Math.floor(kms.length / 2)];
  S.pilotIds = [...S.zones].sort((a, b) => b.profit_premium - a.profit_premium).slice(0, 5).map((z) => z.id);

  initMap();
  initControls();
  buildEvidence();
  recompute();
  applyThemeUi();
  if (window.Modes) Modes.init();
  if (window.View3D) View3D.init();

  const m = /z=(\d+)/.exec(location.hash);
  if (m && S.byId.has(+m[1])) setTimeout(() => select(+m[1]), 900);
  if (/pilot/.test(location.hash)) setTimeout(() => setPilot(true), 900);
}

function initMap() {
  map = new maplibregl.Map({
    container: 'map', style: STYLES[S.theme], center: [31.25, 30.05], zoom: isMobile() ? 9.9 : 10.7,
    minZoom: 8, maxZoom: 17, attributionControl: false, dragRotate: false, touchPitch: false
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.AttributionControl({ compact: true, customAttribution: 'Data: Transport for Cairo, WorldPop, TomTom' }), 'bottom-right');
  overlay = new deck.MapboxOverlay({ interleaved: false, layers: [], onHover, onClick });
  map.addControl(overlay);
  map.on('load', () => { setLayers(performance.now()); setTimeout(() => $('splash').classList.add('gone'), 350); });
  map.on('error', (e) => { if (!map.loaded()) console.warn('map error', e && e.error && e.error.message); });
  setTimeout(() => $('splash').classList.add('gone'), 4000);
  $('splash').addEventListener('transitionend', () => { $('splash').hidden = true; });
  if (isMobile()) $('hint').textContent = 'Tap a glowing node to see where its riders go next'; else $('hint').textContent = 'Click a glowing node to see where its riders go next';
}

// ---------- recompute ----------
function recompute() {
  S.ver++;
  S.E = S.zones.map((z) => econ(z, S.p));
  S.zones.forEach((z, i) => { z._e = S.E[i]; z._c = colorFor(z._e.profit, S.theme); });
  updateKpis();
  updateControlLabels();
  if (S.sel != null) { if (S.arcData) S.arcData = buildArcs(S.byId.get(S.sel)); renderDetail(); }
  const d3 = is3D(), lk = $('lgSize');
  if (lk) lk.lastChild.textContent = d3 ? 'column height = feeder rides / day' : 'circle area = modelled alighting';
  if (window.Modes && Modes.lay.heatData) {
    const v = S.zones.filter((z) => z._e.profit > 0), hot = (z) => { const h = Modes.heatOf(z.id); return h && h.q === 4; };
    Modes.heatNote(Modes.active() ? '' : v.filter(hot).length + ' of ' + v.length + ' profitable zones here have a hottest-quarter walk (' + S.zones.filter(hot).length + ' of the ' + S.zones.length + ' shown).');
  }
  setLayers(performance.now());
}
const is3D = () => !!(window.View3D && View3D.on);
const colH = (z) => (6 + 0.8 * z._e.rides) * View3D.hs();   // column height: 0.8 screen px per feeder ride per day (metres = px x metres-per-pixel)

function updateKpis() {
  const viable = S.zones.filter((z) => z._e.profit > 0);
  const sum = (f) => viable.reduce((a, z) => a + f(z._e), 0);
  $('kViable').textContent = viable.length;
  $('kViableS').textContent = 'of top ' + S.zones.length + ' shown';
  $('kViableS').title = 'The map shows the top ' + S.zones.length + ' interchanges by modelled demand, of ' + S.kpis.hub.base_all_x.n_candidates + ' candidates scanned';
  $('kRides').textContent = nf0.format(Math.round(sum((e) => e.rides)));
  $('kVeh').textContent = nf0.format(sum((e) => e.fleet));
  $('kCapex').textContent = viable.length ? (sum((e) => e.capex) / 1e6).toFixed(1) + 'M' : '0';
  const profit = sum((e) => e.profit);
  const pe = $('kProfit');
  if (viable.length) {
    pe.textContent = fmtK(profit);
    pe.style.color = 'var(--gain)';
    $('kProfitS').textContent = 'EGP, viable set';
  } else {
    const best = Math.max(...S.zones.map((z) => z._e.profit));
    pe.textContent = 'none';
    pe.style.color = 'var(--loss)';
    $('kProfitS').textContent = 'best zone ' + fmtK(best) + ' EGP';
  }
  // break-even gauge: viable set if any, else all zones
  const set = viable.length ? viable : S.zones;
  const cost = set.reduce((a, z) => a + z._e.fleet * z._e.F + z._e.fixed, 0);
  const cap = set.reduce((a, z) => a + 30 * z._e.c * z._e.fleet, 0);
  const rides = set.reduce((a, z) => a + z._e.rides, 0), veh = set.reduce((a, z) => a + z._e.fleet, 0);
  setGauge(rides / veh, cap > 0 ? cost / cap : Infinity, viable.length ? 'viable set' : 'all zones');
}
function setGauge(delivered, needed, label) {
  const max = 12;
  $('gFill').style.width = Math.min(100, (delivered / max) * 100) + '%';
  $('gMark').style.left = 'calc(' + Math.min(100, (isFinite(needed) ? needed : max) / max * 100) + '% - 1px)';
  const ok = delivered >= needed;
  $('gFill').style.background = ok ? 'var(--gain)' : 'var(--loss)';
  $('gText').textContent = (isFinite(needed) ? 'needs ' + nf1.format(needed) : 'unreachable at this fare') + ' · delivers ' + nf1.format(delivered) + ' (' + label + ')';
}

// ---------- controls ----------
function initControls() {
  const sl = { fare: $('rFare'), capture: $('rCap'), umax: $('rUmax'), life: $('rLife'), elast: $('rEl') };
  const conv = { fare: (v) => +v, capture: (v) => +v / 100, umax: (v) => +v, life: (v) => +v, elast: (v) => +v };
  Object.entries(sl).forEach(([k, el]) => {
    el.addEventListener('input', () => { S.p[k] = conv[k](el.value); recompute(); });
  });
  document.querySelectorAll('[data-fare]').forEach((b) => b.addEventListener('click', () => setFare(+b.dataset.fare)));
  $('btnReset').addEventListener('click', () => {
    S.p = { ...BASE }; syncSliders(); if (S.pilot) setPilot(false); recompute();
  });
  $('ctlToggle').addEventListener('click', () => {
    const open = $('ctlToggle').getAttribute('aria-expanded') !== 'true';
    $('ctlToggle').setAttribute('aria-expanded', open); $('ctlBody').hidden = !open;
  });
  $('btnTheme').addEventListener('click', toggleTheme);
  $('dTheme').addEventListener('click', toggleTheme);
  $('btnPilot').addEventListener('click', () => setPilot(!S.pilot));
  $('dPilot').addEventListener('click', () => setPilot(!S.pilot));
  $('btnEvidence').addEventListener('click', openEvidence);
  $('dEv').addEventListener('click', openEvidence);
  $('evClose').addEventListener('click', closeEvidence);
  $('scrim').addEventListener('click', closeEvidence);
  $('btnClose').addEventListener('click', deselect);
  $('sheetHandle').addEventListener('click', toggleSheet);
  $('dCtl').addEventListener('click', () => setCtlOpen(!document.body.classList.contains('ctl-open')));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { if (!$('evidence').hidden) closeEvidence(); else if (document.body.classList.contains('ctl-open')) setCtlOpen(false); else if (S.sel != null) deselect(); }
  });
  const sel = $('selZone');
  sel.innerHTML = '<option value="">Choose a zone…</option>' + [...S.zones].sort((a, b) => a.rank - b.rank)
    .map((z) => `<option value="${z.id}">#${z.rank} · ${esc(z.name)}</option>`).join('');
  sel.addEventListener('change', () => { if (sel.value !== '') select(+sel.value); if (isMobile()) setCtlOpen(false); });
  // pilot box
  const box = document.createElement('div');
  box.id = 'pilotBox'; box.hidden = true;
  box.innerHTML = '<h4>Pilot shortlist · top 5 at ×1.6 fare</h4><ol class="pilot-list">' +
    S.pilotIds.map((id, i) => { const z = S.byId.get(id); return `<li><button data-id="${id}"><span class="n">${i + 1}</span><span class="nm">${esc(z.name)}</span><span class="pf">${fmtK(z.profit_premium)}</span></button></li>`; }).join('') + '</ol>';
  $('ctlBody').insertBefore(box, $('ctlBody').firstChild);
  box.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => { select(+b.dataset.id); if (isMobile()) setCtlOpen(false); }));
  syncSliders();
}
function setCtlOpen(open) {
  document.body.classList.toggle('ctl-open', open);
  $('dCtl').classList.toggle('on', open);
  if (open) { $('ctlToggle').setAttribute('aria-expanded', 'true'); $('ctlBody').hidden = false; }
}
function setFare(f) { S.p.fare = f; syncSliders(); recompute(); }
function syncSliders() {
  $('rFare').value = S.p.fare; $('rCap').value = S.p.capture * 100; $('rUmax').value = S.p.umax; $('rLife').value = S.p.life; $('rEl').value = S.p.elast;
  document.querySelectorAll('.chip').forEach((c) => c.classList.toggle('on', Math.abs(+c.dataset.fare - S.p.fare) < 0.001));
}
function updateControlLabels() {
  const typ = econ({ ride_km: S.medianKm, rides_day: 100 }, S.p).fare;
  $('oFare').textContent = '×' + S.p.fare.toFixed(2) + ' · EGP ' + typ.toFixed(1) + ' / ride';
  $('oCap').textContent = (S.p.capture * 100).toFixed(1).replace(/\.0$/, '') + '%';
  $('oUmax').textContent = S.p.umax.toFixed(1) + ' rides/veh/day';
  $('oEl').textContent = S.p.elast.toFixed(1);
  $('oLife').textContent = S.p.life + ' months';
  $('hLife').textContent = 'Fixed cost EGP ' + nf0.format(Math.round(fixedPerVehicle(S.p.life))) + ' per vehicle per month (capex, theft, ops, insurance, overhead).';
  $('ctlSummary').textContent = '×' + S.p.fare.toFixed(2) + ' · ' + (S.p.capture * 100).toFixed(1).replace(/\.0$/, '') + '% · ' + S.p.umax + '/d · ' + S.p.life + 'mo';
  [['rFare', 0.8, 2.5], ['rCap', 2, 30], ['rUmax', 4, 12], ['rLife', 9, 48], ['rEl', 0.5, 2]].forEach(([id, a, b]) => {
    const el = $(id); el.style.setProperty('--p', ((+el.value - a) / (b - a)) * 100 + '%');
  });
  $('rFare').setAttribute('aria-valuetext', 'multiplier ' + S.p.fare.toFixed(2) + ', about EGP ' + typ.toFixed(1) + ' per ride');
  syncSliders();
}

// ---------- theme ----------
function toggleTheme() {
  S.theme = S.theme === 'dark' ? 'light' : 'dark';
  try { localStorage.setItem('cfz-theme', S.theme); } catch (e) { /* ignore */ }
  document.documentElement.dataset.theme = S.theme;
  map.setStyle(STYLES[S.theme]);
  applyThemeUi();
  recompute();
  if (window.Modes) Modes.themeChanged();
}
function applyThemeUi() {
  const light = S.theme === 'light';
  $('btnTheme').setAttribute('aria-label', light ? 'Switch to dark theme' : 'Switch to light theme');
  document.querySelector('meta[name=theme-color]').content = light ? '#eef1f4' : '#0b0f14';
}

// ---------- selection ----------
function select(id, opts = {}) {
  const z = S.byId.get(id); if (!z) return;
  S.sel = id;
  S.arcData = buildArcs(z);
  document.body.classList.add('has-detail');
  $('detail').hidden = false;
  $('detail').classList.remove('full'); $('sheetHandle').setAttribute('aria-expanded', 'false');
  if (isMobile()) setCtlOpen(false);
  $('selZone').value = id;
  history.replaceState(null, '', '#z=' + id + (S.pilot ? '&pilot' : ''));
  renderDetail(true);
  if (opts.fly !== false) fitZone();
  setLayers(performance.now()); kick();
}
function deselect() {
  S.sel = null; S.arcData = null;
  document.body.classList.remove('has-detail');
  $('detail').hidden = true; $('selZone').value = '';
  history.replaceState(null, '', location.pathname + location.search);
  setLayers(performance.now());
}
function toggleSheet() {
  const full = $('detail').classList.toggle('full');
  $('sheetHandle').setAttribute('aria-expanded', full);
  if (!full) $('detailBody').scrollTop = 0;
}
function pad() {
  if (isMobile()) {
    const h = $('detail').hidden ? 0 : $('detail').offsetHeight;
    return { top: $('kpis').getBoundingClientRect().bottom + 12, bottom: h + 90, left: 24, right: 24 };
  }
  return { top: 90, bottom: 150, left: 380, right: S.sel != null ? 430 : 80 };
}
function zoneBounds(z) {
  const b = new maplibregl.LngLatBounds([z.lon, z.lat], [z.lon, z.lat]);
  (S.arcs[z.id] || []).forEach((a) => b.extend([a[0], a[1]]));
  b.extend(ringPath(z.lon, z.lat, 1500, 8)[0]);
  return b;
}
function fitZone() {
  const z = S.byId.get(S.sel); if (!z) return;
  map.fitBounds(zoneBounds(z), { padding: pad(), maxZoom: 13.6, duration: REDUCED ? 0 : 1500, essential: true });
}
/* what the camera should frame right now (used when the 3D view is switched on or off) */
function fitInfo() {
  if (window.Modes && Modes.active()) return Modes.fitInfo();
  const z = S.sel != null ? S.byId.get(S.sel) : null;
  if (z) return { bounds: zoneBounds(z), padding: pad(), maxZoom: 13.6 };
  const b = new maplibregl.LngLatBounds(), q = (a, p) => a.slice().sort((x, y) => x - y)[Math.floor(p * (a.length - 1))];
  const pts = S.pilot ? S.pilotIds.map((id) => S.byId.get(id)) : S.zones, e = S.pilot ? 0 : 0.04, lo = pts.map((p) => p.lon), la = pts.map((p) => p.lat);
  b.extend([q(lo, e), q(la, e)]); b.extend([q(lo, 1 - e), q(la, 1 - e)]);
  return { bounds: b, padding: isMobile() ? { top: 260, bottom: 150, left: 30, right: 30 } : { top: 110, bottom: 170, left: 400, right: 200 }, maxZoom: 12.4 };
}

// ---------- pilot ----------
function setPilot(on) {
  if (on === S.pilot) return;
  S.pilot = on;
  [$('btnPilot'), $('dPilot')].forEach((b) => b.setAttribute('aria-pressed', on));
  $('pilotBox').hidden = !on;
  if (on) {
    S.pilotPrev = S.p.fare; S.p.fare = 1.6; syncSliders(); recompute();
    const b = new maplibregl.LngLatBounds();
    S.pilotIds.forEach((id) => { const z = S.byId.get(id); b.extend([z.lon, z.lat]); });
    if (S.sel != null) deselect();
    map.fitBounds(b, { padding: isMobile() ? { top: 190, bottom: 160, left: 40, right: 40 } : { top: 130, bottom: 170, left: 400, right: 120 }, maxZoom: 12.4, duration: REDUCED ? 0 : 1400 });
    if (!isMobile()) { $('ctlToggle').setAttribute('aria-expanded', 'true'); $('ctlBody').hidden = false; }
  } else {
    if (S.pilotPrev != null) { S.p.fare = S.pilotPrev; syncSliders(); }
    recompute();
  }
  kick();
}

// ---------- arcs ----------
function buildArcs(z) {
  const list = S.arcs[z.id] || [];
  const maxShare = Math.max(...list.map((a) => a[2]), 0.001);
  const rides = S.E[S.zones.indexOf(z)] ? z._e.rides : z.rides_day;
  const out = list.map((a, i) => {
    const path = curve([z.lon, z.lat], [a[0], a[1]], i % 2 ? 0.2 : -0.2);
    const delay = (i / Math.max(1, list.length)) * 0.55;
    return {
      i, share: a[2], km: a[3], dest: [a[0], a[1]], path, path3: window.View3D ? View3D.arc([z.lon, z.lat], [a[0], a[1]], z._e && is3D() ? colH(z) : 0, (26 + 22 * a[3]) * View3D.hs()) : path,
      ts: path.map((_, k) => delay + (k / (path.length - 1)) * 0.95),
      w: 1.6 + (a[2] / maxShare) * 5.4
    };
  });
  return { arcs: out, rings: [1500, 3000].map((r) => ({ r, path: ringPath(z.lon, z.lat, r) })), maxShare };
}

// ---------- layers ----------
function setLayers(now) {
  if (!overlay || !S.zones.length) return;
  const th = S.theme, gold = GOLD[th], gain = RAMPS[th].gain;
  const sel = S.sel != null ? S.byId.get(S.sel) : null;
  const pulse = REDUCED ? 0.5 : (Math.sin(now / 420) + 1) / 2;
  const trip = REDUCED ? 0.9 : ((now / 1000) * 0.5) % 1.9;
  const nodeR = (z) => 160 + 900 * Math.sqrt(z.alight_day / S.maxAlight);
  const dim = sel != null ? 0.45 : 1, d3 = is3D();
  const L = [];
  if (window.Modes) L.push(...Modes.under(th));

  L.push(new deck.GeoJsonLayer({
    id: 'routes', data: S.routes, stroked: false, filled: false, lineWidthUnits: 'pixels',
    getLineWidth: (f) => (f.properties.kind === 'metro' ? 2 : f.properties.kind === 'bus' ? 0.5 : 0.8),
    lineWidthMinPixels: 0.4,
    getLineColor: (f) => {
      const k = f.properties.kind, dk = th === 'dark';
      if (k === 'metro') return rgba(gold, dk ? 210 : 230);
      if (k === 'bus') return dk ? [150, 160, 175, 16] : [80, 95, 110, 18];
      return dk ? [170, 185, 205, sel ? 30 : 46] : [60, 80, 100, sel ? 34 : 52];
    },
    updateTriggers: { getLineColor: [th, sel != null] }
  }));

  if (window.Modes && Modes.active()) { overlay.setProps({ layers: L.concat(Modes.layers(th, now)) }); return; }
  if (S.arcData && sel) {
    const A = S.arcData;
    L.push(new deck.PathLayer({
      id: 'rings', data: A.rings, getPath: (d) => d.path, getColor: rgba(gain, th === 'dark' ? 170 : 200), widthUnits: 'pixels', getWidth: 1.4,
      getDashArray: [5, 4], dashJustified: true, extensions: [new deck.PathStyleExtension({ dash: true })]
    }));
    L.push(new deck.PathLayer({
      id: 'arc-base', data: A.arcs, pickable: true, getPath: (d) => (d3 ? d.path3 : d.path), updateTriggers: { getPath: d3 + '|' + S.ver }, getColor: rgba(gain, th === 'dark' ? 90 : 110),
      widthUnits: 'pixels', getWidth: (d) => d.w, capRounded: true, jointRounded: true, autoHighlight: true, highlightColor: rgba(gain, 220)
    }));
    L.push(new deck.TripsLayer({
      id: 'arc-flow', data: A.arcs, getPath: (d) => (d3 ? d.path3 : d.path), updateTriggers: { getPath: d3 + '|' + S.ver }, getTimestamps: (d) => d.ts, getColor: th === 'dark' ? [190, 240, 255, 255] : [6, 80, 130, 255],
      widthUnits: 'pixels', getWidth: (d) => d.w + 0.8, trailLength: 0.5, currentTime: trip, fadeTrail: true, capRounded: true, jointRounded: true
    }));
    L.push(new deck.ScatterplotLayer({
      id: 'dest', data: A.arcs, pickable: true, getPosition: (d) => d.dest, getRadius: (d) => 3 + 5 * (d.share / A.maxShare),
      radiusUnits: 'pixels', getFillColor: rgba(gain, 235), stroked: true, getLineColor: th === 'dark' ? [11, 15, 20, 255] : [255, 255, 255, 255], lineWidthUnits: 'pixels', getLineWidth: 1.5
    }));
  }

  // nodes: flat circles, or in 3D columns whose height is feeder rides per day
  const key = S.ver + '|' + S.sel + '|' + th;
  if (d3) {
    L.push(new deck.ScatterplotLayer({
      id: 'foot', data: S.zones, getPosition: (z) => [z.lon, z.lat], radiusUnits: 'meters', getRadius: View3D.radius(6) * 1.9,
      getFillColor: (z) => rgba(z._c, (th === 'dark' ? 46 : 40) * (z.id === S.sel ? 1 : dim)), updateTriggers: { getFillColor: key, getRadius: map.getZoom() }
    }));
    L.push(new deck.ColumnLayer({
      id: 'nodes3d', data: S.zones, pickable: true, diskResolution: 18, radius: View3D.radius(6), extruded: true, getPosition: (z) => [z.lon, z.lat], getElevation: colH,
      getFillColor: (z) => rgba(z._c, z.id === S.sel ? 255 : Math.round(225 * dim + 30)), material: { ambient: 0.55, diffuse: 0.6, shininess: 24, specularColor: [60, 64, 70] },
      autoHighlight: true, highlightColor: th === 'dark' ? [255, 255, 255, 70] : [0, 0, 0, 50], transitions: { getElevation: 350 },
      updateTriggers: { getFillColor: key, getElevation: S.ver + '|' + map.getZoom() }
    }));
    L.push(new deck.ScatterplotLayer({
      id: 'caps', data: S.zones.filter((z) => z._e.profit > 0), getPosition: (z) => [z.lon, z.lat, colH(z) + 2], radiusUnits: 'meters', getRadius: View3D.radius(6) * 0.92, filled: false, stroked: true,
      getLineColor: th === 'dark' ? [255, 255, 255, 235] : [20, 30, 40, 235], lineWidthUnits: 'pixels', getLineWidth: 1.6, updateTriggers: { getPosition: S.ver + '|' + map.getZoom(), getRadius: map.getZoom() }
    }));
  } else {
    L.push(new deck.ScatterplotLayer({
      id: 'halo', data: S.zones, getPosition: (z) => [z.lon, z.lat], getRadius: (z) => nodeR(z) * 1.9, radiusMinPixels: 6, radiusMaxPixels: 28,
      getFillColor: (z) => rgba(z._c, (th === 'dark' ? 42 : 36) * (z.id === S.sel ? 1 : dim)), updateTriggers: { getFillColor: key }
    }));
    L.push(new deck.ScatterplotLayer({
      id: 'nodes', data: S.zones, pickable: true, getPosition: (z) => [z.lon, z.lat], getRadius: nodeR, radiusMinPixels: 3.5, radiusMaxPixels: 17,
      getFillColor: (z) => rgba(z._c, z.id === S.sel ? 255 : Math.round(235 * dim + 20)),
      stroked: true, lineWidthUnits: 'pixels', getLineWidth: (z) => (z._e.profit > 0 ? 1.6 : 0.7),
      getLineColor: (z) => (z._e.profit > 0 ? (th === 'dark' ? [255, 255, 255, 240] : [20, 30, 40, 240]) : (th === 'dark' ? [0, 0, 0, 90] : [255, 255, 255, 160])),
      updateTriggers: { getFillColor: key, getLineWidth: key, getLineColor: key }
    }));
  }
  if (window.Modes) L.push(...Modes.hotRings(S.zones.map((z) => ({ id: z.id, lon: z.lon, lat: z.lat, viable: z._e.profit > 0 })), th));

  if (S.pilot) {
    const pz = S.pilotIds.map((id, i) => ({ z: S.byId.get(id), n: i + 1 }));
    L.push(new deck.ScatterplotLayer({
      id: 'pilot-ring', data: pz, billboard: true, getPosition: (d) => [d.z.lon, d.z.lat, d3 ? colH(d.z) : 0], radiusUnits: 'pixels', getRadius: 17 + pulse * 7,
      filled: false, stroked: true, getLineColor: rgba(gold, 230 - pulse * 120), lineWidthUnits: 'pixels', getLineWidth: 2.4,
      updateTriggers: { getRadius: Math.round(pulse * 20) }
    }));
    L.push(new deck.TextLayer({
      id: 'pilot-n', data: pz, getPosition: (d) => [d.z.lon, d.z.lat, d3 ? colH(d.z) : 0], getText: (d) => String(d.n), getSize: 15, getColor: rgba(gold, 255),
      getPixelOffset: [0, -30], fontWeight: 700, fontFamily: 'Fraunces, Georgia, serif', outlineWidth: 4, outlineColor: th === 'dark' ? [10, 14, 20, 255] : [255, 255, 255, 255], fontSettings: { sdf: true }, getTextAnchor: 'middle', getAlignmentBaseline: 'center'
    }));
  }
  if (sel) {
    L.push(new deck.ScatterplotLayer({
      id: 'sel-pulse', data: [sel], getPosition: (z) => [z.lon, z.lat], radiusUnits: 'pixels', getRadius: 16 + pulse * 16, filled: false, stroked: true,
      getLineColor: rgba(sel._c, 240 - pulse * 200), lineWidthUnits: 'pixels', getLineWidth: 2.2, updateTriggers: { getRadius: Math.round(pulse * 30), getLineColor: Math.round(pulse * 30) + key }
    }));
    L.push(new deck.ScatterplotLayer({
      id: 'zone', data: [sel], getPosition: (z) => [z.lon, z.lat], radiusUnits: 'meters', getRadius: 60, radiusMinPixels: 7,
      getFillColor: rgba(gold, 70), stroked: true, getLineColor: rgba(gold, 255), lineWidthUnits: 'pixels', getLineWidth: 2
    }));
  }
  overlay.setProps({ layers: L });
}

function kick() {
  if (raf || REDUCED) return;
  const loop = (t) => {
    if (S.sel == null && !S.pilot && !(window.Modes && Modes.animating())) { raf = null; return; }
    if (t - lastT > 32) { lastT = t; setLayers(t); }
    raf = requestAnimationFrame(loop);
  };
  raf = requestAnimationFrame(loop);
}

// ---------- hover / click ----------
function onClick(info) {
  if (window.Modes && Modes.active()) return Modes.click(info);
  if (info.layer && (info.layer.id === 'nodes' || info.layer.id === 'nodes3d') && info.object) select(info.object.id);
}
function onHover(info) {
  if (window.Modes && Modes.active()) return Modes.hover(info);
  const tip = $('tip');
  const canvas = map.getCanvas();
  if (!info || !info.object || !info.layer || isMobile() && false) { tip.hidden = true; canvas.style.cursor = ''; return; }
  const id = info.layer.id === 'nodes3d' ? 'nodes' : info.layer.id, o = info.object;
  let html = '';
  if (id === 'nodes') {
    const ht = window.Modes && Modes.lay.heat ? Modes.heatOf(o.id) : null;
    html = `<b>${esc(o.name)}</b><span>${fmtSigned(o._e.profit)} EGP/month · ${nf0.format(Math.round(o._e.rides))} rides/day · ${o._e.fleet} vehicles</span>` +
      (ht ? `<span>Walk instead: ${ht.walk.toFixed(0)} min over ${ht.lst.toFixed(1)} °C surfaces, ${ht.sun.toFixed(0)} min in sun${ht.q === 4 ? ' · hottest quarter' : ''}</span>` : '');
  } else if (id === 'arc-base' || id === 'dest') {
    const z = S.byId.get(S.sel);
    html = `<b>${o.km.toFixed(2)} km onward</b><span>${(o.share * 100).toFixed(1)}% of ${esc(z.name)}'s onward flow · about ${(z._e.rides * o.share).toFixed(1)} rides/day</span>`;
  } else { tip.hidden = true; return; }
  canvas.style.cursor = id === 'nodes' ? 'pointer' : 'default';
  tip.innerHTML = html; tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.min(innerWidth - w - 8, info.x + 16) + 'px';
  tip.style.top = Math.max(8, Math.min(innerHeight - h - 8, info.y + 16)) + 'px';
}

// ---------- detail ----------
function pickPair(z) {
  let recs = S.tt.filter((r) => r.x === z.id), note = '';
  if (!recs.length) {
    let best = null, bd = 1e9;
    for (const id of new Set(S.tt.map((r) => r.x))) {
      const o = S.byId.get(id); if (!o) continue;
      const d = haversine(z.lat, z.lon, o.lat, o.lon);
      if (d < bd) { bd = d; best = id; }
    }
    if (best != null && bd <= 8) {
      recs = S.tt.filter((r) => r.x === best);
      note = `No TomTom pair sampled at this interchange. Nearest sampled pair: ${S.byId.get(best).name} (${bd.toFixed(1)} km away).`;
    }
  }
  if (!recs.length) return null;
  recs = [...recs].sort((a, b) => b.rides - a.rides);
  return { r: recs[0], note };
}
function modeCard(z) {
  const e = z._e, pr = pickPair(z);
  if (!pr) return `<p class="note">No TomTom sample within 8 km. Modelled values only: scooter ${e.rideMin.toFixed(0)} min for ${z.ride_km} km.</p>`;
  const r = pr.r;
  const walk = r.walk_s / 60, car = r.car_peak_s / 60, carOff = r.car_off_s / 60;
  const scRide = (r.walk_km / 15) * 60 + 1;
  const scFare = (8 + 1.5 * scRide) * 0.85 * S.p.fare;
  const mb = 8 + car;
  const rows = [
    { n: 'Walk', m: walk, real: true, cost: 'EGP 0', sub: r.walk_km.toFixed(1) + ' km, TomTom pedestrian' },
    { n: 'Feeder scooter', m: scRide, real: false, cost: 'EGP ' + scFare.toFixed(0), sub: '15 km/h + 1 min unlock, on ' + r.walk_km.toFixed(1) + ' km' },
    { n: 'Car, peak', m: car, real: true, cost: 'EGP ' + (12 + 6 * r.car_km).toFixed(0), sub: r.car_km.toFixed(1) + ' km, Mon 08:00 TomTom · off-peak ' + carOff.toFixed(0) + ' min', costAssumed: true },
    { n: 'Microbus', m: mb, real: false, cost: 'EGP ~10', sub: '8 min wait + road time at peak' }
  ];
  const best = Math.min(...rows.map((x) => x.m)), mx = Math.max(...rows.map((x) => x.m));
  const tb = rows.map((x) => `<tr><td>${x.n}<span class="tag ${x.real ? 'real' : 'assm'}">${x.real ? 'TomTom' : 'assumed'}</span></td>
    <td><div class="bar ${x.m === best ? 'best' : x.real ? 'real' : ''}" style="width:${Math.max(4, (x.m / mx) * 100)}%"></div></td>
    <td class="v"><b>${x.m.toFixed(0)} min</b><small>${x.cost}${x.costAssumed ? ' (assumed)' : ''}</small></td></tr>`).join('');
  return `<table class="modes" aria-label="Mode comparison">${tb}</table>
    <p class="note">Pair: ${esc(pr.r.x_name)} to a cell ${r.euclid_dn_km.toFixed(1)} km away. ${rows.map((x) => '').join('')}Times tagged TomTom are real routing results; the other rows and every EGP figure are our assumptions. ${esc(pr.note)}</p>`;
}
function hourlySvg(z) {
  const h = z.hourly, mx = Math.max(...h, 1), W = 300, H = 46;
  const bw = W / 24;
  const bars = h.map((v, i) => `<rect x="${(i * bw + 1).toFixed(1)}" y="${(H - (v / mx) * H).toFixed(1)}" width="${(bw - 2).toFixed(1)}" height="${((v / mx) * H).toFixed(1)}" rx="1.5" fill="var(--gain)" opacity="${v ? .75 : .15}"/>`).join('');
  const lab = [0, 6, 12, 18, 23].map((i) => `<text x="${(i * bw + bw / 2).toFixed(1)}" y="${H + 12}" text-anchor="middle">${String(i).padStart(2, '0')}h</text>`).join('');
  return `<svg class="chart" viewBox="0 0 ${W} ${H + 16}" role="img" aria-label="Relative hourly alighting profile, 24 hours">${bars}${lab}</svg>`;
}
function profitCurve(z, fares) { return fares.map((f) => econ(z, { ...S.p, fare: f }).profit); }
function breakevenSvg(z) {
  const W = 320, H = 132, m = { l: 6, r: 6, t: 14, b: 20 };
  const f0 = 0.8, f1 = 2.5, N = 69;
  const fares = Array.from({ length: N }, (_, i) => f0 + ((f1 - f0) * i) / (N - 1));
  const ys = profitCurve(z, fares);
  let lo = Math.min(0, ...ys), hi = Math.max(0, ...ys); const span = hi - lo || 1; lo -= span * 0.06; hi += span * 0.06;
  const X = (f) => m.l + ((f - f0) / (f1 - f0)) * (W - m.l - m.r), Y = (v) => m.t + (1 - (v - lo) / (hi - lo)) * (H - m.t - m.b);
  const pts = fares.map((f, i) => [X(f), Y(ys[i])]);
  const d = 'M' + pts.map((p) => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('L');
  const y0 = Y(0);
  const area = d + `L${X(f1)},${y0}L${X(f0)},${y0}Z`;
  let be = null;
  for (let i = 1; i < N; i++) if (ys[i - 1] < 0 && ys[i] >= 0) { be = fares[i - 1] + ((0 - ys[i - 1]) / (ys[i] - ys[i - 1])) * (fares[i] - fares[i - 1]); break; }
  const uid = 'c' + z.id;
  const typ = (f) => econ({ ride_km: S.medianKm, rides_day: 100 }, { ...S.p, fare: f }).fare;
  const cur = X(S.p.fare), curY = Y(econ(z, S.p).profit);
  const ticks = [1, 1.6, 2, 2.5].map((f) => `<text x="${X(f)}" y="${H - 5}" text-anchor="middle">×${f}</text>`).join('');
  return `<svg class="chart" id="beSvg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Monthly profit versus fare multiplier for this zone${be ? ', break-even at multiplier ' + be.toFixed(2) : ', no break-even in range'}">
    <defs><clipPath id="${uid}a"><rect x="0" y="0" width="${W}" height="${y0}"/></clipPath><clipPath id="${uid}b"><rect x="0" y="${y0}" width="${W}" height="${H}"/></clipPath></defs>
    <path d="${area}" fill="var(--gain)" opacity=".22" clip-path="url(#${uid}a)"/><path d="${area}" fill="var(--loss)" opacity=".22" clip-path="url(#${uid}b)"/>
    <line x1="${m.l}" x2="${W - m.r}" y1="${y0}" y2="${y0}" stroke="var(--line-2)" stroke-dasharray="3 3"/>
    <line x1="${X(1)}" x2="${X(1)}" y1="${m.t}" y2="${H - m.b}" stroke="var(--faint)" stroke-dasharray="2 3"/>
    <path d="${d}" fill="none" stroke="var(--gain)" stroke-width="2" clip-path="url(#${uid}a)"/><path d="${d}" fill="none" stroke="var(--loss)" stroke-width="2" clip-path="url(#${uid}b)"/>
    ${!be && ys[0] > 0 ? `<text x="${W - m.r}" y="${m.t - 3}" text-anchor="end">profitable across ×0.8 to ×2.5</text>` : be ? `<circle cx="${X(be)}" cy="${y0}" r="3.5" fill="var(--bg)" stroke="var(--text)" stroke-width="1.5"/><text x="${X(be)}" y="${y0 - 8}" text-anchor="${be > 2 ? 'end' : 'start'}" style="fill:var(--text)">break-even ×${be.toFixed(2)} · EGP ${typ(be).toFixed(0)}</text>` : `<text x="${W - m.r}" y="${m.t - 3}" text-anchor="end">no break-even up to ×2.5</text>`}
    <line x1="${cur}" x2="${cur}" y1="${m.t}" y2="${H - m.b}" stroke="var(--accent)" stroke-width="1.2"/><circle cx="${cur}" cy="${curY}" r="4" fill="var(--accent)"/>
    <text x="${X(1) + 3}" y="${H - m.b - 4}">today</text>${ticks}
    <g id="beHover" hidden><line id="beLine" y1="${m.t}" y2="${H - m.b}" stroke="var(--muted)"/><text id="beTxt" y="${m.t - 3}" style="fill:var(--text)"></text></g>
  </svg>`;
}
function mcBar() {
  const mc = S.kpis.mc, [p5, p50, p95] = mc.profit_month_p5_p50_p95, W = 320, lo = Math.min(p5, 0) * 1.05, hi = p95 * 1.05;
  const X = (v) => 6 + ((v - lo) / (hi - lo)) * (W - 12);
  return `<svg class="chart" viewBox="0 0 ${W} 54" role="img" aria-label="Portfolio monthly profit, 5th to 95th percentile ${fmtK(p5)} to ${fmtK(p95)} EGP, median ${fmtK(p50)}">
    <rect x="6" y="16" width="${W - 12}" height="10" rx="5" fill="var(--chip)"/>
    <rect x="${X(p5)}" y="16" width="${X(Math.min(0, p95)) - X(p5)}" height="10" fill="var(--loss)" opacity=".55"/>
    <rect x="${X(0)}" y="16" width="${X(p95) - X(0)}" height="10" fill="var(--gain)" opacity=".55"/>
    <line x1="${X(0)}" x2="${X(0)}" y1="10" y2="32" stroke="var(--text)"/><circle cx="${X(p50)}" cy="21" r="5" fill="var(--panel-solid)" stroke="var(--text)" stroke-width="2"/>
    <text x="6" y="46">p5 ${fmtK(p5)}</text><text x="${X(p50)}" y="46" text-anchor="middle" style="fill:var(--text)">median ${fmtK(p50)}</text><text x="${W - 6}" y="46" text-anchor="end">p95 ${fmtK(p95)}</text><text x="${X(0)}" y="7" text-anchor="middle">0</text></svg>`;
}
function heatCard(z) {
  const h = window.Modes ? Modes.heatOf(z.id) : null; if (!h) return '';
  const m = Modes.lay.heatData.meta, [l10, l50, l90] = m.lst_p10_p50_p90, pos = Math.max(0, Math.min(100, ((h.lst - m.lo_c) / (m.hi_c - m.lo_c)) * 100)), med = ((l50 - m.lo_c) / (m.hi_c - m.lo_c)) * 100;
  const grad = 'linear-gradient(90deg,' + m.stops.map((c) => `rgb(${c.join(',')})`).join(',') + ')';
  return `<div class="sec"><h3>Heat on the walk <small>Landsat, summer</small></h3>
    <div class="stats heat3"><div class="stat"><span>Surface temp.</span><b>${h.lst.toFixed(1)} °C</b><small>all hubs ${l10}–${l90}</small></div>
      <div class="stat"><span>In direct sun</span><b>${h.sun.toFixed(0)} min</b><small>of a ${h.walk.toFixed(0)} min walk, 15:00</small></div>
      <div class="stat"><span>Shaded</span><b>${(h.shade * 100).toFixed(0)}%</b><small>buildings + trees</small></div></div>
    <div class="hbar" role="img" aria-label="Mean surface temperature on this hub's egress walks: ${h.lst.toFixed(1)} degrees, network median ${l50}" style="background:${grad}"><i class="med" style="left:${med}%"></i><i class="me" style="left:${pos}%"></i></div>
    <div class="lg-scale"><span>${m.lo_c} °C</span><span>median hub ${l50}</span><span>${m.hi_c} °C</span></div>
    <p class="note">${h.q === 4 ? '<b>Hottest quarter of all candidate hubs.</b> ' : h.q === 1 ? 'Coolest quarter of all candidate hubs. ' : ''}Flow-weighted over this hub's 1.5–3 km destination cells. Landsat land-surface temperature (summer median 2021–25, about 10:30): roofs, asphalt and soil, not air or felt temperature; ±2 °C. Hubs differ by only ${(l90 - l10).toFixed(1)} °C (10th–90th percentile), so heat is not in the profit model; see Evidence.</p></div>`;
}
function renderDetail(reset) {
  const z = S.byId.get(S.sel); if (!z) return;
  const e = z._e, body = $('detailBody'), scroll = reset ? 0 : body.scrollTop;
  const viable = e.profit > 0, pilotIdx = S.pilotIds.indexOf(z.id);
  const vcol = viable ? 'var(--gain)' : 'var(--loss)';
  const pp = z.prob_profit;
  body.innerHTML = `
    <div class="d-rank"><b>#${z.rank}</b> of ${S.kpis.hub.base_all_x.n_candidates} candidates ${pilotIdx >= 0 ? '<b class="gold">pilot ' + (pilotIdx + 1) + '</b>' : ''}</div>
    <h2 class="d-name">${esc(z.name)}</h2>
    <p class="d-meta">${z.routes} routes (${z.micro_routes} microbus) · ${z.terminating} terminate here · metro ${nf0.format(z.metro_dist_m)} m away</p>
    <div class="verdict" style="border-color:${vcol}"><span class="vd" style="background:${vcol}"></span>
      <div><strong>${viable ? 'Viable at these settings' : 'Loses money at these settings'}</strong><span>fare ×${S.p.fare.toFixed(2)} · wins ${(S.p.capture * 100).toFixed(1).replace(/\.0$/, '')}% of paid last-leg riders · break-even fare EGP ${z.breakeven_fare.toFixed(0)} (base)</span></div>
      <div class="big" style="color:${vcol}">${fmtK(e.profit)}<br><small style="font-family:var(--f-body);font-size:10px;color:var(--muted)">EGP / month</small></div></div>
    <div class="stats">
      <div class="stat"><span>Alights / day</span><b>${nf0.format(z.alight_day)}</b><small>modelled proxy</small></div>
      <div class="stat"><span>Onward flow</span><b>${nf0.format(Math.round(z.band_flow))}</b><small>1.5–3 km, /day</small></div>
      <div class="stat"><span>Feeder rides</span><b>${nf0.format(Math.round(e.rides))}</b><small>per day</small></div>
      <div class="stat"><span>Vehicles</span><b>${e.fleet}</b><small>Erlang-B, 10% block</small></div>
      <div class="stat"><span>Rides/veh/day</span><b style="color:${e.delivered >= e.needed ? 'var(--gain)' : 'var(--loss)'}">${e.delivered.toFixed(1)}</b><small>needs ${isFinite(e.needed) ? e.needed.toFixed(1) : 'n/a'}</small></div>
      <div class="stat"><span>Capex</span><b>${(e.capex / 1e6).toFixed(2)}M</b><small>EGP</small></div>
    </div>
    <div class="sec"><h3>Probability of profit <small>Monte-Carlo, base ranges</small></h3>
      <div class="pb-row"><span>Share of ${nf0.format(S.kpis.mc.N)} draws with profit &gt; 0</span><b>${(pp * 100).toFixed(0)}%</b></div>
      <div class="probbar" role="img" aria-label="${(pp * 100).toFixed(0)} percent probability of profit"><i style="width:${pp * 100}%"></i></div></div>
    <div class="sec"><h3>Where riders go next <small>${(S.arcs[z.id] || []).length} destination cells</small></h3>
      <p class="note" style="margin:0">Arcs show the top onward cells, width by share of this interchange's in-band flow. Dashed rings mark 1.5 km and 3 km; the gold disc is the proposed ~60 m geofenced hub zone.</p></div>
    <div class="sec"><h3>Mode comparison <small>one X to Y pair</small></h3>${modeCard(z)}</div>
    ${heatCard(z)}
    <div class="sec"><h3>Break-even <small>profit vs fare level</small></h3>${breakevenSvg(z)}
      <p class="note" id="beNote">Blue above zero, orange below. Other sliders held at current settings.</p></div>
    <div class="sec"><h3>Uncertainty <small>top-20 portfolio, kpis.mc</small></h3>${mcBar()}
      <p class="note">P(portfolio profit &gt; 0) = ${(S.kpis.mc.prob_portfolio_profit_positive * 100).toFixed(0)}% overall; ${(S.kpis.mc.prob_if_fare_mult_le_1 * 100).toFixed(0)}% when fare ≤ ×1, ${(S.kpis.mc.prob_if_fare_mult_ge_1p5 * 100).toFixed(0)}% when ≥ ×1.5.</p></div>
    <div class="sec"><h3>Hourly alighting <small>relative proxy</small></h3>${hourlySvg(z)}
      <p class="note">Flat across service hours: no hourly OD source, so we do not claim a peak shape.</p></div>`;
  body.scrollTop = scroll;
  const svg = $('beSvg');
  if (svg) {
    const f0 = 0.8, f1 = 2.5;
    svg.addEventListener('pointermove', (ev) => {
      const r = svg.getBoundingClientRect(), x = ((ev.clientX - r.left) / r.width) * 320;
      const f = Math.min(f1, Math.max(f0, f0 + ((x - 6) / 308) * (f1 - f0)));
      const p = econ(z, { ...S.p, fare: f }).profit;
      $('beNote').textContent = `At fare ×${f.toFixed(2)} (EGP ${econ({ ride_km: S.medianKm, rides_day: 100 }, { ...S.p, fare: f }).fare.toFixed(1)} per ride): ${fmtSigned(p)} EGP/month.`;
    });
  }
}

// ---------- evidence ----------
function v2Note() {
  const v = S.v2; if (!v) return '';
  return `<section><h3>Version 2: capture re-based on real behaviour</h3>
    <div class="big-nums"><div class="bn"><b style="color:var(--gain)">${v.revealed.n_profitable} / ${v.n_candidates}</b><span>pay if the e-bike wins ${(v.w_prior * 100).toFixed(0)}% of today's paid-egress riders</span></div>
    <div class="bn"><b style="color:var(--loss)">${v.wage.n_profitable} / ${v.n_candidates}</b><span>pay under wage-based willingness to pay</span></div>
    <div class="bn"><b>${(v.w_star_best * 100).toFixed(1)}%</b><span>break-even share at the best hub (median ${(v.w_star_top20_median * 100).toFixed(1)}% over the top 20)</span></div></div>
    <p>The Explore sliders use this model: demand comes from behaviour observed in the TfC survey, and the slider sets the share of those riders the feeder wins. The earlier flat 5% capture model gave ${S.kpis.hub.base_all_x.n_profitable} of ${v.n_candidates}; the Plan and Rebalance tabs still run on it. Observed: ${(v.paid_egress_share * 100).toFixed(1)}% of microbus trips already end with a paid motorised leg. 20-hub portfolio profit: EGP ${v.revealed.portfolio_p5_p50_p95.map((x) => fmtK(x)).join(' / ')} per month (p5 / p50 / p95), P(profit) ${(v.revealed.prob_profit * 100).toFixed(0)}%; under wage-based willingness to pay ${v.wage.portfolio_p5_p50_p95.map((x) => fmtK(x)).join(' / ')}, P(profit) ${(v.wage.prob_profit * 100).toFixed(0)}%.</p></section>`;
}
function heatEvidence() {
  const h = S.v2 && S.v2.heat; if (!h) return '';
  const row = (lab, d) => `<tr><td>${lab}</td><td>${d.n_viable}</td><td>${(d.top20_overlap * 100).toFixed(0)}%</td><td>${d.spearman_profit_rank.toFixed(2)}</td></tr>`;
  return `<section><h3>Heat: measured exposure, assumed response</h3>
    <div class="big-nums"><div class="bn"><b>${h.lst_p10.toFixed(1)}–${h.lst_p90.toFixed(1)} °C</b><span>surface temperature on hub egress walks (10th–90th percentile of ${h.n_hubs} hubs, ±${h.unc.toFixed(0)} °C retrieval error)</span></div>
    <div class="bn"><b>${h.sun_p50.toFixed(0)} of ${h.walk_p50.toFixed(0)} min</b><span>of the median walk is in direct sun at 15:00</span></div>
    <div class="bn"><b>${h.viable_hot} / ${h.n_viable}</b><span>profitable hubs sit in the hottest quarter of walks (${h.viable_cool} in the coolest)</span></div></div>
    <p><b>Measured:</b> Landsat land-surface temperature (summer median 2021–25, about 10:30 local) and modelled building and tree shade along each hub's 1.5–3 km walks. This is the temperature of roofs, asphalt and soil, not air temperature and not what a person feels. The street fabric is uniformly hot, so hubs barely differ; profitable hubs are in the dense core, which is slightly cooler and shadier (rank correlation of exposure with profit ${h.spearman.toFixed(2)}).</p>
    <p><b>Sensitivity, not a finding.</b> No Cairo evidence links heat to mode choice or walking speed, so heat is not in the profit model. If we <em>assume</em> a response, the picture moves like this (base ${h.base.n_viable} profitable hubs):</p>
    <table class="tbl"><tr><th>Assumed response</th><th>viable</th><th>top-20 overlap</th><th>rank corr.</th></tr>
    ${row('Relative: demand shifts toward hotter walks, elasticity 1', h.b1)}${row('Summer daytime: sun-exposed hot minutes count +50%', h.b2)}${row('Same, blended over the year (weight 1/6)', h.b2y)}</table>
    <p style="margin-top:8px">The shifts are smaller than the ranking uncertainty already reported (no hub is confidently in the top 20). Shade at the hub and on the first 300 m is the practical lever, not rerouting.</p></section>`;
}
function buildEvidence() {
  const k = S.kpis, c = k.calibration, ab = k.hub_premium.ablation, mc = k.mc;
  const bands = c.empirical_length_bands;
  const maxB = Math.max(...Object.values(bands));
  const bandRows = Object.entries(bands).map(([lab, v]) => `<div class="spear"><span>${lab.replace(/[()\]]/g, '').replace(', ', '–')} km</span><i class="${lab.startsWith('(1.5') ? 'top' : ''}" style="width:${(v / maxB) * 100}%"></i><span>${(v * 100).toFixed(0)}%</span></div>`).join('');
  const abRows = Object.entries(ab).map(([n, a], i) => {
    const label = { calibrated_beta_jobs_pop_poi: 'Calibrated (TfC OD, β 0.153)', 'no_calibration_uniform_attraction_beta0.5': 'No calibration, uniform, β 0.5', 'no_calibration_assumed_poi_weights_beta0.5': 'No calibration, assumed POI, β 0.5', calibrated_beta_pop_only_attraction: 'Calibrated β, population-only' }[n] || n;
    const cls = i === 0 ? 'hl' : n.startsWith('no_cal') ? 'bad' : '';
    return `<tr class="${cls}"><td>${label}</td><td>${nf0.format(Math.round(a.total_rides_day))}</td><td>${(a.total_rides_day / ab.calibrated_beta_jobs_pop_poi.total_rides_day).toFixed(2)}×</td><td>${a.n_profitable}</td><td>${(a.top20_overlap * 100).toFixed(0)}%</td></tr>`;
  }).join('');
  const sw = k.hub_premium.sweep.map((s) => `<tr><td>${(s.budget / 1e6).toFixed(0)}M</td><td>${s.milp_zones}</td><td>${fmtK(s.milp_profit_month)}</td><td>${fmtK(s.greedy_demand)}</td><td>${fmtK(s.greedy_throughput)}</td><td>${fmtK(s.random)}</td></tr>`).join('');
  const heatKeys = Object.entries(mc.prob_by_capture_fare);
  const caps = [...new Set(heatKeys.map(([n]) => n.split(' | ')[0]))], fares = [...new Set(heatKeys.map(([n]) => n.split(' | ')[1]))];
  const hv = (cap, fa) => mc.prob_by_capture_fare[cap + ' | ' + fa];
  const heatCell = (v) => `<div style="background:color-mix(in srgb, var(--gain) ${Math.round(v * 80)}%, var(--chip));color:${v > .55 ? '#04121b' : 'var(--text)'}">${(v * 100).toFixed(0)}%</div>`;
  const heat = `<div class="heat"><div class="h"></div>${fares.map((f) => `<div class="h">${f.replace('fare x', '×').replace(/[()\]]/g, '').replace(', ', '–')}</div>`).join('')}` +
    caps.map((cp) => `<div class="r">${cp.replace('capture ', '').replace(/[()\]]/g, '').replace(', ', '–')}</div>${fares.map((f) => heatCell(hv(cp, f))).join('')}`).join('') + '</div>';
  const sp = Object.entries(mc.spearman_with_profit).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 6);
  const spRows = sp.map(([n, v], i) => `<div class="spear"><span>${n.replace(/_/g, ' ')}</span><i class="${i === 0 ? 'top' : ''}" style="width:${Math.abs(v) * 100}%"></i><span>${v.toFixed(2)}</span></div>`).join('');
  const base = k.hub.base_all_x, prem = k.hub_premium.base_all_x;
  $('evBody').innerHTML = `
    <section><h3>The honest headline</h3>
      <div class="big-nums"><div class="bn"><b style="color:var(--loss)">${base.n_profitable} / ${base.n_candidates}</b><span>profitable at today's fare (~EGP 20)</span></div>
      <div class="bn"><b style="color:var(--gain)">${prem.n_profitable} / ${prem.n_candidates}</b><span>profitable at ×1.6 (~EGP 32)</span></div>
      <div class="bn"><b>${mc.spearman_with_profit.fare_mult.toFixed(2)}</b><span>Spearman: fare vs profit, the dominant driver</span></div></div>
      <p>Profitable at base: ${base.n_profitable} of ${base.n_candidates}; at ×1.6: ${prem.n_profitable}. The story is <b>where, and at what price or partnership</b> a feeder zone works. At ×1.6, ${prem.n_profitable} interchanges clear break-even with ${nf0.format(prem.vehicles_profitable)} vehicles and EGP ${(prem.capex_profitable / 1e6).toFixed(1)}M capex. The map shows the top ${S.zones.length} by modelled demand.</p></section>
    ${v2Note()}${heatEvidence()}
    <section><h3>Demand model: calibrated on real trips</h3>
      <div class="big-nums"><div class="bn"><b>${nf0.format(c.n_trips)}</b><span>Transport for Cairo OD survey trips</span></div>
      <div class="bn"><b>${c.mix.beta.toFixed(3)}</b><span>per km decay β (bootstrap ${c.bootstrap_beta_p5_p50_p95[0].toFixed(3)}–${c.bootstrap_beta_p5_p50_p95[2].toFixed(3)})</span></div>
      <div class="bn"><b>${c.cv.mix.cv_nll_per_trip.toFixed(2)}</b><span>spatial-CV NLL per trip vs ${c.cv.null_uniform_nll_per_trip.toFixed(2)} for a uniform null</span></div></div>
      <p>Gravity model with exponential distance decay, attraction from jobs, population and POI mix. Median observed trip ${c.median_km.toFixed(1)} km, mean ${c.mean_km.toFixed(1)} km. Share of surveyed trips by length:</p>${bandRows}
      <p style="margin-top:8px">${(bands['(1.5, 3.0]'] * 100).toFixed(0)}% of real trips fall in the 1.5–3 km band this project targets.</p></section>
    <section><h3>Ablation: why calibration matters</h3>
      <table class="tbl"><tr><th>Scenario (fare ×1.6)</th><th>rides/day</th><th>vs calib.</th><th>viable</th><th>top-20 overlap</th></tr>${abRows}</table>
      <p style="margin-top:8px">Skipping the OD calibration overstates demand by up to <b>${(Math.max(...Object.values(ab).map((a) => a.total_rides_day)) / ab.calibrated_beta_jobs_pop_poi.total_rides_day).toFixed(1)}×</b> and changes which zones rank at the top (top-20 overlap as low as ${(Math.min(...Object.values(ab).map((a) => a.top20_overlap)) * 100).toFixed(0)}%). Fits to data, not defaults, drive the ranking.</p></section>
    <section><h3>Portfolio selection under a capex budget</h3>
      <table class="tbl"><tr><th>Budget EGP</th><th>zones</th><th>MILP /mo</th><th>greedy demand</th><th>greedy thru.</th><th>random</th></tr>${sw}</table>
      <p style="margin-top:8px">Exact MILP versus greedy and random baselines at each capex budget; MILP is the reference optimum.</p></section>
    <section><h3>Uncertainty</h3>
      <p>Probability a zone is profitable, Monte-Carlo (N = ${nf0.format(mc.N)}), by capture rate and fare level:</p>${heat}
      <p style="margin-top:12px">Rank correlation of each input with profit (top 6):</p>${spRows}
      <p style="margin-top:8px">${mc.zones_with_prob_gt_50pct} zones exceed 50% probability of profit; ${mc.zones_with_prob_gt_80pct} exceed 80%. Treat every EGP figure as a range, not a point.</p></section>
    <section><h3>Verified vs assumed</h3><div class="legend3">
      <div class="lg3"><i class="sw real"></i><div><b>Measured</b> TfC survey trips and route network; TomTom walking and driving times (Mon 08:00 predicted peak, 14:00 off-peak); OpenStreetMap geometry.</div></div>
      <div class="lg3"><i class="sw model"></i><div><b>Modelled</b> interchange alighting proxy, onward band flow, destination cells, rides per day, Erlang-B fleets, Monte-Carlo ranges.</div></div>
      <div class="lg3"><i class="sw assm"></i><div><b>Assumed</b> fares, unit costs (capex EGP 26,900, 10% theft/yr, 24-month life, 3% payment fee), 15 km/h scooter speed, the feeder winning 8% of today's paid last-leg riders (elastic with fare), microbus wait, taxi prices. Tagged on every comparison.</div></div></div></section>
    <section><h3>Sources and attribution</h3><div class="attrib">Data: Transport for Cairo (CC BY / CC BY-NC), OpenStreetMap contributors, WorldPop, TomTom. Basemap: &copy; OpenStreetMap contributors &copy; CARTO. The app calls no APIs at run time beyond map tiles, fonts and CDN scripts; all analysis is precomputed in <code>data/</code>.</div></section>`;
}
let lastFocus = null;
function openEvidence() {
  lastFocus = document.activeElement;
  $('scrim').hidden = false; $('evidence').hidden = false; $('evClose').focus();
}
function closeEvidence() {
  $('scrim').hidden = true; $('evidence').hidden = true; if (lastFocus) lastFocus.focus();
}

window.__app = { S, econ, select, setFare, setPilot, toggleTheme, map: () => map };
boot().catch((e) => { console.error(e); $('splash').querySelector('p').textContent = 'Could not load data. Serve this folder over http.'; });
})();
