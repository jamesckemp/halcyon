// Relief frames of the bottle sea:  node src/sim/water/tools/frames.mjs <preset> [t0=90] [dtFrame=1.5] [frames=4] [seed=1]
// writes shots/water/<preset>_<k>.png (sun-shaded relief, true slopes unless the sea is too flat to read) and prints statistics.
import { Water } from '../water.js';
import { renderRelief } from './relief.mjs';
import { WEATHER } from '../../../shared/weather.js';
const [name = 'breeze', t0 = 90, dtF = 1.5, nF = 4, seed = 1] = process.argv.slice(2), out = new URL('../../../../shots/water/', import.meta.url).pathname;
const w = new Water({ seed: +seed }), p = WEATHER[name]; w.setSea(p, true);
while (w.t < +t0) w.step(1 / 60);
for (let k = 0; k < +nF; k++) {
  const r = renderRelief(w, `${out}${name}_${k}.png`, { exaggerate: 'auto', both: false, S: 8 });
  console.log(name, 'frame', k, 't', w.t.toFixed(2), 'Hs(12 s)', w.Hs.toFixed(2), 'relief exaggeration', r.exaggeration.toFixed(2), 'rms slope', r.rmsSlope.toFixed(3), 'max |eta|', r.etaMax.toFixed(2), 'breaking cells', w.nBreaking, 'resets', w.diag.resets);
  const tn = w.t + +dtF; while (w.t < tn - 1e-9) w.step(1 / 60);
}
