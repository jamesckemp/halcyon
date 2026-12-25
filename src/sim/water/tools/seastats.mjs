// Sea-state statistics of a running Water instance in the ship's area (used by the tests and by the docs).
//   node src/sim/water/tools/seastats.mjs <preset> [seconds=130] [settle=30] [seed=1]
import { Water, omegaOfK } from '../index.js';
import { WEATHER } from '../../../shared/weather.js';

/** probes: every `stride`-th cell of the ship box in both directions */
export function probeCells(w, stride = 6) {
  const [x0, x1, z0, z1] = w.wo.shipBox, out = [];
  for (let j = 0; j < w.nz; j += stride) for (let i = 0; i < w.nx; i += stride) { const x = w.x0 + (i + 0.5) * w.dx, z = w.z0 + (j + 0.5) * w.dz; if (x >= x0 && x <= x1 && z >= z0 && z <= z1) out.push(j * w.nx + i); }
  return out;
}

/**
 * Advance `w` by T seconds and return the statistics of that stretch:
 * Hs = 4 sigma, Tp (Young 1995: frequency centroid of S^4, Welch spectrum of the probe records), Tz (mean zero
 * up-crossing period of the probe records), mean direction and
 * progressive index of the energy flux -<eta_t grad eta>, skewness, kurtosis, crest heights (zero up-crossing waves).
 */
export function measure(w, T, { every = 6, stride = 6 } = {}) {
  const cells = probeCells(w, stride), P = cells.length, n = Math.floor(T / w.dt / every), rec = cells.map(() => new Float32Array(n)), ship = w.shipCells;
  let fx = 0, fz = 0, ett = 0, gg = 0, m2 = 0, m3 = 0, m4 = 0, m1 = 0, cnt = 0, brk = 0, maxEta = 0, maxSlope = 0; const t0 = performance.now(), r0 = w.diag.resets, g0 = w.diag.guard;
  for (let s = 0; s < n; s++) {
    for (let q = 0; q < every; q++) w.step(w.dt);
    for (let p = 0; p < P; p++) rec[p][s] = w.eta[cells[p]];
    for (let q = 0; q < ship.length; q++) { const c = ship[q], e = w.eta[c], a = w.ex[c], b = w.ez[c], et = w.etat[c]; fx -= et * a; fz -= et * b; ett += et * et; gg += a * a + b * b; m1 += e; m2 += e * e; m3 += e * e * e; m4 += e * e * e * e; if (e > maxEta) maxEta = e; const sl = a * a + b * b; if (sl > maxSlope) maxSlope = sl; if (w.brk[c] > 0.05) brk++; }
    cnt += ship.length;
  }
  const mean = m1 / cnt, varr = m2 / cnt - mean * mean, sig = Math.sqrt(varr), Hs = 4 * sig;
  const skew = (m3 / cnt - 3 * mean * m2 / cnt + 2 * mean ** 3) / sig ** 3, kurt = (m4 / cnt - 4 * mean * m3 / cnt + 6 * mean * mean * m2 / cnt - 3 * mean ** 4) / varr ** 2;
  // Welch spectrum: Hann segments of 51.2 s, half overlapping, all probes
  const fs = 1 / (w.dt * every), N = Math.min(n, Math.round(51.2 * fs)), nf = Math.floor(N * 1.0 / fs), S = new Float64Array(nf + 1), han = Float64Array.from({ length: N }, (_, i) => 0.5 - 0.5 * Math.cos(2 * Math.PI * i / N));
  const cosT = [], sinT = []; for (let f = 1; f <= nf; f++) { const c = new Float64Array(N), s = new Float64Array(N); for (let i = 0; i < N; i++) { c[i] = Math.cos(2 * Math.PI * f * i / N); s[i] = Math.sin(2 * Math.PI * f * i / N); } cosT.push(c); sinT.push(s); }
  for (let p = 0; p < P; p++) for (let o = 0; o + N <= n; o += N >> 1) for (let f = 1; f <= nf; f++) { let a = 0, b = 0; const c = cosT[f - 1], s = sinT[f - 1], r = rec[p]; for (let i = 0; i < N; i++) { const v = (r[o + i] - mean) * han[i]; a += v * c[i]; b += v * s[i]; } S[f] += a * a + b * b; }
  let nu = 0, de = 0, fpk = 0, sp = 0; for (let f = 1; f <= nf; f++) { const s4 = S[f] ** 4; nu += f * s4; de += s4; if (S[f] > sp) { sp = S[f]; fpk = f; } }
  const fp = nu / de * fs / N;
  // zero up-crossing waves: crest heights (parabolic maximum) of every probe record
  const crests = []; let ups = 0;
  for (let p = 0; p < P; p++) { const r = rec[p]; let mx = -1e9, im = 0, open = false; for (let i = 1; i < n; i++) { const a = r[i - 1] - mean, b = r[i] - mean; if (a <= 0 && b > 0) { ups++; if (open && mx > 0 && im > 0 && im < n - 1) { const u = r[im - 1], v = r[im], x = r[im + 1], d = u - 2 * v + x; crests.push(v - mean - (d < 0 ? (x - u) ** 2 / (8 * d) : 0)); } open = true; mx = -1e9; } if (open && b > mx) { mx = b; im = i; } } }
  crests.sort((a, b) => a - b); const quant = p => crests[Math.min(crests.length - 1, Math.floor((1 - p) * crests.length))];
  return {
    Hs, Tp: 1 / fp, TpRaw: N / fs / fpk, Tz: P * n / fs / Math.max(1, ups), skew, kurt, dir: Math.atan2(fz, fx) * 180 / Math.PI, progressive: Math.hypot(fx, fz) / Math.sqrt(ett * gg), rmsSlope: Math.sqrt(gg / cnt), maxEta, maxSlope: Math.sqrt(maxSlope),
    crests: crests.length, crest10: quant(0.1), crest01: quant(0.01), breakingFraction: brk / cnt, resets: w.diag.resets - r0, guard: w.diag.guard - g0, msPerStep: (performance.now() - t0) / (n * every), probes: P,
  };
}

/** peak period [s] of a sea with peak wavelength lambdaP on depth h */
export const peakPeriod = (lambdaP, h = 16) => 2 * Math.PI / omegaOfK(2 * Math.PI / lambdaP, h);

/** start preset `name` fully developed, let it settle, measure: the numbers the acceptance tests assert on */
export function presetRun(name, { seed = 1, settle = 30, T = 130, opts = {} } = {}) {
  const p = WEATHER[name], w = new Water({ seed, ...opts }); w.setSea(p, true);
  for (let s = 0; s < settle * 60; s++) w.step(1 / 60);
  const m = measure(w, T), kp = 2 * Math.PI / p.lambdaP;
  return { name, target: p, w, ...m, HsRatio: m.Hs / p.Hs, TpTarget: peakPeriod(p.lambdaP, w.h), TpRatio: m.Tp / peakPeriod(p.lambdaP, w.h), dirError: m.dir - p.windDir, kp, gain: w.sea.gain, windGrowth: w.windGrowth, kFilter: w.kFilter };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const r = presetRun(process.argv[2] || 'breeze', { T: +(process.argv[3] || 130), settle: +(process.argv[4] || 30), seed: +(process.argv[5] || 1) }); delete r.w; delete r.target;
  console.log(JSON.stringify(r, (k, v) => typeof v === 'number' ? +v.toPrecision(4) : v));
}
