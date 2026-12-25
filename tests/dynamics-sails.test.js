import test from 'node:test';
import assert from 'node:assert/strict';
import { sails } from './support/ship-data.js';
import { Rig } from '../src/sim/dynamics/rig.js';
import { Wind } from '../src/sim/dynamics/wind.js';
import { WEATHER } from '../src/shared/weather.js';
const still = { R: [1, 0, 0, 0, 1, 0, 0, 0, 1], nu: new Float64Array(6), nudot: new Float64Array(6), pos: [-4, 0, 0] };
const make = n => { const r = new Rig(sails), w = new Wind(1); w.set(WEATHER[n], true); w.step(0); r.setWeather(WEATHER[n], true); return { r, w, run: (sec, cb) => { for (let i = 0; i < sec * 60; i++) { w.step(1 / 60); r.step(1 / 60, still, w); cb?.(i); } } }; };
const finite = r => { const v = r.writeVertices(new Float32Array(r.length)); for (const x of v) if (!Number.isFinite(x) || Math.abs(x) > 90) return false; return true; };

for (const n of Object.keys(WEATHER)) test(`canvas in ${n}: stretch, area, belly, clews`, () => {
  const { r, run } = make(n); run(n === 'calm' ? 7 : 5); assert.ok(finite(r)); const sq = []; let p99 = 0, mx = 0;
  for (const s of r.sails) { if (s.furled) continue; const e = s.cloth.strain(); p99 = Math.max(p99, e.p99); mx = Math.max(mx, e.max); assert.ok(e.p99 < 0.03, `${s.id} p99 stretch ${(100 * e.p99).toFixed(1)}%`); assert.ok(Math.abs(e.area / e.restArea - 1) < 0.07, `${s.id} area ratio ${e.area / e.restArea}`); if (s.type === 'square') sq.push(s.camber(0.55).depth);
    for (const l of s.cloth.lines) if (l.kind === 'sheet') { const q = 3 * l.k, x = s.cloth.x, d = Math.hypot(x[q] - l.P[0], x[q + 1] - l.P[1], x[q + 2] - l.P[2]); assert.ok(d < l.L + 0.06, `${s.id} clew ${d.toFixed(2)} m from its lead, sheet ${l.L.toFixed(2)}`); } }
  sq.sort((a, b) => a - b); const md = sq[sq.length >> 1]; console.log(`   ${n}: ${r.sails.filter(s => !s.furled).length} sails set, stretch p99 ${(100 * p99).toFixed(1)}% max ${(100 * mx).toFixed(1)}%, square-sail draught ${(100 * sq[0]).toFixed(1)}..${(100 * md).toFixed(1)}..${(100 * sq[sq.length - 1]).toFixed(1)}% of chord, load ${[...r.load].slice(0, 3).map(v => (v / 1e3).toFixed(0))} kN`);
  if (n === 'breeze' || n === 'rain' || n === 'storm') assert.ok(md > 0.11 && md < 0.17, 'median draught ' + md); if (n === 'calm') assert.ok(md < 0.09, 'hangs slack in calm ' + md);
});
test('drawing square sails stand smooth: no pleats between the threads, the foot a shallow arch', () => {
  for (const n of ['breeze', 'rain', 'storm', 'snow', 'fog']) {
    const { r, run } = make(n); run(8); let worst = 0, id = '', lo = 1, hi = 0;
    for (const s of r.sails) if (!s.furled && s.type === 'square') { const { nu, nv } = s, x = s.cloth.x, a = 3 * (nu - 1), l = Math.hypot(x[a] - x[0], x[a + 2] - x[2]), nx = (x[a + 2] - x[2]) / l, nz = (x[0] - x[a]) / l, g = Math.sign(nx), d = (i, j) => { const k = 3 * (j * nu + i); return g * (x[k] * nx + x[k + 2] * nz); };
      for (let j = 1; j < nv - 1; j++) for (let i = 1; i < nu - 1; i++) { const e = (d(i - 1, j) + d(i + 1, j)) / 2 - d(i, j); if (e > worst) { worst = e; id = s.id; } } // depth of a groove against its two neighbours
      if (/lower_topsail|gallant|royal/.test(s.id) && n !== 'fog') { const y = (i, j) => x[3 * (j * nu + i) + 1], c = (y(0, nv - 1) + y(nu - 1, nv - 1)) / 2, q = (y(nu >> 1, nv - 1) - c) / ((y(0, 0) + y(nu - 1, 0)) / 2 - c); lo = Math.min(lo, q); hi = Math.max(hi, q); } }
    console.log(`   ${n}: deepest groove ${worst.toFixed(2)} m (${id})${hi ? `, foot arch ${(100 * lo).toFixed(0)}-${(100 * hi).toFixed(0)} % of the hoist` : ''}`); assert.ok(worst < 0.27, `${n} ${id} ${worst}`); if (n !== 'fog') assert.ok(lo > 0.18 && hi < 0.42, `${n} foot ${lo} ${hi}`);
  }
});
test('no jitter: frame-to-frame acceleration of a drawing sail stays far below its motion', () => {
  const { r, run } = make('breeze'); run(4); const s = r.sails.find(q => q.type === 'square' && q.mast === 'main' && q.group === 'topgallants') || r.sails[3], c = s.cloth, N = 3 * c.n; let a = c.x.slice(0, N), b = a, S = 0, k = 0; run(3, () => { const x = c.x.slice(0, N); if (k++ > 1) for (let i = 0; i < N; i++) S += (x[i] - 2 * b[i] + a[i]) ** 2; a = b; b = x; }); const rms = Math.sqrt(S / (k - 2) / c.n); console.log(`   rms second difference ${(1e3 * rms).toFixed(2)} mm`); assert.ok(rms < 0.002);
});
test('taking in and setting sail, twice over, stays finite and ends flagged', () => {
  const { r, w, run } = make('breeze'); for (const n of ['storm', 'breeze', 'fog']) { w.set(WEATHER[n]); r.setWeather(WEATHER[n]); let worst = 0; run(13.5, () => { for (const s of r.sails) if (!s.furled) for (const v of s.cloth.v) worst = Math.max(worst, Math.abs(v)); }); assert.ok(finite(r), n); assert.ok(worst < 46, 'canvas speed ' + worst); const pl = r.plan(WEATHER[n].sails); r.table.forEach((t, i) => { const s = r.sails[i]; if (!s) return; assert.equal(t.set, pl[s.id], s.id); assert.equal(t.furled, pl[s.id] === 0, s.id); }); }
  for (const s of r.sails) if (!s.furled) assert.ok(s.cloth.strain().p99 < 0.03, s.id);
});
test('flags: limp in calm, streaming to leeward with travelling waves in a breeze', () => {
  const tip = r => r.flags.map(f => { const c = f.cloth, m = Math.floor(f.nv / 2) * f.nu, a = 3 * m, b = 3 * (m + f.nu - 1); return [c.x[b] - c.x[a], c.x[b + 1] - c.x[a + 1], c.x[b + 2] - c.x[a + 2], f.fly]; }); const a = make('calm'); a.run(8); for (const [x, y, z, L] of tip(a.r)) assert.ok(-y > 0.45 * L, 'hangs down: ' + [x, y, z]); const b = make('breeze'); b.run(6); for (const [x, y, z, L] of tip(b.r)) assert.ok(x > 0.5 * L && Math.abs(y) < 0.5 * L, 'streams: ' + [x, y, z]);
  const f = b.r.flags[0], j = Math.floor(f.nv / 2), sig = [0.35, 0.8].map(() => []); b.run(6, () => [0.35, 0.8].forEach((u, i) => { const k = 3 * (j * f.nu + Math.round(u * (f.nu - 1))); sig[i].push(f.cloth.x[k + 2] - 0.45 * f.cloth.x[k]); })); const m = sig.map(s => { const q = s.reduce((x, y) => x + y) / s.length; return s.map(v => v - q); }); let best = 0, lag = 0; for (let L = -40; L <= 40; L++) { let c = 0; for (let i = 40; i < m[0].length - 40; i++) c += m[0][i] * m[1][i + L]; if (c > best) { best = c; lag = L; } } console.log(`   flag wave reaches 80 % of the fly ${(lag / 60).toFixed(2)} s after 35 %, speed ${(0.45 * f.fly / (lag / 60)).toFixed(1)} m/s in ${b.w.U} m/s of wind`); assert.ok(lag > 0, 'waves run from hoist to fly');
});
