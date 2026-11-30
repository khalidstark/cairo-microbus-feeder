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
M.themeChanged = () => { const m = M.mods[M.cur]; if (m && m.theme) m.theme(); };

/* shared overlay layers: population units (from _shared_data/population) and a documented hook for the heat layer */
M.lay = { pop: false, popData: null, heat: false };
M.under = (th) => {
  const L = [];
  if (M.lay.pop && M.lay.popData) {
    const dk = th === 'dark', mx = Math.log10(40000);
    L.push(new window.deck.GeoJsonLayer({ id: 'pop-units', data: M.lay.popData, stroked: true, filled: true, getLineColor: dk ? [255, 255, 255, 28] : [20, 40, 60, 40], lineWidthMinPixels: 0.5,
      getFillColor: (f) => { const t = Math.min(1, Math.max(0, Math.log10(1 + f.properties.dens) / mx)), a = Math.round(10 + 85 * t * t); return dk ? [110 + 100 * t, 100 - 20 * t, 200 - 30 * t, a] : [90 + 90 * t, 80, 170 - 20 * t, a + 10]; },
      pickable: true, autoHighlight: true, highlightColor: [255, 255, 255, 60], updateTriggers: { getFillColor: th } }));
  }
  if (M.lay.heat && M.lay.heatLayers) L.push(...M.lay.heatLayers(th));
  return L;
};
M.heatHook = 'Heat layer hook: set Modes.lay.heatLayers = (theme) => [deck layers] once /Users/khalid/projects/_shared_data/heat/READY exists (see docs/REBALANCING.md, section Hooks).';
function layerBox() {
  const b = document.createElement('div'); b.id = 'layerBox'; b.className = 'glass';
  b.innerHTML = '<button id="lyPop" aria-pressed="false" title="Population by functional unit (people per km2)">Population units</button><button id="lyHeat" aria-pressed="false" disabled title="Heat layer: shared product not available yet">Heat (pending)</button>';
  document.body.appendChild(b);
  b.querySelector('#lyPop').addEventListener('click', async (e) => {
    M.lay.pop = !M.lay.pop; e.currentTarget.setAttribute('aria-pressed', M.lay.pop);
    if (M.lay.pop && !M.lay.popData) { try { M.lay.popData = await fetch('data/population_units.geojson').then((r) => r.json()); } catch (err) { M.lay.pop = false; e.currentTarget.setAttribute('aria-pressed', false); } }
    C().redraw();
  });
}
M.init = function () {
  layerBox();
  const brand = document.getElementById('brand'), sw = document.createElement('div');
  sw.id = 'modeSwitch'; sw.setAttribute('role', 'tablist'); sw.setAttribute('aria-label', 'App mode');
  sw.innerHTML = M.order.map(([k, l]) => `<button role="tab" data-mode="${k}" aria-selected="${k === 'explore'}">${l}</button>`).join('') + '<i class="ms-thumb"></i>';
  brand.appendChild(sw);
  sw.addEventListener('click', (e) => { const b = e.target.closest('button[data-mode]'); if (b) M.set(b.dataset.mode); });
  const q = new URLSearchParams(location.search).get('mode') || (/mode=(\w+)/.exec(location.hash) || [])[1];
  if (q && M.mods[q]) setTimeout(() => M.set(q), 600);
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
  history.replaceState(null, '', location.pathname + (name === 'explore' ? '' : '?mode=' + name));
  C().redraw(); C().kick();
};
window.Modes = M;
})();
