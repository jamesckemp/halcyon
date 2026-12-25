// Free-surface solver, conservative core (src/sim/water/core.js): transforms, dispersion, sloshing, mass, energy.
import test from 'node:test';
import assert from 'node:assert/strict';
import { HOSTank } from '../src/sim/water/index.js';
import { Transforms, CC, SC, CS } from '../src/sim/water/fft.js';

const G = 9.81;
const tank = o => new HOSTank({ nx: 64, nz: 32, x0: 0, x1: 40, z0: 0, z1: 20, depth: 16, breaking: false, layers: [], ...o });
/** angular frequency of a spectral coefficient from its zero crossings over nPer periods */
function measureOmega(w, q, omGuess, nPer = 12) {
  const T = 2 * Math.PI / omGuess, tEnd = nPer * T; let prev = w.eH[q], tPrev = w.t; const z = [];
  while (w.t < tEnd) { w.step(); const v = w.eH[q]; if ((prev > 0) !== (v > 0)) z.push(tPrev + (w.t - tPrev) * prev / (prev - v)); prev = v; tPrev = w.t; }
  return Math.PI * (z.length - 1) / (z[z.length - 1] - z[0]);
}

test('cosine/sine transforms: analytic modes, derivatives and round trip', () => {
  for (const [nx, nz] of [[24, 16], [48, 12], [96, 48]]) {
    const T = new Transforms(nx, nz), n = nx * nz, M = T.Mx * T.Mz, a = new Float64Array(n), b = new Float64Array(n), A = new Float64Array(M), Bc = new Float64Array(M), mask = new Uint8Array(M).fill(1);
    const m = 3, j = 2, m2 = 5, j2 = 1;
    for (let r = 0; r < nz; r++) for (let i = 0; i < nx; i++) { a[r * nx + i] = 0.7 * Math.cos(Math.PI * m * (i + 0.5) / nx) * Math.cos(Math.PI * j * (r + 0.5) / nz) + 0.25; b[r * nx + i] = -1.3 * Math.cos(Math.PI * m2 * (i + 0.5) / nx) * Math.cos(Math.PI * j2 * (r + 0.5) / nz); }
    T.forwardPair(a, A, b, Bc, mask);
    for (let q = 0; q < M; q++) { const ea = q === j * T.Mx + m ? 0.7 : q === 0 ? 0.25 : 0, eb = q === j2 * T.Mx + m2 ? -1.3 : 0; assert.ok(Math.abs(A[q] - ea) < 1e-12 && Math.abs(Bc[q] - eb) < 1e-12, `coefficient ${q} of ${nx}x${nz}`); }
    // inverse (value) and the two derivative types: d/dx -> -kx sin cos (SC), d/dz -> -kz cos sin (CS)
    const mulX = new Float64Array(M), mulZ = new Float64Array(M), v = new Float64Array(n), dxF = new Float64Array(n), dzF = new Float64Array(n), v2 = new Float64Array(n);
    for (let r = 0, q = 0; r < T.Mz; r++) for (let i = 0; i < T.Mx; i++, q++) { mulX[q] = -Math.PI * i; mulZ[q] = -Math.PI * r; }
    T.inversePair(A, null, CC, v, Bc, null, CC, v2); T.inversePair(A, mulX, SC, dxF, A, mulZ, CS, dzF);
    let e = 0; for (let r = 0; r < nz; r++) for (let i = 0; i < nx; i++) {
      const p = r * nx + i, X = Math.PI * m * (i + 0.5) / nx, Z = Math.PI * j * (r + 0.5) / nz;
      e = Math.max(e, Math.abs(v[p] - a[p]), Math.abs(v2[p] - b[p]), Math.abs(dxF[p] + 0.7 * Math.PI * m * Math.sin(X) * Math.cos(Z)), Math.abs(dzF[p] + 0.7 * Math.PI * j * Math.cos(X) * Math.sin(Z)));
    }
    assert.ok(e < 1e-11, `inverse/derivative error ${e}`);
  }
});

test('linear dispersion omega^2 = (g k + sigma k^3 / rho) tanh(k h): phase speed of several modes within 0.5 %', () => {
  const cases = [
    { m: 1, j: 0, o: {} },                              // long: kh = 1.26 (finite depth matters)
    { m: 4, j: 0, o: {} }, { m: 0, j: 3, o: {} },        // intermediate
    { m: 6, j: 5, o: {} },                               // oblique, deep
    { m: 14, j: 0, o: {} },                              // near the resolved limit of this grid
    { m: 2, j: 1, o: { depth: 1.5 } },                   // shallow: kh = 0.26
    { m: 12, j: 0, o: { x1: 0.1, z1: 0.05, depth: 0.05, dt: 1 / 6000, sigma: 0.074 } }, // gravity-capillary ripple, lambda = 16.7 mm: the capillary term equals gravity
  ];
  let worst = 0;
  for (const c of cases) {
    const w = tank(c.o), k = Math.hypot(Math.PI * c.m / w.Lx, Math.PI * c.j / w.Lz), om = Math.sqrt((G * k + w.sigma * k ** 3 / w.rho) * Math.tanh(k * w.h));
    w.setState((x, z) => 1e-4 / k * Math.cos(Math.PI * c.m * x / w.Lx) * Math.cos(Math.PI * c.j * z / w.Lz), null);
    const got = measureOmega(w, c.j * w.Mx + c.m, om), err = Math.abs(got / om - 1); worst = Math.max(worst, err);
    assert.ok(err < 5e-3, `mode (${c.m},${c.j}) k=${k.toFixed(3)}: omega ${got} vs ${om} (rel ${err.toExponential(2)})`);
    if (c.o.sigma) assert.ok(w.sigma * k * k / (w.rho * G) > 0.15, 'the capillary case must have a significant capillary term');
  }
  console.log(`  dispersion: worst relative phase-speed error ${worst.toExponential(2)}`);
});

test('sloshing: periods of the lowest modes and the exact response to a step of horizontal acceleration', () => {
  // the bottle's box: 156 m x 66.4 m x 16 m
  const w = new HOSTank({ nx: 96, nz: 48, x0: -68, x1: 88, z0: -33.2, z1: 33.2, depth: 16, breaking: false, layers: [] });
  const om = (m, j) => { const k = Math.hypot(Math.PI * m / w.Lx, Math.PI * j / w.Lz); return Math.sqrt(G * k * Math.tanh(k * w.h)); };
  // uniform acceleration ax of the bottle = body force -ax on the water: each odd x-mode answers
  // eta_m(t) = E_m (1 - cos om_m t),  E_m = -(ax / g) X_m,  X_m = -4 L / (pi m)^2  the cosine coefficient of (x - xc)
  const ax = 0.02, az = -0.015; w.setAcceleration(ax, az);
  const T1 = 2 * Math.PI / om(1, 0); let err = 0, errZ = 0, peak = 0, tPeak = 0, peakZ = 0, tPeakZ = 0;
  while (w.t < 1.25 * T1) {
    w.step();
    for (const m of [1, 3]) { const E = (ax / G) * 4 * w.Lx / (Math.PI * m) ** 2; err = Math.max(err, Math.abs(w.eH[m] - E * (1 - Math.cos(om(m, 0) * w.t))) / E); }
    const Ez = (az / G) * 4 * w.Lz / Math.PI ** 2; errZ = Math.max(errZ, Math.abs(w.eH[w.Mx] - Ez * (1 - Math.cos(om(0, 1) * w.t))) / Math.abs(Ez));
    if (w.eH[1] > peak) { peak = w.eH[1]; tPeak = w.t; } if (-w.eH[w.Mx] > peakZ) { peakZ = -w.eH[w.Mx]; tPeakZ = w.t; }
  }
  assert.ok(err < 0.01 && errZ < 0.01, `modal response error x ${err}, z ${errZ}`);
  assert.ok(Math.abs(tPeak / (T1 / 2) - 1) < 0.01, `longitudinal slosh half period ${tPeak} vs ${T1 / 2}`);
  assert.ok(Math.abs(tPeakZ / (Math.PI / om(0, 1)) - 1) < 0.015, `transverse slosh half period ${tPeakZ}`);
  assert.ok(Math.abs(w.meanLevel()) < 1e-14);
  console.log(`  slosh periods: (1,0) ${T1.toFixed(2)} s, (0,1) ${(2 * Math.PI / om(0, 1)).toFixed(2)} s; modal response error ${(100 * Math.max(err, errZ)).toFixed(3)} %`);
  // free decay-less oscillation after the acceleration stops: period of mode (2,0) from a released profile
  const v = tank({ x1: 156, z1: 66.4, nx: 96, nz: 48 }); v.setState((x) => 0.01 * Math.cos(2 * Math.PI * x / 156), null);
  const k2 = 2 * Math.PI / 156, o2 = Math.sqrt(G * k2 * Math.tanh(k2 * 16)); assert.ok(Math.abs(measureOmega(v, 2, o2, 4) / o2 - 1) < 1e-3);
});

test('mass: the mean level is conserved to round-off, also with breaking, impulses, pressure patches and tilts', () => {
  const w = tank({ breaking: true, layers: [-2, -5] });
  w.setState((x, z) => 2.2 * Math.exp(-((x - 20) ** 2 + (z - 9) ** 2) / 3) - 0.2 * Math.cos(Math.PI * 3 * x / 40), null); // steep hump: breaks
  const m0 = w.meanLevel(); let worst = 0, broke = 0;
  const patch = w.addPressure((x, z) => 800 * Math.exp(-((x - 10) ** 2 + (z - 12) ** 2) / 8), { x0: 2, x1: 18, z0: 4, z1: 20 });
  for (let s = 0; s < 1500; s++) {
    if (s === 200) w.impulse(30, 5, 4000, 1.5); if (s === 500) w.setAcceleration(0.3, -0.2); if (s === 800) { w.setAcceleration(0, 0); w.removePressure(patch); }
    w.step(); worst = Math.max(worst, Math.abs(w.meanLevel() - m0)); broke += w.brkActive ? 1 : 0;
  }
  assert.ok(broke > 0, 'the test state must break');
  assert.ok(worst < 1e-13, `mean level drift ${worst}`);
  // grid mean of the elevation field itself (what a caller would integrate)
  let s = 0; for (let i = 0; i < w.n; i++) s += w.eta[i]; assert.ok(Math.abs(s / w.n - m0) < 1e-12);
  console.log(`  mass: max |mean level - initial| = ${worst.toExponential(2)} m over 25 s with breaking active in ${broke} steps`);
});

test('energy: no forcing, no dissipation -> conserved (linear < 0.1 %, nonlinear ak = 0.15 < 1 %, over 100 periods)', () => {
  const run = (ak, order, integrator) => {
    const w = tank({ order, integrator, nx: 64, nz: 16, x1: 40, z1: 10 }), m = 6, k = Math.PI * m / w.Lx, om = Math.sqrt(G * k * Math.tanh(k * w.h)), T = 2 * Math.PI / om;
    w.setState((x) => ak / k * Math.cos(k * x), null); const E0 = w.energy(); let worst = 0;
    while (w.t < 100 * T) { for (let i = 0; i < 20; i++) w.step(); worst = Math.max(worst, Math.abs(w.energy() / E0 - 1)); }
    return { worst, filt: w.diag.Efilter / E0, slope: w.maxSlope() };
  };
  const lin = run(1e-3, 3, 'ab3'); assert.ok(lin.worst < 1e-3, `linear energy drift ${lin.worst}`);
  const out = [`linear ${lin.worst.toExponential(1)}`];
  for (const [order, integ] of [[3, 'ab3'], [2, 'ab3'], [3, 'rk4']]) { const r = run(0.15, order, integ); assert.ok(r.worst < 1e-2, `M=${order} ${integ}: energy drift ${r.worst}`); out.push(`M=${order} ${integ} ${r.worst.toExponential(1)}`); }
  console.log(`  energy drift over 100 periods: ${out.join(', ')}`);
});

test('sub-surface sampling: velocity and dynamic pressure of a linear wave at depth', () => {
  const w = tank({ nx: 96, nz: 16, x1: 60, z1: 10, layers: [-1.6, -3.6, -6.4, -11] }), m = 4, k = Math.PI * m / w.Lx, om = Math.sqrt(G * k * Math.tanh(k * w.h)), a = 0.02;
  // standing wave eta = a cos kx cos om t; start at the node of time (eta = 0, psi maximal) so velocities are finite at once
  w.setState(null, (x) => a * G / om * Math.cos(k * x)); const out = new Float64Array(4);
  for (let s = 0; s < 90; s++) w.step();
  const t = w.t; let eu = 0, ep = 0;
  for (const y of [-1.6, -2.5, -3.6, -5, -6.4, -9]) for (const x of [7.3, 18.1, 26.4, 41.9]) {
    w.sample(x, y, 5, out); const f = Math.cosh(k * (y + w.h)) / Math.cosh(k * w.h), fs = Math.sinh(k * (y + w.h)) / Math.cosh(k * w.h);
    // phi = (a g / om) f cos kx cos om t  ->  u = -(a g k / om) f sin kx cos om t, v = (a g k/om) fs cos kx cos om t, p_dyn = -rho phi_t = rho a g f cos kx sin om t
    const u = -a * G * k / om * f * Math.sin(k * x) * Math.cos(om * t), v = a * G * k / om * fs * Math.cos(k * x) * Math.cos(om * t), p = w.rho * a * G * f * Math.cos(k * x) * Math.sin(om * t);
    eu = Math.max(eu, Math.abs(out[0] - u), Math.abs(out[1] - v)); ep = Math.max(ep, Math.abs(out[3] - p));
  }
  const U = a * G * k / om, P = w.rho * G * a;
  assert.ok(eu < 0.05 * U, `velocity error ${eu / U} of the surface amplitude`); assert.ok(ep < 0.05 * P, `pressure error ${ep / P}`);
  console.log(`  sub-surface: max velocity error ${(100 * eu / U).toFixed(1)} %, dynamic pressure error ${(100 * ep / P).toFixed(1)} % of the surface amplitudes (vertical interpolation between 4 layers, one layer refreshed per step)`);
});
