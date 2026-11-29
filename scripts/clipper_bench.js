// node scripts/clipper_bench.js <scenarios.json> <out.json> : run the JS solvers on scenarios (instance = web/data/candidates.json)
const fs = require('fs'), path = require('path'), C = require('../web/js/clipper.js');
const raw = JSON.parse(fs.readFileSync(path.join(__dirname, '../web/data/candidates.json')));
const inst = C.makeInstance(raw), sc = JSON.parse(fs.readFileSync(process.argv[2]));
const out = [];
const reps = (f) => { let best = 1e9, r; for (let i = 0; i < 5; i++) { r = f(); best = Math.min(best, r.ms); } r.ms = best; return r; };
for (const s of sc) {
  const P = C.prepare(inst, s), g = reps(() => C.greedyFull(inst, P, false)), gr = s.budget > 0 ? reps(() => C.greedyFull(inst, P, true)) : null;
  const G = gr && gr.obj > g.obj ? { ...gr, ms: g.ms + gr.ms } : g;
  const sg = C.singleton(inst, P);
  const res = {};
  for (const K of [2, 4, 8, 16]) {
    const a = reps(() => C.clipper(inst, P, K, false, sg)); let b = a;
    if (s.budget > 0) { const r2 = reps(() => C.clipper(inst, P, K, true, sg)); b = r2.obj > a.obj ? { ...r2, ms: a.ms + r2.ms } : a; }
    const pol = C.polish(inst, P, b, 3); res['K' + K] = { obj: b.obj, ms: b.ms, evals: b.evals, expansions: b.expansions, polObj: pol.obj, polMs: pol.ms };
  }
  const solved = C.solve(inst, s);
  out.push({ s, greedy: { obj: G.obj, ms: G.ms, evals: G.evals, n: G.n }, clip: res, solve: { obj: solved.obj, ms: solved.ms, n: solved.n, sel: solved.sel, fp: solved.fingerprint } });
}
fs.writeFileSync(process.argv[3], JSON.stringify(out));
console.log('done', out.length);
