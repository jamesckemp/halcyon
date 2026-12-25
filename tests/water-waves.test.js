// Free-surface solver: nonlinear wave physics against theory (Stokes wave, Cauchy-Poisson rings, breaking).
import test from 'node:test';
import assert from 'node:assert/strict';
import { HOSTank, omegaOfK, groupVelocity } from '../src/sim/water/index.js';

const G = 9.81;
/** long narrow flume: one cell row of physics (4 rows, 1 m wide), 0.5 m cells */
const flume = o => new HOSTank({ nx: 768, nz: 4, x0: 0, x1: 384, z0: 0, z1: 1, depth: 16, layers: [], ...o });
const row = (w, f) => { for (let i = 0; i < w.nx; i++) f(w.x0 + (i + 0.5) * w.dx, w.eta[w.nx + i], i); };

test('Stokes wave: third-order phase speed-up, bound second harmonic and crest/trough asymmetry', () => {
  const lam = 16, k = 2 * Math.PI / lam, om0 = Math.sqrt(G * k * Math.tanh(k * 16)), T = 2 * Math.PI / om0, cg = groupVelocity(k, 16), nT = 12;
  const env = x => 0.5 * (Math.tanh((x - 40) / 10) - Math.tanh((x - 200) / 10));
  // wave train with a flat top of 10 wavelengths, each point a deep-water Stokes wave of the local amplitude:
  // eta = a cos th + (k a^2 / 2) cos 2th + (3 k^2 a^3 / 8) cos 3th,  phi = a c exp(k y) sin th
  const run = eps => {
    const w = flume({}), a0 = eps / k;
    // ... plus the bound long wave of the group (set-down and return current, see below), so that no free long
    // waves are shed into the closed flume
    const c = om0 / k, zetaOf = a => -0.5 * G * a * a * (2 * cg / c - 0.5) / (G * 16 - cg * cg), UOf = a => (cg * zetaOf(a) - 0.5 * G * a * a / c) / 16;
    const pm = new Float64Array(w.nx + 1); for (let i = 0; i < w.nx; i++) pm[i + 1] = pm[i] + UOf(a0 * env((i + 0.5) * w.dx)) * w.dx; // int U dx at the cell faces
    w.setState(x => { const a = a0 * env(x), th = k * x; return zetaOf(a) + a * Math.cos(th) + 0.5 * k * a * a * Math.cos(2 * th) + 0.375 * k * k * a ** 3 * Math.cos(3 * th); },
      x => { const a = a0 * env(x), th = k * x, e = a * Math.cos(th) + 0.5 * k * a * a * Math.cos(2 * th), q = x / w.dx, i = Math.min(w.nx - 1, Math.floor(q)); return pm[i] + (pm[i + 1] - pm[i]) * (q - i) + a * Math.sqrt(G / k * (1 + (k * a) ** 2)) * Math.exp(k * e) * Math.sin(th); });
    const E0 = w.energy(); while (w.t < nT * T) w.step();
    // complex demodulation in the core of the train (which has moved with the group velocity)
    const xa = 40 + cg * w.t + 3 * lam, xb = 200 + cg * w.t - 3 * lam, z1 = [0, 0], z2 = [0, 0]; let s = 0, crest = [], trough = [];
    const e = new Float64Array(w.nx); row(w, (x, v, i) => { e[i] = v; if (x < xa || x > xb) return; const h = Math.sin(Math.PI * (x - xa) / (xb - xa)) ** 2; s += h; z1[0] += h * v * Math.cos(k * x); z1[1] -= h * v * Math.sin(k * x); z2[0] += h * v * Math.cos(2 * k * x); z2[1] -= h * v * Math.sin(2 * k * x); });
    for (let i = 1; i < w.nx - 1; i++) { const x = (i + 0.5) * w.dx; if (x < xa || x > xb) continue; const p = e[i - 1], q = e[i], r = e[i + 1], ext = q - (r - p) ** 2 / (8 * (r - 2 * q + p)); if (q > p && q >= r && q > 0) crest.push(ext); if (q < p && q <= r && q < 0) trough.push(ext); }
    const mean = a => a.reduce((u, v) => u + v, 0) / a.length;
    // local mean level (set-down): average over a whole number of wavelengths in the middle of the train
    let lvl = 0; const i0 = Math.round(((xa + xb) / 2 - 2 * lam) / w.dx), nl = Math.round(4 * lam / w.dx); for (let i = i0; i < i0 + nl; i++) lvl += e[i] / nl;
    return { w, z1, z2, a1: 2 * Math.hypot(...z1) / s, a2: 2 * Math.hypot(...z2) / s, crest: mean(crest) - lvl, trough: mean(trough) - lvl, lvl, setdown: zetaOf(2 * Math.hypot(...z1) / s), dE: w.energy() / E0 - 1, brk: w.nBreaking };
  };
  const lin = run(0.004), nl = run(0.15), ka = k * nl.a1;
  // Phase of the carrier relative to the linear run: -(om - om0) t. Theory for a wave GROUP on finite depth:
  //   om - om0 = om0 (ka)^2/2 * (9 - 10 T^2 + 9 T^4)/(8 T^4)  +  k U,       T = tanh kh  (Stokes; = 1.000 here)
  // U is the return current under the group (Longuet-Higgins & Stewart 1962): set-down zeta = -Sxx/(rho (g h -
  // cg^2)), Sxx = E (2 cg/c - 1/2), and continuity in the frame of the group U h = cg zeta - E/(rho c). The train is
  // 10 times longer than the water is deep, so the current is uniform over the depth and takes ~1/(kh) = 16 % off
  // the infinite-train Stokes shift.
  const dPhi = Math.atan2(nl.z1[1] * lin.z1[0] - nl.z1[0] * lin.z1[1], nl.z1[0] * lin.z1[0] + nl.z1[1] * lin.z1[1]), Th = Math.tanh(k * 16), stokes = 0.5 * ka * ka * (9 - 10 * Th ** 2 + 9 * Th ** 4) / (8 * Th ** 4);
  const E = 0.5 * G * nl.a1 ** 2, c = om0 / k, zeta = -E * (2 * cg / c - 0.5) / (G * 16 - cg * cg), U = (cg * zeta - E / c) / 16, theory = -(stokes * om0 + k * U) * nT * T;
  assert.ok(Math.abs(dPhi / theory - 1) < 0.05, `nonlinear phase shift ${dPhi} rad vs ${theory}`);
  const speedErr = Math.abs(dPhi - theory) / (om0 * nT * T);
  assert.ok(speedErr < 5e-4, `phase speed error ${speedErr}`);
  // bound second harmonic: amplitude k a^2 / 2, locked in phase to the crests
  assert.ok(Math.abs(nl.a2 / (0.5 * k * nl.a1 ** 2) - 1) < 0.10, `second harmonic ${nl.a2} vs ${0.5 * k * nl.a1 ** 2}`);
  const lock = Math.atan2(nl.z2[1] * (nl.z1[0] ** 2 - nl.z1[1] ** 2) - nl.z2[0] * 2 * nl.z1[0] * nl.z1[1], nl.z2[0] * (nl.z1[0] ** 2 - nl.z1[1] ** 2) + nl.z2[1] * 2 * nl.z1[0] * nl.z1[1]);
  assert.ok(Math.abs(lock) < 0.25, `second harmonic phase lock ${lock} rad`);
  // crests higher than troughs are deep, measured from the local mean level: crest + trough = k a^2 (to third order)
  const asym = (nl.crest + nl.trough) / (k * nl.a1 ** 2);
  assert.ok(Math.abs(asym - 1) < 0.12, `crest/trough asymmetry ${asym} of theory`);
  assert.ok(Math.abs(lin.crest + lin.trough) < 0.02 * lin.a1, 'the linear wave is symmetric');
  assert.equal(nl.brk, 0); assert.ok(Math.abs(nl.dE) < 2e-3, `energy change ${nl.dE}`);
  console.log(`  Stokes ka = ${ka.toFixed(3)}: phase shift after ${nT} periods ${dPhi.toFixed(4)} rad (theory ${theory.toFixed(4)}), phase-speed error ${(100 * speedErr).toFixed(4)} %, speed-up ${(100 * -dPhi / (om0 * nT * T)).toFixed(3)} % (theory ${(100 * -theory / (om0 * nT * T)).toFixed(3)} %: Stokes ${(100 * stokes).toFixed(3)} %, return current ${(100 * k * U / om0).toFixed(3)} %)`);
  console.log(`  second harmonic / (k a^2/2) = ${(nl.a2 / (0.5 * k * nl.a1 ** 2)).toFixed(3)}, lock ${lock.toFixed(3)} rad; crest ${nl.crest.toFixed(4)} m, trough ${nl.trough.toFixed(4)} m, (crest+trough)/(k a^2) = ${asym.toFixed(3)}; set-down ${(1e3 * nl.lvl).toFixed(2)} mm (theory ${(1e3 * nl.setdown).toFixed(2)} mm); energy change ${nl.dE.toExponential(1)}`);
});

test('Cauchy-Poisson: waves of a point pressure impulse match the exact linear solution; rings travel with their group velocity', () => {
  // impulse in a corner of a square tank = a quarter of the axisymmetric problem (the walls are mirrors). Weak (30 Pa s
  // peak, Gaussian footprint of 1.2 m standard radius), so that linear theory applies.
  const L = 144, h = 16, I = 30, r0 = 1.2, t = 30, rho = 1025;
  const w = new HOSTank({ nx: 192, nz: 192, x0: 0, x1: L, z0: 0, z1: L, depth: h, layers: [] });
  w.impulse(0, 0, I, r0); while (w.t < t - 1e-9) w.step();
  // (a) exact solution: eta(r, t) = -(1/(2 pi rho)) int Phat(k) (k tanh kh / om) sin(om t) J0(k r) k dk with
  //     Phat = 2 pi r0^2 I exp(-k^2 r0^2/2), summed over the mirror images of the corner in the four walls
  const j0 = x => { if (x < 8) { let u = 1, term = 1; const q = -x * x / 4; for (let m = 1; m < 60; m++) { term *= q / (m * m); u += term; } return u; } const z = 8 / x, y = z * z, xx = x - 0.785398164; return Math.sqrt(0.636619772 / x) * (Math.cos(xx) * (1 + y * (-0.1098628627e-2 + y * (0.2734510407e-4 + y * (-0.2073370639e-5 + y * 0.2093887211e-6)))) - z * Math.sin(xx) * (-0.1562499995e-1 + y * (0.1430488765e-3 + y * (-0.6911147651e-5 + y * (0.7621095161e-6 - y * 0.934935152e-7))))); };
  const dk = 0.001, ks = [], amp = []; for (let k = dk / 2; k < 5; k += dk) { const om = omegaOfK(k, h); ks.push(k); amp.push(-I * r0 * r0 / rho * Math.exp(-k * k * r0 * r0 / 2) * (k * Math.tanh(k * h) / om) * Math.sin(om * t) * k * dk); }
  const exact = r => { let u = 0; for (let q = 0; q < ks.length; q++) u += amp[q] * j0(ks[q] * r); return u; };
  let num = 0, den = 0, peak = 0; const z = 0.5 * w.dz;
  for (let i = 0; i < w.nx; i++) { const x = (i + 0.5) * w.dx, r = Math.hypot(x, z); if (r < 50 || r > 98) continue; let ex = 0; for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) ex += exact(Math.hypot(x - 2 * L * a, z - 2 * L * b)); num += (w.eta[i] - ex) ** 2; den += ex * ex; peak = Math.max(peak, Math.abs(ex)); }
  const err = Math.sqrt(num / den); assert.ok(err < 0.05, `deviation from the exact linear solution ${err}`);
  // (b) stationary phase: at radius r the local wavenumber k solves cg(k) = r/t and the phase is k r - om(k) t; the
  //     zero crossings sit where that phase is a multiple of pi, i.e. every ring is where its group velocity puts it
  const kOf = r => { let a = 1e-4, b = 6; for (let i = 0; i < 60; i++) { const m = 0.5 * (a + b); if (groupVelocity(m, h) > r / t) a = m; else b = m; } return 0.5 * (a + b); };
  const phase = r => { const k = kOf(r); return k * r - omegaOfK(k, h) * t; };
  const zc = []; let prev = null, xPrev = 0;
  for (let i = 0; i < w.nx; i++) { const x = (i + 0.5) * w.dx, v = w.eta[i]; if (prev !== null && (prev > 0) !== (v > 0)) zc.push(Math.hypot(xPrev + (x - xPrev) * prev / (prev - v), z)); prev = v; xPrev = x; }
  const used = zc.filter(r => { const k = kOf(r); return k > 0.28 && k < 0.9; }); assert.ok(used.length >= 7, `rings found: ${used.length}`);
  let worst = 0, worstR = 0; for (const r of used) { const p = phase(r) / Math.PI, d = Math.abs(p - Math.round(p)); worst = Math.max(worst, d); worstR = Math.max(worstR, d * Math.PI / kOf(r) / r); }
  assert.ok(worst < 0.06, `phase at the zero crossings off by ${worst} pi`); assert.ok(worstR < 5e-3, `ring radius error ${worstR}`);
  assert.ok(Math.abs(w.meanLevel()) < 1e-14);
  console.log(`  Cauchy-Poisson, t = ${t} s: rms deviation from the exact solution ${(100 * err).toFixed(2)} % for r = 50..98 m (peak ${(1e3 * peak).toFixed(3)} mm); ${used.length} zero crossings r = ${used[0].toFixed(1)}..${used[used.length - 1].toFixed(1)} m (lambda ${(2 * Math.PI / kOf(used[0])).toFixed(1)}..${(2 * Math.PI / kOf(used[used.length - 1])).toFixed(1)} m): phase error <= ${worst.toFixed(3)} pi, ring radius error <= ${(100 * worstR).toFixed(2)} % of cg t`);
});

test('breaking: energy is dissipated only where and when a focused wave group becomes steep', () => {
  // dispersive focusing (Rapp & Melville 1990): 48 components of equal steepness, lambda 7 ... 31 m, in phase at
  // x = 230 m, t = 50 s; S = sum of a_n k_n. Their flume: no breaking at S = 0.25, spilling from ~0.28, plunging 0.39.
  const N = 48, xf = 230, tf = 50, comps = []; for (let i = 0; i < N; i++) { const k = 0.2 + 0.7 * (i + 0.5) / N; comps.push([k, Math.sqrt(G * k * Math.tanh(k * 16))]); }
  const run = S => {
    const w = flume({}); w.setState(x => { let e = 0; for (const [k, om] of comps) e += S / (N * k) * Math.cos(k * (x - xf) + om * tf); return e; }, x => { let p = 0; for (const [k, om] of comps) p += S / (N * k) * G / om * Math.sin(k * (x - xf) + om * tf); return p; });
    const E0 = w.energy(), m0 = w.meanLevel(); let Epre = 0, xMin = 1e9, xMax = -1e9, tMin = 1e9, tMax = -1e9, peak = 0, slope = 0, mass = 0, calmSlope = 0; const f = new Float32Array(w.n * 4);
    while (w.t < 70) {
      w.step(); mass = Math.max(mass, Math.abs(w.meanLevel() - m0)); const ms = w.maxSlope(); slope = Math.max(slope, ms);
      if (Math.abs(w.t - 25) < 0.5 * w.dt) Epre = w.energy() / E0 - 1;
      let any = false;
      if (w.brkActive) { w.exportField(f); for (let i = 0; i < w.nx; i++) { const b = f[4 * (w.nx + i) + 3]; if (b > 0.05) { any = true; const x = (i + 0.5) * w.dx; xMin = Math.min(xMin, x); xMax = Math.max(xMax, x); tMin = Math.min(tMin, w.t); tMax = Math.max(tMax, w.t); peak = Math.max(peak, b); } } }
      if (!any && w.nBreaking === 0) calmSlope = Math.max(calmSlope, ms);
    }
    return { loss: 1 - w.energy() / E0, Epre, xMin, xMax, tMin, tMax, peak, slope, calmSlope, mass, brk: w.diag.Ebreak / E0, filt: w.diag.Efilter / E0, guard: w.diag.guard };
  };
  const mild = run(0.20), steep = run(0.35);
  assert.equal(mild.peak, 0, 'a mild group must not break'); assert.ok(Math.abs(mild.loss) < 5e-3, `mild group: energy change ${mild.loss}`);
  assert.ok(steep.peak > 0.2 && steep.peak <= 1, `breaking intensity ${steep.peak}`);
  assert.ok(steep.loss > 0.05 && steep.loss < 0.25, `steep group: energy loss ${steep.loss}`);
  assert.ok(Math.abs(steep.Epre) < 5e-3, `no loss before the group steepens (${steep.Epre})`);
  assert.ok(steep.xMin > xf - 45 && steep.xMax < xf + 30 && steep.tMin > tf - 20 && steep.tMax < tf + 15, `breaking region x ${steep.xMin}..${steep.xMax}, t ${steep.tMin}..${steep.tMax}`);
  assert.ok(steep.mass < 1e-13 && mild.mass < 1e-13);
  console.log(`  focusing group S = 0.20: max slope ${mild.slope.toFixed(2)}, energy change ${(-100 * mild.loss).toFixed(3)} %, no breaking`);
  console.log(`  focusing group S = 0.35: max slope ${steep.slope.toFixed(2)}, breaking x = ${steep.xMin.toFixed(0)}..${steep.xMax.toFixed(0)} m, t = ${steep.tMin.toFixed(1)}..${steep.tMax.toFixed(1)} s (focus ${xf} m, ${tf} s), peak intensity ${steep.peak.toFixed(2)}, energy lost ${(100 * steep.loss).toFixed(1)} % (eddy viscosity ${(100 * steep.brk).toFixed(1)} %, filter ${(100 * steep.filt).toFixed(1)} %; before t = 25 s: ${(-100 * steep.Epre).toFixed(3)} %), mean level drift ${steep.mass.toExponential(1)} m`);
});
