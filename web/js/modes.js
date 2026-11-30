/* Mode controller: Explore (original app) | Plan (CLIPPER instant re-solve) | Rebalance (replay). Modules register themselves. */
(function () {
'use strict';
const M = { cur: 'explore', mods: {}, order: [['explore', 'Explore'], ['plan', 'Plan'], ['rebal', 'Rebalance']] };
const C = () => window.CFZ;
M.register = (name, mod) => { M.mods[name] = mod; };
M.active = () => M.cur !== 'explore';
M.animating = () => !!(M.mods[M.cur] && M.mods[M.cur].animating && M.mods[M.cur].animating());
M.layers = (th, now) => (M.mods[M.cur] ? M.mods[M.cur].layers(th, now) : []);
M.click = (info) => M.mods[M.cur] && M.mods[M.cur].click && M.mods[M.cur].click(info);
M.hover = (info) => M.mods[M.cur] && M.mods[M.cur].hover && M.mods[M.cur].hover(info);
M.fitInfo = () => (M.mods[M.cur] && M.mods[M.cur].fitInfo ? M.mods[M.cur].fitInfo() : null);
M.themeChanged = () => { const m = M.mods[M.cur]; if (m && m.theme) m.theme(); };

/* shared overlay layers: population units (from _shared_data/population) and land-surface temperature (from _shared_data/heat,
 * exported by analysis_v2/10_heat_egress.py as data/heat_lst.png + data/heat.json) */
M.lay = { pop: false, popData: null, heat: false, heatData: null };
M.under = (th) => {
  const L = [], D = window.deck, dk = th === 'dark';
  if (M.lay.heat && M.lay.heatData) {
    L.push(new D.BitmapLayer({ id: 'heat-lst', image: 'data/heat_lst.png', bounds: M.lay.heatData.meta.bounds, opacity: dk ? 0.5 : 0.58,
      textureParameters: { minFilter: 'linear', magFilter: 'linear' } }));
  }
  if (M.lay.pop && M.lay.popData) {
    const mx = Math.log10(40000);
    L.push(new D.GeoJsonLayer({ id: 'pop-units', data: M.lay.popData, stroked: true, filled: true, getLineColor: dk ? [255, 255, 255, 28] : [20, 40, 60, 40], lineWidthMinPixels: 0.5,
      getFillColor: (f) => { const t = Math.min(1, Math.max(0, Math.log10(1 + f.properties.dens) / mx)), a = Math.round(10 + 85 * t * t); return dk ? [110 + 100 * t, 100 - 20 * t, 200 - 30 * t, a] : [90 + 90 * t, 80, 170 - 20 * t, a + 10]; },
      pickable: true, autoHighlight: true, highlightColor: [255, 255, 255, 60], updateTriggers: { getFillColor: th } }));
  }
  return L;
};
/* heat exposure of the walk alternative for one hub (cluster id): {lst, sun, shade, E, q, walk} or null */
M.heatOf = (id) => { const h = M.lay.heatData && M.lay.heatData.hubs[id]; return h ? { lst: h[0], sun: h[1], shade: h[2], E: h[3], q: h[4], walk: h[5] } : null; };
M.HOT = [232, 84, 58];
/* ring layer marking hubs whose egress walks are in the hottest quarter of all candidates; items = [{id, lon, lat, viable, z}] */
M.hotRings = (items, th) => {
  if (!M.lay.heat || !M.lay.heatData) return [];
  const hot = items.filter((d) => { const h = M.lay.heatData.hubs[d.id]; return h && h[4] === 4; });
  return [new window.deck.ScatterplotLayer({ id: 'heat-hot', data: hot, getPosition: (d) => [d.lon, d.lat, d.z || 0], radiusUnits: 'pixels', getRadius: (d) => (d.viable ? 19 : 14), filled: false, stroked: true,
    getLineColor: (d) => [...M.HOT, d.viable ? 255 : 150], lineWidthUnits: 'pixels', getLineWidth: (d) => (d.viable ? 3 : 1.4), billboard: true,
    updateTriggers: { getRadius: items.length + '|' + hot.filter((d) => d.viable).length, getLineColor: hot.filter((d) => d.viable).length, getLineWidth: hot.filter((d) => d.viable).length } })];
};
M.heatNote = (txt) => { const el = document.getElementById('hlNote'); if (el) el.textContent = txt || ''; };
function placeLayerBox() {
  const b = document.getElementById('layerBox'); if (!b) return;
  if (!C().isMobile()) { b.style.top = ''; return; }
  const k = ['kpis', 'planKpis', 'rebKpis'].map((id) => document.getElementById(id)).find((el) => el && getComputedStyle(el).display !== 'none');
  b.style.top = (k ? Math.round(k.getBoundingClientRect().bottom) + 8 : 190) + 'px';
}
M.placeLayerBox = placeLayerBox;
function layerBox() {
  const b = document.createElement('div'); b.id = 'layerBox'; b.className = 'glass';
  b.innerHTML = `<div class="ly-btns" role="group" aria-label="Map layers and view">
    <button id="lyPop" aria-pressed="false" title="Population by functional unit (people per km2)"><span class="l">Population units</span><span class="s">Pop</span></button>
    <button id="lyHeat" aria-pressed="false" title="Summer land-surface temperature (Landsat), and the hubs whose egress walks are hottest"><span class="l">Surface heat</span><span class="s">Heat</span></button>
    <button id="ly3d" aria-pressed="false" title="3D view: extruded buildings, hubs as columns"><span class="l">3D view</span><span class="s">3D</span></button>
    <button id="lyOrbit" aria-pressed="false" hidden title="Slowly orbit the camera (for recording). Any drag or scroll stops it."><span class="l">Orbit</span><span class="s">Orbit</span></button></div>
   <div id="heatLg" hidden><div class="hl-ramp" id="hlRamp"></div><div class="lg-scale"><span id="hlLo"></span><span id="hlMid"></span><span id="hlHi"></span></div>
    <p><b>Land-surface temperature</b>, Landsat summer median 2021–25, about 10:30. Roofs, asphalt and soil: not air temperature, not felt temperature.</p>
    <p><i class="hl-ring"></i>Hub whose 1.5–3 km walks are in the hottest quarter of all candidates. Thick ring: also profitable at the current settings.</p>
    <p class="hl-note" id="hlNote"></p></div>`;
  document.body.appendChild(b);
  b.querySelector('#lyPop').addEventListener('click', async (e) => {
    const btn = e.currentTarget; M.lay.pop = !M.lay.pop; btn.setAttribute('aria-pressed', M.lay.pop);
    if (M.lay.pop && !M.lay.popData) { try { M.lay.popData = await fetch('data/population_units.geojson').then((r) => r.json()); } catch (err) { M.lay.pop = false; btn.setAttribute('aria-pressed', false); } }
    C().redraw();
  });
  b.querySelector('#lyHeat').addEventListener('click', () => M.setHeat(!M.lay.heat));
  b.querySelector('#ly3d').addEventListener('click', () => window.View3D && window.View3D.set(!window.View3D.on));
  b.querySelector('#lyOrbit').addEventListener('click', () => window.View3D && window.View3D.orbit(!window.View3D.orbiting));
  window.addEventListener('resize', placeLayerBox);
  /* heat exposure per hub is small (35 kB): load it up front so the zone card can show it even with the overlay off */
  fetch('data/heat.json').then((r) => r.json()).then((d) => {
    M.lay.heatData = d; const m = d.meta;
    document.getElementById('hlRamp').style.background = 'linear-gradient(90deg,' + m.stops.map((c) => `rgb(${c.join(',')})`).join(',') + ')';
    document.getElementById('hlLo').textContent = m.lo_c + ' °C'; document.getElementById('hlMid').textContent = (m.lo_c + m.hi_c) / 2 + ' °C'; document.getElementById('hlHi').textContent = m.hi_c + ' °C +';
    C().recompute();
  }).catch(() => { const h = document.getElementById('lyHeat'); h.disabled = true; h.title = 'Heat layer data missing (run analysis_v2/10_heat_egress.py)'; });
}
M.setHeat = (on) => {
  M.lay.heat = on; document.getElementById('lyHeat').setAttribute('aria-pressed', on); document.getElementById('heatLg').hidden = !on;
  document.body.classList.toggle('heat-on', on); C().recompute();
};
M.init = function () {
  layerBox();
  const brand = document.getElementById('brand'), sw = document.createElement('div');
  sw.id = 'modeSwitch'; sw.setAttribute('role', 'tablist'); sw.setAttribute('aria-label', 'App mode');
  sw.innerHTML = M.order.map(([k, l]) => `<button role="tab" data-mode="${k}" aria-selected="${k === 'explore'}">${l}</button>`).join('') + '<i class="ms-thumb"></i>';
  brand.appendChild(sw);
  sw.addEventListener('click', (e) => { const b = e.target.closest('button[data-mode]'); if (b) M.set(b.dataset.mode); });
  const q0 = new URLSearchParams(location.search).get('mode') || (/mode=(\w+)/.exec(location.hash) || [])[1];
  const q = { rebalance: 'rebal', rebalancing: 'rebal', planner: 'plan' }[q0] || q0;
  if (q && M.mods[q]) setTimeout(() => M.set(q), 600);
  const qs = new URLSearchParams(location.search);
  if (qs.get('heat') === '1') M.setHeat(true);
  placeLayerBox();
};

M.set = async function (name) {
  if (name === M.cur || !M.mods[name]) return;
  const prev = M.mods[M.cur];
  if (prev && prev.exit) prev.exit();
  const S = C().S;
  if (name !== 'explore' && S.sel != null) document.getElementById('btnClose').click();
  M.cur = name;
  document.body.classList.remove('mode-explore', 'mode-plan', 'mode-rebal', 'ctl-open');
  document.body.classList.add('mode-' + name);
  document.querySelectorAll('#modeSwitch button').forEach((b) => b.setAttribute('aria-selected', b.dataset.mode === name));
  document.getElementById('modeSwitch').dataset.i = M.order.findIndex(([k]) => k === name);
  document.getElementById('dCtl').classList.remove('on');
  const dl = document.querySelector('#dCtl span'); if (dl) dl.textContent = name === 'plan' ? 'Planner' : name === 'rebal' ? 'Policy' : 'Assumptions';
  if (name !== 'explore') { const m = M.mods[name]; if (m.enter) await m.enter(); }
  const u = new URLSearchParams(location.search); if (name === 'explore') u.delete('mode'); else u.set('mode', name);
  history.replaceState(null, '', location.pathname + (u.toString() ? '?' + u : ''));
  placeLayerBox(); C().redraw(); C().kick();
};
window.Modes = M;
})();
