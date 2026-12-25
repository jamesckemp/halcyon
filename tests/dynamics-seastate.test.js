// The sea the viewer sees: the storm reaches its preset within seconds and holds it, and stats.Hs (log line, light, sound)
// follows the surface itself.
import test from 'node:test';
import assert from 'node:assert/strict';
import { hydro, sails } from './support/ship-data.js';
import { Simulation } from '../src/sim/dynamics/sim.js';
import { Water } from '../src/sim/water/index.js';
const D = 180 / Math.PI, now = w => { let v = 0; for (const e of w.eta) v += e * e; return 4 * Math.sqrt(v / w.n); };
const make = (weather, seed, settle = 10) => { const water = new Water({ seed }); return { water, s: new Simulation({ hydro, sails, water, seed, weather, settle, options: { sails: false } }) }; };
const run = (o, T) => { const h = []; let roll = 0, clear = 99, top = 0; for (let i = 0; i < T * 60; i++) { o.s.step(); roll = Math.max(roll, Math.abs(o.s.stats.roll) * D); clear = Math.min(clear, o.s.stats.clearance); if (i % 30 === 29) { h.push(now(o.water)); for (const e of o.water.eta) if (e > top) top = e; } } return { h, roll, clear, top }; };
const mean = v => v.reduce((a, c) => a + c, 0) / v.length;

test('storm: 4.6 m at once and held, ship upright, clear of the glass', () => {
  for (const seed of [11, 5]) {
    const o = make('storm', seed), a = run(o, 15), b = run(o, 60), first = mean(a.h), hold = mean(b.h); console.log(`   seed ${seed}: Hs ${first.toFixed(2)} m over the first 15 s, ${hold.toFixed(2)} m over the next minute; roll max ${b.roll.toFixed(1)} deg, clearance ${b.clear.toFixed(1)} m, highest crest ${b.top.toFixed(1)} m`);
    assert.ok(first > 3.9 && first < 5.2, 'start ' + first); assert.ok(hold > 4.15 && hold < 4.85, 'mean ' + hold); assert.ok(b.roll > 5 && b.roll < 30); assert.ok(b.clear > 3); assert.ok(b.top < 0.45 * 16, 'crest below the ceiling of the model'); assert.equal(o.s.stats.faults + o.water.diag.resets, 0);
  }
});
test('a change of weather: the sea answers within a quarter of a minute and the reported height keeps up with it', () => {
  const o = make('calm', 11, 4); o.s.setWeather('storm'); run(o, 15); const up = now(o.water), told = o.s.stats.Hs; run(o, 15); const worst = []; o.s.setWeather('calm');
  for (let k = 0; k < 12; k++) { run(o, 5); worst.push([now(o.water), o.s.stats.Hs]); } console.log(`   calm -> storm after 15 s: ${up.toFixed(2)} m, reported ${told.toFixed(2)}; storm -> calm every 5 s, real/reported: ${worst.map(v => v.map(q => q.toFixed(2)).join('/')).join(' ')}`);
  assert.ok(up > 3 && told > 2.2); const last = worst.at(-1); assert.ok(last[0] < 0.5); for (const [r, t] of worst.slice(3)) assert.ok(Math.abs(t - r) < 0.12 + 0.6 * r, `reported ${t}, real ${r}`); assert.ok(Math.abs(last[1] - last[0]) < 0.12);
});
