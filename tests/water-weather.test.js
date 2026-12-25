// Weather transitions in the bottle: continuity, build-up of a storm, decay into swell.
import test from 'node:test';
import assert from 'node:assert/strict';
import { Water } from '../src/sim/water/index.js';
import { measure } from '../src/sim/water/tools/seastats.mjs';
import { WEATHER } from '../src/shared/weather.js';

test('weather changes: calm -> storm builds over tens of seconds, storm -> calm decays into the longer swell; no jumps', () => {
  const w = new Water({ seed: 1 }); w.setSea(WEATHER.calm, true);
  const inst = () => { let s = 0; for (const c of w.shipCells) s += w.eta[c] ** 2; return 4 * Math.sqrt(s / w.shipCells.length); };
  const run = T => { const h = []; let jump = 0, prev = inst(); for (let s = 1; s <= T * 60; s++) { w.step(1 / 60); const v = inst(); jump = Math.max(jump, Math.abs(v - prev)); prev = v; if (s % 300 === 0) h.push(v); } return { h, jump }; };
  const calm = measure(w, 30), H0 = inst();
  w.setSea(WEATHER.storm); const up = run(60);
  // the commanded sea is blended in within a few seconds and then has to travel in from the windward wall;
  // what is there is raised by the wind meanwhile, and the first group of high waves may stand above the mean of the sea
  assert.ok(up.h[0] < 0.25 * 4.6, `5 s after the change Hs is ${up.h[0]} m`); assert.ok(up.h[3] > 0.5 * 4.6 && up.h[3] < 1.35 * 4.6, `after 20 s: ${up.h[3]} m`);
  assert.ok(Math.max(...up.h.slice(6)) > 0.8 * 4.6, `after 35 - 60 s: ${up.h.slice(6)}`); assert.ok(up.jump < 0.05, `largest change of the ship-area Hs in one step ${up.jump} m`);
  run(15); w.setSea(WEATHER.calm); const down = run(20), mid = measure(w, 30), late = run(30);
  for (let i = 1; i < down.h.length; i++) assert.ok(down.h[i] < down.h[i - 1] * 1.05, `decay is monotonic: ${down.h}`);
  assert.ok(down.h[3] > 0.5 && down.h[3] < 0.75 * 4.6, `20 s after the wind dropped: ${down.h[3]} m`); assert.ok(down.jump < 0.05);
  // what is left is swell: far lower than the storm, and LONGER than the calm sea's own waves (same estimator, same
  // window length, measured on the calm sea at the start)
  assert.ok(mid.Tz > 1.08 * calm.Tz, `zero-crossing period of the decaying swell ${mid.Tz} s, of the calm sea ${calm.Tz} s`);
  assert.ok(late.h[late.h.length - 1] < 0.6, `80 s after: ${late.h}`); assert.equal(w.diag.resets, 0); assert.ok(Math.abs(w.meanLevel()) < 1e-13);
  console.log(`  calm (${H0.toFixed(2)} m, Tz ${calm.Tz.toFixed(2)} s) -> storm, Hs every 5 s: ${up.h.map(v => v.toFixed(2)).join(' ')}; largest change per step ${(100 * up.jump).toFixed(1)} cm`);
  console.log(`  storm -> calm, Hs every 5 s: ${down.h.map(v => v.toFixed(2)).join(' ')} | 20-50 s after: Hs ${mid.Hs.toFixed(2)} m, Tz ${mid.Tz.toFixed(2)} s | then ${late.h.map(v => v.toFixed(2)).join(' ')}`);
});
