import test from 'node:test';
import assert from 'node:assert/strict';
import { hydro } from './support/ship-data.js';
import { AiryWater } from './support/airy.js';
import { Hull } from '../src/sim/dynamics/hull.js';
import { Ship } from '../src/sim/dynamics/ship.js';
import { sectionCoefficients } from '../src/sim/dynamics/section2d.js';
import { G, RHO_W } from '../src/sim/dynamics/math.js';
import { WEATHER } from '../src/shared/weather.js';
const D = 180 / Math.PI, flat = new AiryWater(), hull = new Hull(hydro), near = (a, b, tol, m) => assert.ok(Math.abs(a - b) <= tol, `${m}: ${a} vs ${b} (tol ${tol})`);
function decay(set, get, T = 60, dt = 1 / 120) { const s = new Ship(hydro); set(s); const z = [], peaks = []; let p = get(s), pp = p; for (let t = dt; t < T; t += dt) { s.step(dt, flat); const c = get(s); if (p < 0 && c >= 0) z.push(t); if (p > pp && p >= c) peaks.push(p); pp = p; p = c; } const n = Math.min(4, z.length - 1); return { T: n > 0 ? (z[n] - z[0]) / n : NaN, peaks }; }

test('2-D section solver: semicircle against the classical heave/sway solution and energy conservation', () => {
  const h = []; for (let i = 0; i <= 24; i++) { const a = i / 24 * Math.PI / 2; h.push([-Math.cos(a), Math.sin(a)]); }
  const A = Math.PI / 2, ref = { 0.25: [0.89, 1.25], 0.5: [0.65, 0.81], 1: [0.61, 0.39], 1.5: [0.67, 0.2] }; // Ursell / Frank, half-immersed circle: a/(rho A), b/(rho A w)
  for (const kR in ref) { const w = Math.sqrt(kR * G), c = sectionCoefficients(h, w); near(c.YY.a / A, ref[kR][0], 0.03, 'added mass kR=' + kR); near(c.YY.b / A / w, ref[kR][1], 0.03, 'damping kR=' + kR); near(G * G * c.ampY ** 2 / w ** 3 / c.YY.b, 1, 0.02, 'heave: radiated energy = damping'); near(G * G * c.ampZ ** 2 / w ** 3 / c.ZZ.b, 1, 0.02, 'sway: radiated energy = damping'); }
});
test('Archimedes: buoyancy equals displaced weight over a range of draughts, hull is watertight', () => {
  for (const c of hull.closure) near(c, 0, 1e-9, 'closed surface');
  for (const s of [-1.5, -0.5, 0, 0.6, 1.2]) { const F = hull.still(s), H = hull.hydrostatics(s); let v = 0; for (let i = 0; i < hull.ns; i++) { const k = hull.keel[i]; if (k >= s) continue; for (let q = 0; q < 200; q++) v += hull.beam(i, k + (s - k) * (q + 0.5) / 200) * (s - k) / 200 * hull.dx[i]; } near(F[1] / (RHO_W * G) / v, 1, 0.012, `volume at sinkage ${s}`); near(H.volume, F[1] / (RHO_W * G), 1e-6, 'consistent'); }
  const s = new Ship(hydro, { home: [0, 0, 0] }); s.pos[1] = 0.4; for (let i = 0; i < 60 * 60; i++) s.step(1 / 60, flat); near(s.pos[1], 0, 0.002, 'returns to the design waterline'); near(s.euler().pitch * D, 0, 0.02, 'no trim');
  const m = s.m; s.ext[1] = -0.05 * m * G; for (let i = 0; i < 60 * 60; i++) s.step(1 / 60, flat); // 5 % cargo
  let lo = 0, hi = 2; for (let i = 0; i < 40; i++) { const mid = (lo + hi) / 2; hull.hydrostatics(mid).volume < 1.05 * hull.volume ? lo = mid : hi = mid; } near(-s.pos[1], lo, 0.01, 'draught under 5 % more load');
});
test('inclining experiment gives GM = KB + BM - KG', () => {
  const s = new Ship(hydro), arm = 1e6; s.ext[3] = arm; for (let i = 0; i < 60 * 600; i++) s.step(1 / 60, flat); const phi = s.euler().roll, GM = arm / (s.m * G * Math.sin(phi)); near(GM, hull.KBy + hull.BM - s.yG, 0.06, 'GM'); assert.ok(GM > 0.85 && GM < 1.15, 'GM ' + GM);
});
test('free decay: natural periods and monotone energy loss', () => {
  const h = decay(s => { s.pos[1] = 0.5; }, s => s.pos[1]), p = decay(s => s.setPose({ pitch: 0.04 }), s => s.euler().pitch), r = decay(s => s.setPose({ roll: 0.12 }), s => s.euler().roll, 90);
  console.log(`   heave ${h.T.toFixed(2)} s, pitch ${p.T.toFixed(2)} s, roll ${r.T.toFixed(2)} s, roll peaks ${r.peaks.slice(0, 5).map(v => (v * D).toFixed(1)).join(' ')} deg`);
  assert.ok(h.T > 3.8 && h.T < 5.6, 'heave ' + h.T); assert.ok(p.T > 3.8 && p.T < 5.6, 'pitch ' + p.T); assert.ok(r.T > 7 && r.T < 9.3, 'roll ' + r.T); for (const q of [h, p, r]) for (let i = 1; i < Math.min(5, q.peaks.length); i++) assert.ok(q.peaks[i] < q.peaks[i - 1] * 0.97, 'decays');
});
test('RAO: contouring in long waves, small response in short waves, roll resonance near the natural period', () => {
  const run = (om, dir) => { const s = new Ship(hydro, { home: [0, 0, 0] }), w = new AiryWater().regular({ amp: 0.35, omega: om, dir }), T = 2 * Math.PI / om, k = w.k(om); let h = 0, p = 0, r = 0; for (let t = 0; t < 30 + 12 * T; t += 1 / 60) { w.step(1 / 60); w.ramp = Math.min(1, t / 20); s.step(1 / 60, w); if (t > 30 + 8 * T) { const e = s.euler(); h = Math.max(h, Math.abs(s.pos[1])); p = Math.max(p, Math.abs(e.pitch)); r = Math.max(r, Math.abs(e.roll)); } } return { h: h / 0.35, p: p / (0.35 * k), r: r / (0.35 * k) }; };
  const l = run(0.35, 0), s = run(1.7, 0); near(l.h, 1, 0.08, 'long wave heave'); near(l.p, 1, 0.08, 'long wave pitch'); assert.ok(s.h < 0.15 && s.p < 0.15, 'short waves average out along the hull');
  const R = [0.5, 0.65, 0.75, 0.85, 1.1].map(o => run(o, Math.PI / 2).r); console.log('   roll / wave slope at 0.5 0.65 0.75 0.85 1.1 rad/s:', R.map(v => v.toFixed(2)).join(' ')); const m = Math.max(...R); assert.ok(m === R[2] || m === R[1] || m === R[3]); assert.ok(m > 2 * R[0] && m > 3 * R[4]);
});
test('no net drift in still water, mooring brings the ship home', () => {
  const s = new Ship(hydro); for (let i = 0; i < 60 * 120; i++) s.step(1 / 60, flat); near(Math.hypot(s.pos[0] + 4, s.pos[2]), 0, 1e-3, 'stays'); s.pos[0] += 3; s.pos[2] += 2; for (let i = 0; i < 60 * 240; i++) s.step(1 / 60, flat); near(Math.hypot(s.pos[0] + 4, s.pos[2]), 0, 0.1, 'returns');
});
test('storm for 10 minutes: finite, upright, clear of the glass, plausible motion', () => {
  const s = new Ship(hydro), w = new AiryWater({ seed: 5 }); w.setSea(WEATHER.storm); w.w = w.w.filter((_, i) => i % 2 === 0).map(c => ({ ...c, a: c.a * Math.SQRT2 })); s.wind.x = 26 * Math.cos(0.52); s.wind.z = 26 * Math.sin(0.52); s.ext[0] = 9e4; s.ext[2] = 7e4; s.ext[3] = 1.1e6; let n = 0, r2 = 0, r1 = 0, p2 = 0, rm = 0, pm = 0, c = 99, off = 0;
  for (let i = 0; i < 36000; i++) { w.step(1 / 60); w.ramp = Math.min(1, i / 1200); s.step(1 / 60, w); if (i < 1800) continue; const e = s.euler(); n++; r1 += e.roll; r2 += e.roll ** 2; p2 += e.pitch ** 2; rm = Math.max(rm, Math.abs(e.roll)); pm = Math.max(pm, Math.abs(e.pitch)); c = Math.min(c, s.clearance); off = Math.max(off, Math.hypot(s.pos[0] + 4, s.pos[2])); }
  console.log(`   storm: heel ${(r1 / n * D).toFixed(1)}, roll sd ${(Math.sqrt(r2 / n - (r1 / n) ** 2) * D).toFixed(1)}, max ${(rm * D).toFixed(1)}; pitch rms ${(Math.sqrt(p2 / n) * D).toFixed(1)}, max ${(pm * D).toFixed(1)} deg; largest offset ${off.toFixed(1)} m; least clearance to the glass ${c.toFixed(1)} m`);
  assert.ok(Number.isFinite(s.pos[1])); assert.ok(rm * D < 40, 'no capsize'); assert.ok(rm * D > 6, 'a storm moves her'); assert.ok(pm * D < 15); assert.ok(c > 2.5, 'glass clearance ' + c);
});
