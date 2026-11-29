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

M.init = function () {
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
