// node clipper_scale.js <candidates.json> <cap> [K] -> JSON line {n, greedy, clipper}  (scaling experiment on tiled instances)
const fs = require('fs'), C = require('../web/js/clipper.js');
const raw = JSON.parse(fs.readFileSync(process.argv[2])), cap = +process.argv[3], K = +(process.argv[4] || 8);
const inst = C.makeInstance(raw, Math.max(1, Math.round(raw.length / 62))), P = C.prepare(inst, { cap, spacing: 500 });
C.neighbours(inst, 400); C.neighbours(inst, 500);                       // exclude one-off neighbour-list construction from both
const t = C.singleton(inst, P);
const reps = raw.length > 5000 ? 1 : 3; const best = (f) => { let r; for (let i = 0; i < reps; i++) { const q = f(); if (!r || q.ms < r.ms) r = q; } return r; };
const g = best(() => C.greedyFull(inst, P, false)), c = best(() => C.clipper(inst, P, K, false, t)), pol = C.polish(inst, P, c, 2);
console.log(JSON.stringify({ n: raw.length, cap, greedy: { obj: g.obj, ms: g.ms, evals: g.evals }, clipper: { obj: c.obj, ms: c.ms, evals: c.evals, exp: c.expansions }, polished: { obj: pol.obj, ms: pol.ms } }));
