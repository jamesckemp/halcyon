// Acceptance checks shared by tests/water-preset-*.test.js and tests/water-chaos-*.test.js (one preset / one
// segment per file, so that `node --test` runs them on separate cores).
import assert from 'node:assert/strict';
import { Water, secondOrderFactor } from '../index.js';
import { WEATHER } from '../../../shared/weather.js';
import { presetRun } from './seastats.mjs';

const rayleigh = P => Math.sqrt(-Math.log(P) / 8);               // crest height / Hs exceeded with probability P
/** second-order narrow-band (Tayfun 1980) crest height / Hs; mu = k sigma D+, D+ the finite-depth factor */
export const tayfun = (P, mu) => { const z = Math.sqrt(-2 * Math.log(P)); return z * (1 + 0.5 * mu * z) / 4; };

export function presetTest(test, name, { settle = 30, T = 130, HsTol = 0.12 } = {}) {
  test(`sea state '${name}': Hs and Tp in the ship's area, direction of travel, second-order statistics`, () => {
    const r = presetRun(name, { settle, T }), p = r.target, sig = r.Hs / 4, mu = r.kp * sig * secondOrderFactor(r.kp * r.w.h), skewNB = 3 * mu;
    assert.equal(r.resets, 0, 'solver fell back to a backup state');
    assert.ok(Math.abs(r.HsRatio - 1) < HsTol, `Hs ${r.Hs} m, target ${p.Hs} m`);
    assert.ok(Math.abs(r.TpRatio - 1) < 0.10, `Tp ${r.Tp} s, target ${r.TpTarget} s`);
    // the waves travel downwind: direction of the mean energy flux (lowered a few degrees by the 25 % reflection of
    // the side walls), and most of the motion is progressive, not standing
    assert.ok(Math.abs(r.dirError) < 12, `mean direction ${r.dir} deg, wind ${p.windDir} deg`); assert.ok(r.progressive > 0.55, `progressive index ${r.progressive}`);
    // crests sharper than troughs: skewness of second-order theory, 3 k sigma D+ for a narrow band, lowered by the
    // bandwidth and the directional spread (Fedele & Tayfun 2009: factor 1 - nu + nu^2 ~ 0.75)
    assert.ok(r.skew > 0.55 * skewNB && r.skew < 1.1 * skewNB, `skewness ${r.skew}, narrow-band theory ${skewNB}`);
    assert.ok(r.kurt > 2.5 && r.kurt < 3.5, `kurtosis ${r.kurt}`);
    const c10 = r.crest10 / r.Hs, c01 = r.crest01 / r.Hs, muS = r.skew / 3;
    let extra = '';
    if (name === 'storm' || name === 'rain') {
      // crest heights against Rayleigh (linear) and Tayfun (second order); the highest crests of a breaking sea stay
      // below Tayfun
      assert.ok(Math.abs(c10 / tayfun(0.1, mu) - 1) < 0.06, `crest height exceeded by 10 %: ${c10} Hs, Tayfun ${tayfun(0.1, mu)}`);
      assert.ok(c01 > rayleigh(0.01) && c01 < 1.03 * tayfun(0.01, mu), `crest height exceeded by 1 %: ${c01} Hs (Rayleigh ${rayleigh(0.01)}, Tayfun ${tayfun(0.01, mu)})`);
      extra = `; breaking over ${(100 * r.breakingFraction).toFixed(1)} % of the area`;
    } else assert.ok(Math.abs(c10 / tayfun(0.1, muS) - 1) < 0.08, `crest height exceeded by 10 %: ${c10} Hs`);
    console.log(`  ${name}: Hs ${r.Hs.toFixed(3)} m (target ${p.Hs}, ${(100 * (r.HsRatio - 1)).toFixed(1)} %), Tp ${r.Tp.toFixed(2)} s (target ${r.TpTarget.toFixed(2)}, ${(100 * (r.TpRatio - 1)).toFixed(1)} %), direction ${r.dir.toFixed(1)} deg (wind ${p.windDir}), progressive index ${r.progressive.toFixed(2)}`);
    console.log(`  ${name}: skewness ${r.skew.toFixed(3)} (3 k sigma D+ = ${skewNB.toFixed(3)}), kurtosis ${r.kurt.toFixed(2)}, crest/Hs at 10 % ${c10.toFixed(3)} (Rayleigh ${rayleigh(0.1).toFixed(3)}, Tayfun ${tayfun(0.1, mu).toFixed(3)}), at 1 % ${c01.toFixed(3)} (${rayleigh(0.01).toFixed(3)}, ${tayfun(0.01, mu).toFixed(3)}), ${r.crests} crests${extra}; rms slope ${r.rmsSlope.toFixed(3)}, ${r.msPerStep.toFixed(2)} ms/step`);
  });
}

/** small deterministic generator for the chaos runs */
const lcg = seed => { let s = (seed * 2654435761) >>> 0 || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; };

/**
 * `seconds` of storm with random taps on the glass, tilts (steps and ramps of the horizontal acceleration, requests up to
 * 1.1 m/s2, which the solver limits to 0.5), a wandering pressure patch and weather flips (single changes and bursts of changes 0.3 s apart), always
 * returning to the storm. Throws on any non-finite value, on a fallback of the solver, or on a blow-up.
 */
export function chaosRun(seed, seconds, hook = null) {
  const rnd = lcg(seed), names = Object.keys(WEATHER), w = new Water({ seed }), f = new Float32Array(w.n * 4), out7 = new Float64Array(7);
  w.setSea(WEATHER.storm, true);
  const patch = { x: 0, z: 0, p: 0 }, h = w.addPressure((x, z) => patch.p * Math.exp(-((x - patch.x) ** 2 + (z - patch.z) ** 2) / 50), { x0: -20, x1: 20, z0: -20, z1: 20 });
  let tTap = 1, tTilt = 2, tFlip = 5, burst = 0, ax = 0, az = 0, axT = 0, azT = 0, ramp = 1, taps = 0, flips = 0, tilts = 0, maxEta = 0, maxSlope = 0, maxLevel = 0, stormTime = 0, cur = 'storm', maxU = 0;
  const steps = Math.round(seconds * 60);
  for (let s = 0; s < steps; s++) {
    const t = s / 60;
    if (t >= tTap) { w.tap(-66 + 150 * rnd(), -30 + 60 * rnd(), 0.3 + 2.2 * rnd()); taps++; tTap = t + 0.2 + 4 * rnd() ** 2; }
    if (t >= tTilt) { axT = (rnd() < 0.2 ? 0 : 1.6 * rnd() - 0.8); azT = (rnd() < 0.2 ? 0 : 1.6 * rnd() - 0.8); ramp = rnd() < 0.4 ? 1 : 0.02 + 0.1 * rnd(); tilts++; tTilt = t + 0.3 + 5 * rnd(); }
    ax += (axT - ax) * ramp; az += (azT - az) * ramp; w.setAcceleration(ax, az);
    if (t >= tFlip) {
      if (burst > 0) { burst--; cur = names[Math.floor(rnd() * names.length)]; tFlip = t + 0.3; }
      else if (cur !== 'storm') { cur = 'storm'; tFlip = t + 12 + 20 * rnd(); if (rnd() < 0.3) burst = 3 + Math.floor(4 * rnd()); }
      else { cur = names[Math.floor(rnd() * names.length)]; tFlip = t + 1 + 6 * rnd(); }
      w.setSea(WEATHER[cur], rnd() < 0.1); flips++;
    }
    if (cur === 'storm') stormTime += 1 / 60;
    patch.x = 30 * Math.sin(0.11 * t); patch.z = 12 * Math.sin(0.23 * t); patch.p = 9000 * (1 + Math.sin(0.7 * t)); h.x0 = patch.x - 20; h.x1 = patch.x + 20; h.z0 = patch.z - 20; h.z1 = patch.z + 20;
    w.step(1 / 60); if (hook) hook(w, t, cur, ax, az);
    if (s % 10 === 0) {
      w.exportField(f); let bad = 0, me = 0, why = ''; for (let i = 0; i < f.length; i += 4) { const e = f[i]; if (!(Math.abs(e) < 1e3) || !Number.isFinite(f[i + 1] + f[i + 2] + f[i + 3]) || f[i + 3] < 0 || f[i + 3] > 1) { bad++; why = `cell ${i / 4}: eta ${e}, u ${f[i + 1]}, w ${f[i + 2]}, breaking ${f[i + 3]}`; } else if (Math.abs(e) > me) me = Math.abs(e); const u = Math.hypot(f[i + 1], f[i + 2]); if (u > maxU) maxU = u; }
      assert.equal(bad, 0, `non-finite or out-of-range field values at t = ${t} (${why}, weather ${cur})`);
      w.surface(patch.x, patch.z, out7); assert.ok(out7.every(Number.isFinite) && Number.isFinite(w.pressure(patch.x, -3, patch.z)) && w.velocity(patch.x, -3, patch.z).every(Number.isFinite), 'sampling returned a non-finite value');
      maxEta = Math.max(maxEta, me); maxSlope = Math.max(maxSlope, w.maxSlope()); maxLevel = Math.max(maxLevel, Math.abs(w.meanLevel()));
    }
    assert.equal(w.diag.resets, 0, `solver fell back to a backup state at t = ${t}`);
  }
  return { seed, seconds, taps, tilts, flips, stormTime, maxEta, maxSlope, maxU, maxLevel, guard: w.diag.guard, resets: w.diag.resets, Hs: w.Hs, depth: w.h };
}

export function chaosTest(test, seed, seconds = 150) {
  test(`robustness: ${seconds} s of storm with random taps, tilts, a moving pressure patch and weather flips (seed ${seed})`, () => {
    const t0 = performance.now(), r = chaosRun(seed, seconds);
    assert.equal(r.resets, 0); assert.ok(r.maxEta < 0.6 * r.depth, `largest elevation ${r.maxEta} m`); assert.ok(r.maxSlope < 2.5, `largest slope ${r.maxSlope}`); assert.ok(r.maxU < 25, `largest surface speed ${r.maxU} m/s`); assert.ok(r.maxLevel < 1e-12, `mean level ${r.maxLevel}`);
    console.log(`  chaos seed ${seed}: ${seconds} s (${r.stormTime.toFixed(0)} s in storm), ${r.taps} taps, ${r.tilts} tilts, ${r.flips} weather changes: no NaN, no fallback; max |eta| ${r.maxEta.toFixed(2)} m, max slope ${r.maxSlope.toFixed(2)}, max surface speed ${r.maxU.toFixed(1)} m/s, mean-level drift ${r.maxLevel.toExponential(1)} m, ${((performance.now() - t0) / (seconds * 60)).toFixed(2)} ms/step`);
  });
}
