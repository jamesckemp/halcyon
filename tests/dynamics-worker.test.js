import test from 'node:test';
import assert from 'node:assert/strict';
import { hydro, sails } from './support/ship-data.js';
import { AiryWater } from './support/airy.js';
import { Host } from '../src/sim/dynamics/host.js';
import { WEATHER } from '../src/shared/weather.js';
function rigUp(seed = 3) { const out = []; let t = 0; const jobs = []; const h = new Host({ post: m => out.push(m), now: () => t, later: (f, ms) => jobs.push(f), makeWater: () => { const w = new AiryWater({ seed, nx: 16, nz: 8 }); return { water: w }; } }); return { h, out, jobs, wall: ms => { t += ms; } }; }
const init = { type: 'init', assets: { hydro, sails }, seed: 3, weather: 'breeze', settle: 1, manual: true };
test('protocol: ready, frame layout, deterministic advance', async () => {
  const a = rigUp(), b = rigUp(); for (const r of [a, b]) { await r.h.onMessage(init); await r.h.onMessage({ type: 'advance', seconds: 1, id: 5 }); await r.h.onMessage({ type: 'weather', preset: WEATHER.storm }); await r.h.onMessage({ type: 'advance', seconds: 1.5, id: 6 }); }
  assert.equal(a.out[0].type, 'ready'); const f = a.out.at(-1), g = b.out.at(-1); assert.equal(f.advanceId, 6); assert.ok(Math.abs(f.frame.t - 2.5) < 1e-6); assert.equal(f.frame.field.length, 16 * 8 * 4); assert.equal(f.frame.sails.length, a.out[0].sailLength); assert.deepEqual(f.frame.pose, g.frame.pose); assert.deepEqual(f.frame.sails, g.frame.sails); for (const e of a.out[0].table) assert.ok(e.offset + 3 * e.nu * e.nv <= a.out[0].sailLength);
});
test('clock: follows wall time, never spirals, pauses, scales', async () => {
  const r = rigUp(); await r.h.onMessage(init); const s = r.h.sim; r.h.reanchor(); const t0 = s.t; for (let i = 0; i < 60; i++) { r.wall(1000 / 60); r.h.pump(); } assert.ok(Math.abs(s.t - t0 - 1) < 0.05, 'one second in one second'); r.wall(5000); assert.ok(r.h.pump() <= 3, 'bounded catch-up'); const t1 = s.t; r.wall(1000 / 60); r.h.pump(); assert.ok(s.t - t1 < 0.06, 'dropped time stays dropped');
  await r.h.onMessage({ type: 'pause', on: true }); const t2 = s.t; r.wall(500); r.h.pump(); assert.equal(s.t, t2); await r.h.onMessage({ type: 'pause', on: false }); await r.h.onMessage({ type: 'timeScale', value: 0.5 }); const t3 = s.t; for (let i = 0; i < 60; i++) { r.wall(1000 / 60); r.h.pump(); } assert.ok(Math.abs(s.t - t3 - 0.5) < 0.05, 'half speed');
});
test('errors are reported, not thrown', async () => { const r = rigUp(); await r.h.onMessage(init); await r.h.onMessage({ type: 'weather', preset: 'nonsense' }); assert.equal(r.out.at(-1).type, 'error'); });
test('tap: strength and radius reach the water; an old call without a radius keeps the default', async () => { const r = rigUp(), taps = []; await r.h.onMessage(init); r.h.sim.water.tap = (...a) => taps.push(a); await r.h.onMessage({ type: 'tap', x: 10, z: 26, strength: 6, radius: 4 }); await r.h.onMessage({ type: 'tap', x: 1, z: 2 }); assert.deepEqual(taps, [[10, 26, 6, 4], [1, 2, 1, 2.5]]); });
test('a long advance delivers only the spray of its last moment', async () => { const r = rigUp(); await r.h.onMessage(init); const s = r.h.sim.spray; let k = 0; s.step = () => { k++; s.emit(k, 0, 0, 0, 1, 0, 0.5); }; await r.h.onMessage({ type: 'advance', seconds: 5, id: 9 }); const f = r.out.at(-1).frame; assert.equal(f.sprayCount, 3); assert.equal(f.spray[0], 298); });
