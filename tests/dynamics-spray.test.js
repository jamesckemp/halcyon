// Spray events of the real solver: spindrift from breaking crests in a gale, none without wind, the event layout.
import test from 'node:test';
import assert from 'node:assert/strict';
import { hydro, sails } from './support/ship-data.js';
import { Simulation } from '../src/sim/dynamics/sim.js';
import { CREST_MAX, SPRAY_MAX, SPRAY_STRIDE } from '../src/sim/dynamics/spray.js';
import { Water } from '../src/sim/water/index.js';
import { halfWidth } from '../src/shared/bottle.js';
const run = (weather, seconds, each) => { const water = new Water({ seed: 11 }), s = new Simulation({ hydro, sails, water, seed: 11, weather, settle: 6, options: { sails: false } }); for (let i = 0; i < seconds * 60; i++) { s.step(); each(s, water); s.spray.begin(); } return s; };

test('storm: crests throw spindrift downwind, within the budget of a frame', () => {
  let n = 0, most = 0, amount = 0; const speed = [], up = []; const s = run('storm', 25, (s, w) => {
    most = Math.max(most, s.spray.count); const before = s.spray.count, b = s.spray.buf; for (let k = 0; k < before; k++) { const o = k * SPRAY_STRIDE; for (let c = 0; c < SPRAY_STRIDE; c++) assert.ok(Number.isFinite(b[o + c])); assert.ok(b[o + 6] > 0 && b[o + 6] <= 1); }
    s.spray.begin(); s.spray.crests(s.ship, w, s.wind); // the spindrift source on its own
    for (let k = 0; k < s.spray.count; k++) { const o = k * SPRAY_STRIDE, vx = b[o + 3], vz = b[o + 5]; n++; amount += b[o + 6]; speed.push(Math.hypot(vx, vz) / s.wind.U); up.push(b[o + 4]); assert.ok(b[o + 1] > 0.4, 'starts on a crest'); assert.ok(Math.abs(b[o + 2]) < halfWidth(b[o], b[o + 1]) + 0.7, 'inside the glass'); assert.ok(vx * s.wind.c + vz * s.wind.s > 0.5 * Math.hypot(vx, vz), 'flies downwind'); }
  }); const mean = v => v.reduce((a, c) => a + c, 0) / v.length;
  console.log(`   spindrift ${(n / 25).toFixed(0)} events/s, amount ${(amount / 25).toFixed(0)} /s, speed ${mean(speed).toFixed(2)} of the mean wind, ${mean(up).toFixed(2)} m/s up; all sources at most ${most} events in a step`);
  assert.ok(n / 25 > 200 && n / 25 < 6000, 'events per second ' + n / 25); assert.ok(mean(speed) > 0.5 && mean(speed) < 0.8); assert.ok(Math.min(...up) >= 1 && Math.max(...up) <= 2.5); assert.ok(most <= SPRAY_MAX); assert.equal(s.stats.faults, 0);
});
test('spindrift of a slow frame stops at its share of the buffer and leaves room for the slams', () => {
  let s0, w0; run('storm', 4, (s, w) => { s0 = s; w0 = w; }); const p = s0.spray; p.begin(); for (let i = 0; i < 400 && p.count < CREST_MAX; i++) p.crests(s0.ship, w0, s0.wind); assert.equal(p.count, CREST_MAX); for (let i = 0; i < 20; i++) p.crests(s0.ship, w0, s0.wind); assert.equal(p.count, CREST_MAX); p.emit(0, 0, 0, 0, 0, 0, 1); assert.equal(p.count, CREST_MAX + 1);
});
test('no gale, no spindrift: rain and calm throw none from the crests', () => { for (const w of ['rain', 'calm']) { const s = run(w, 6, () => {}); assert.equal(s.spray.crestCount, 0, w); } });
