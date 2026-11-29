/* Exact MILP in the browser: HiGHS compiled to WebAssembly (npm "highs", MIT) solves the same model as scripts/clipper_milp.py.
 * Loaded lazily from a CDN only when the user presses "Verify exact". Pure client side: no server. */
(function (root) {
'use strict';
/* Self-hosted, version-pinned (web/vendor/README.md). Both files are hash-checked before use; on mismatch or failure the app falls back to CLIPPER only. */
const HIGHS_BASE = 'vendor/highs/', HIGHS_SHA = { 'highs.js': '4e21caba96b452eb70c7796779082b7997727850a468d8ce5b0a3ee82e030e6e', 'highs.wasm': '69a85477acde13876c8fe83357959724e795abdfd144af0531f920d41b5f813e' };
let _h = null;
const now = () => (typeof performance !== 'undefined' ? performance.now() : Date.now());
async function sha256hex(buf) { const d = await crypto.subtle.digest('SHA-256', buf); return [...new Uint8Array(d)].map((x) => x.toString(16).padStart(2, '0')).join(''); }
async function fetchVerified(name) {
  const r = await fetch(HIGHS_BASE + name, { cache: 'force-cache' }); if (!r.ok) throw new Error('could not load ' + name);
  const buf = await r.arrayBuffer();
  if ((await sha256hex(buf)) !== HIGHS_SHA[name]) throw new Error('integrity check failed for ' + name + '; exact solver disabled');
  return buf;
}
function loadHighs(factoryOverride, locate) {
  if (_h) return _h;
  _h = (async () => {
    if (factoryOverride) return factoryOverride({ locateFile: locate });
    const [js, wasm] = await Promise.all([fetchVerified('highs.js'), fetchVerified('highs.wasm')]);
    const url = URL.createObjectURL(new Blob([js], { type: 'text/javascript' }));
    await new Promise((res, rej) => { const s = document.createElement('script'); s.src = url; s.onload = res; s.onerror = () => rej(new Error('highs.js failed to run')); document.head.appendChild(s); });
    URL.revokeObjectURL(url);
    const wurl = URL.createObjectURL(new Blob([wasm], { type: 'application/wasm' }));
    return root.Module({ wasmBinary: new Uint8Array(wasm), locateFile: (f) => (f.endsWith('.wasm') ? wurl : HIGHS_BASE + f) });
  })();
  _h.catch(() => { _h = null; });
  return _h;
}
function buildLP(inst, P, C) {
  const n = inst.n, p = P.p, EC = C.EC, L = [];
  const f = (v) => (+v).toFixed(5);
  const terms = [];
  for (let d = 0; d < n; d++) if (P.wm[d] > 0) terms.push('- ' + f(P.wm[d]) + ' u' + d);
  if (P.fix > 0) for (let e = 0; e < n; e++) terms.push('+ ' + f(P.fix) + ' z' + e);
  L.push('Minimize', ' obj: ' + (terms.length ? terms.join(' ') : '0 z0'), 'Subject To');
  for (let d = 0; d < n; d++) { if (P.wm[d] <= 0) continue; const c = P.cover[d]; let s = ' c' + d + ': u' + d; for (let k = 0; k < c.length; k++) s += ' - z' + c[k]; L.push(s + ' <= 0'); }
  let cap = ' cap:'; for (let e = 0; e < n; e++) cap += ' + z' + e; L.push(cap + ' <= ' + p.cap);
  if (p.budget > 0) { let b = ' bud:'; for (let e = 0; e < n; e++) b += ' + ' + EC.hubCapex + ' z' + e; for (let d = 0; d < n; d++) if (P.w[d] > 0) b += ' + ' + f(P.vcap * P.w[d]) + ' u' + d; L.push(b + ' <= ' + p.budget); }
  if (P.conf) for (let a = 0; a < n; a++) { const q = P.conf[a]; for (let k = 0; k < q.length; k++) if (q[k] > a) L.push(' s' + a + '_' + q[k] + ': z' + a + ' + z' + q[k] + ' <= 1'); }
  L.push('Bounds');
  for (let d = 0; d < n; d++) if (P.wm[d] > 0) L.push(' 0 <= u' + d + ' <= 1');
  for (let e = 0; e < n; e++) L.push(' ' + (P.lock[e] ? '1' : '0') + ' <= z' + e + ' <= ' + (P.excl[e] && !P.lock[e] ? '0' : '1'));
  L.push('Binary'); { let b = ''; for (let e = 0; e < n; e++) b += ' z' + e; L.push(b); }
  L.push('End'); return L.join('\n');
}
async function solveExact(inst, P, C, highsFactory, locate) {
  const H = await loadHighs(highsFactory, locate), lp = buildLP(inst, P, C), t = now();
  const r = H.solve(lp, { mip_rel_gap: 1e-6, time_limit: 20 });
  const ms = now() - t, sel = [];
  const cols = r.Columns || {}; for (const k in cols) if (k[0] === 'z' && cols[k].Primal > 0.5) sel.push(+k.slice(1));
  return { sel: sel.sort((a, b) => a - b), obj: -r.ObjectiveValue, ms, status: r.Status };
}
const api = { solveExact, buildLP, loadHighs };
if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.ExactSolver = api;
})(typeof self !== 'undefined' ? self : this);
