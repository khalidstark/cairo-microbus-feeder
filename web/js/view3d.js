/* 3D view: pitched camera, extruded buildings (shared GlobalBuildingAtlas vector tiles, symlinked as web/tiles3d, not committed),
 * helpers for hub columns and 3D arcs used by app.js, planner.js and rebalance.js, and an orbit control for video recording. */
(function () {
'use strict';
const C = () => window.CFZ;
const V = { on: false, orbiting: false, tiles: null, PITCH: 58, BEARING: -22 };
let raf = 0;

/* metres per pixel at the current zoom, so column radius stays readable from city scale to street scale */
V.mpp = () => { const m = C().map; return (78271.517 * Math.cos((m.getCenter().lat * Math.PI) / 180)) / Math.pow(2, m.getZoom()); };
V.radius = (px = 6) => Math.max(45, Math.min(520, px * V.mpp()));
/* vertical scale in metres per screen pixel: heights are given in pixels so columns read the same from city scale to street scale */
V.hs = () => Math.max(3, Math.min(70, V.mpp()));
/* path that leaves a column top (z0) and lands on the ground, with a parabola on top: [[lon, lat, z], ...] */
V.arc = (a, b, z0, H, n = 30) => {
  const pts = [];
  for (let i = 0; i <= n; i++) { const t = i / n; pts.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z0 * (1 - t) + 4 * H * t * (1 - t)]); }
  return pts;
};

function buildings() {
  const map = C().map; if (!map || !V.tiles) return;
  const dark = C().theme() === 'dark';
  if (!map.getSource('bld')) map.addSource('bld', { type: 'vector', tiles: [new URL('tiles3d/', location.href).href + '{z}/{x}/{y}.pbf'], minzoom: 12, maxzoom: 14, bounds: V.tiles.bounds, attribution: 'Buildings: GlobalBuildingAtlas (TUM), heights estimated' });
  if (!map.getLayer('bld-3d')) {
    const first = (map.getStyle().layers.find((l) => l.type === 'symbol') || {}).id;
    map.addLayer({ id: 'bld-3d', type: 'fill-extrusion', source: 'bld', 'source-layer': 'buildings', minzoom: 12, paint: {
      'fill-extrusion-color': dark
        ? ['interpolate', ['linear'], ['get', 'h'], 3, '#243140', 10, '#314456', 20, '#426079', 40, '#5a89aa', 90, '#93c8ea']
        : ['interpolate', ['linear'], ['get', 'h'], 3, '#f4f6f8', 10, '#e4e9ee', 20, '#cdd7e0', 40, '#aabdcc', 90, '#7d9bb3'],
      'fill-extrusion-height': ['get', 'h'], 'fill-extrusion-base': 0, 'fill-extrusion-opacity': dark ? 0.85 : 0.88, 'fill-extrusion-vertical-gradient': true } }, first);
  }
  map.setLayoutProperty('bld-3d', 'visibility', V.on ? 'visible' : 'none');
}
function interact(on) {
  const map = C().map;
  map.setMaxPitch(on ? 72 : 60);
  if (on) { map.dragRotate.enable(); map.touchZoomRotate.enableRotation(); map.touchPitch.enable(); }
  else { map.dragRotate.disable(); map.touchZoomRotate.disableRotation(); map.touchPitch.disable(); }
}
V.set = function (on, opt = {}) {
  const map = C().map; if (!map) return;
  V.on = on;
  const b = document.getElementById('ly3d'), o = document.getElementById('lyOrbit');
  if (b) b.setAttribute('aria-pressed', on); if (o) o.hidden = !on;
  document.body.classList.toggle('view-3d', on);
  if (!on) V.orbit(false);
  interact(on);
  if (map.isStyleLoaded()) buildings();
  const dur = opt.instant || C().REDUCED ? 0 : 1400;
  const f = C().fitInfo(), cam = { pitch: on ? V.PITCH : 0, bearing: on ? V.BEARING : 0, duration: dur, essential: true };
  if (f) map.fitBounds(f.bounds, Object.assign({ padding: f.padding, maxZoom: f.maxZoom }, cam)); else map.easeTo(cam);
  const u = new URLSearchParams(location.search); if (on) u.set('view', '3d'); else { u.delete('view'); u.delete('orbit'); }
  history.replaceState(null, '', location.pathname + (u.toString() ? '?' + u : '') + location.hash);
  if (window.Modes) window.Modes.placeLayerBox();
  C().recompute(); C().kick();
};
V.orbit = function (on) {
  V.orbiting = on; const o = document.getElementById('lyOrbit'); if (o) o.setAttribute('aria-pressed', on);
  cancelAnimationFrame(raf);
  const map = C().map; if (!on || !map) return;
  let last = performance.now();
  const step = (t) => { if (!V.orbiting) return; const dt = Math.min(64, t - last); last = t; map.setBearing((map.getBearing() + dt * 0.006) % 360); raf = requestAnimationFrame(step); };
  raf = requestAnimationFrame(step);
};
V.init = function () {
  const map = C().map;
  ['dragstart', 'wheel', 'touchstart'].forEach((ev) => map.on(ev, () => V.orbiting && V.orbit(false)));
  /* a theme switch replaces the style and drops our source and layer: put them back as soon as the new style can take them */
  const again = () => { if (V.on && V.tiles && !map.getLayer('bld-3d')) { try { buildings(); } catch (e) { /* style not ready yet: the next event retries */ } } };
  ['style.load', 'styledata', 'idle'].forEach((ev) => map.on(ev, again));
  map.on('zoomend', () => { if (V.on) C().recompute(); });
  const q = new URLSearchParams(location.search);
  const start = () => { if (q.get('view') === '3d') { V.set(true, { instant: true }); if (q.get('orbit') === '1') V.orbit(true); } };
  /* building tiles are optional: without the symlink the 3D view still shows columns and arcs */
  fetch('tiles3d/tiles.json').then((r) => (r.ok ? r.json() : null)).catch(() => null).then((t) => {
    V.tiles = t;
    if (!t) { const b = document.getElementById('ly3d'); if (b) b.title = '3D view (building tiles not installed: see README, "3D buildings")'; }
    if (map.isStyleLoaded()) start(); else map.once('load', start);
  });
};
window.View3D = V;
})();
