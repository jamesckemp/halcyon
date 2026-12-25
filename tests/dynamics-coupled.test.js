// Ship, canvas and the real water solver together.
import test from 'node:test';
import assert from 'node:assert/strict';
import { hydro, sails } from './support/ship-data.js';
import { Simulation } from '../src/sim/dynamics/sim.js';
import { Ship } from '../src/sim/dynamics/ship.js';
import { Coupling } from '../src/sim/dynamics/coupling.js';
import { G, RHO_W } from '../src/sim/dynamics/math.js';
import { Water, HOSTank } from '../src/sim/water/index.js';
const D = 180 / Math.PI;

test('calm sea stays calm with the ship in it (no energy pumped in by the coupling)', () => {
  const water = new Water({ seed: 1 }), s = new Simulation({ hydro, sails, water, weather: 'calm', settle: 4, options: { sails: false } }); let m = 0;
  for (let i = 0; i < 60 * 80; i++) { s.step(); if (i > 60 * 60) m = Math.max(m, s.stats.Hs, Math.abs(s.stats.pitch) * D * 0.2); } console.log(`   calm after 80 s: Hs ${s.stats.Hs.toFixed(3)} m`); assert.ok(m < 0.2, 'Hs ' + m);
});
test('free decay in the coupled tank keeps the natural periods (own waves are not counted twice)', () => {
  const out = {}; for (const [n, pose, get] of [['heave', { pos: [-4, 0.6, 0] }, s => s.pos[1]], ['pitch', { pitch: 0.04 }, s => s.euler().pitch], ['roll', { roll: 0.09 }, s => s.euler().roll]]) {
    const s = new Ship(hydro), w = new HOSTank({ nx: 192, nz: 96, x0: -68, x1: 88, z0: -33.2, z1: 33.2, depth: 16 }), c = new Coupling(s, w), T = []; s.setPose(pose); let p = get(s);
    for (let i = 0; i < 60 * (n === 'roll' ? 20 : 12); i++) { c.apply(1 / 60); w.step(1 / 60); c.advance(1 / 60); s.step(1 / 60, c.field); const q = get(s); if (p > 0 && q <= 0) T.push(i / 60); p = q; } out[n] = T[1] - T[0]; }
  console.log(`   coupled periods: heave ${out.heave.toFixed(2)} pitch ${out.pitch.toFixed(2)} roll ${out.roll.toFixed(2)} s`); assert.ok(out.heave > 4 && out.heave < 5.7); assert.ok(out.pitch > 4 && out.pitch < 5.7); assert.ok(out.roll > 7 && out.roll < 9.6);
});
test('accelerated bottle: sea, ship and gravity agree, she lies square to the tilted surface and does not slide', () => {
  for (const [ax, az] of [[0.3, 0], [0, 0.3]]) { const s = new Ship(hydro), w = { elevation: (x, z) => -(ax * x + az * z) / G, pressure: (x, y, z) => -RHO_W * (ax * x + az * z), velocity: (x, y, z, o) => { o[0] = o[1] = o[2] = 0; return o; } }; s.acc = [ax, az]; s.pos = [-4, 4 * ax / G, 0]; s.kM = [0, 0, 0]; let r = 0, p = 0; for (let i = 0; i < 3600; i++) { s.step(1 / 60, w); if (i >= 1200) { const e = s.euler(); r += e.roll / 2400; p += e.pitch / 2400; } }
    assert.ok(Math.hypot(s.pos[0] + 4, s.pos[2]) < 0.3, 'slides ' + s.pos); const a = Math.atan(0.3 / G); assert.ok(Math.abs(p + (ax ? a : 0)) < 0.004, 'trim ' + p); assert.ok(Math.abs(r - (az ? a : 0)) < 0.006, 'heel ' + r); }
});
test('storm in the bottle: no numerical fault, clear of the glass, within the time budget', () => {
  const water = new Water({ seed: 5 }), s = new Simulation({ hydro, sails, water, weather: 'storm', settle: 6 }); let r = 0, c = 99, ev = 0, ms = 99;
  for (let i = 0; i < 60 * 40; i++) { if (i === 600) s.tap(10, 18, 2); if (i === 1200) s.tilt(0.4, 0.2); if (i === 1500) s.tilt(0, 0); s.step(); r = Math.max(r, Math.abs(s.stats.roll) * D); c = Math.min(c, s.stats.clearance); ev += s.spray.count; s.spray.begin(); if (i > 300) ms = Math.min(ms, s.stats.ms); }
  console.log(`   storm 40 s: Hs ${s.stats.Hs.toFixed(2)} m, roll max ${r.toFixed(1)} deg, clearance ${c.toFixed(1)} m, ${(ev / 40).toFixed(0)} spray events/s, best ${ms.toFixed(1)}, last ${s.stats.ms.toFixed(1)} ms/step (water ${s.stats.msWater.toFixed(1)}, sails ${s.stats.msSails.toFixed(1)})`);
  assert.equal(s.stats.faults, 0); assert.equal(water.diag?.resets ?? 0, 0); assert.ok(r > 4 && r < 35); assert.ok(c > 1.5); assert.ok(s.stats.Hs > 2.5 && s.stats.Hs < 6.5); assert.ok(ev > 100); assert.ok(ms < 14); // the best 25-step mean: the test files share the cores with each other
});
