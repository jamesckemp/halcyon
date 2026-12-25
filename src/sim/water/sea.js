// Sea-state forcing of a tank: wall zones that hold an exact windowed solution of the linear wave equations.
//
// The commanded sea is a linear irregular directional wave field, JONSWAP/TMA in frequency and cos-2s in direction,
// made of plane waves on a wavenumber lattice whose period (4 Lx by 4 Lz) is four times the tank: it never repeats
// inside the tank, and since every component has its own frequency it never repeats in time.
//
// A plane wave cannot exist next to a rigid wall. What can, for a component Z exp i(k.x - om t) with wavenumber
// kn along the inward normal of a wall (xi = distance from the wall), is
//       eta* = Re Z E f(xi),   psi* = Re -i (g/om) Z E f(xi),    f = cos(kn xi) + i chi(xi) sin(kn xi),
// E = the wave's phase factor on the wall. chi rises smoothly from 0 at the wall to 1 at xi = Lw: at the glass the
// motion is the standing wave a rigid wall demands (antinode, no normal slope), a width Lw away it is the commanded
// travelling wave, whether that wave leaves the wall (kn > 0: generation) or runs into it (kn < 0: absorption).
// (eta*, psi*) satisfies psi_t = -g eta exactly and eta_t = G psi + S with the volume source
//       S = -(g/om) D(xi) Re Z E,     D = G[chi sin(kn |xi|)] - (om^2/g) chi sin(kn xi),
// the commutator of the Dirichlet-Neumann operator G with the window: evaluated numerically per component
// (a 1-D cosine transform along the normal), it is concentrated where chi varies. That source alone sustains the
// commanded sea. On top of it the zone relaxes the elevation towards eta* at the rate sigma(xi) [1/s]: zero in
// the steady state, it damps whatever is not the commanded sea (start-up transients, ship waves, taps, sloshing)
// so that the walls reflect those only partially. A commanded reflection coefficient R of the side walls is
// honoured by adding the mirrored components (amplitude R) to the commanded sea.

import { omegaOfK, groupVelocity, tmaFactor, cos2s, rng } from './spectrum.js';
import { FFT1 } from './fft.js';

const D2R = Math.PI / 180;
const chi = t => t <= 0 ? 0 : t >= 1 ? 1 : t * t * t * (t * (t * 6 - 15) + 10);

/** D(xi_j), xi_j = (j + 1/2) d, of the windowed standing wave chi(xi/Lw) sin(kn xi) with tangential wavenumber kt */
function profiler(d, Lw, h, g, N = 512) {
  const f = new FFT1(2 * N), dat = f.d, pos = f.pos, u = new Float64Array(N), win = new Float64Array(N), cw = new Float64Array(N), sw = new Float64Array(N), q2 = new Float64Array(N), L = N * d;
  for (let j = 0; j < N; j++) { const xi = (j + 0.5) * d; win[j] = chi(xi / Lw) * chi((L - xi) / (8 * Lw)); cw[j] = Math.cos(Math.PI * j / (2 * N)); sw[j] = Math.sin(Math.PI * j / (2 * N)); q2[j] = (Math.PI * j / L) ** 2; }
  return (kn, kt, om, cgn, out, nS) => {
    for (let j = 0; j < N; j++) u[j] = win[j] * Math.sin(kn * (j + 0.5) * d);
    dat.fill(0); for (let j = 0; j < N; j++) { dat[pos[j]] = u[j]; dat[pos[2 * N - 1 - j]] = u[j]; }
    f.run();
    const half = N >> 1, o2 = om * om, kt2 = kt * kt;
    for (let q = 0; q < half; q++) u[q] = 0.5 * (cw[q] * dat[2 * q] - sw[q] * dat[2 * q + 1]); // cosine coefficients
    dat.fill(0);
    for (let q = 0; q < half; q++) { const K = Math.sqrt(kt2 + q2[q]), A = (q ? 2 : 1) * u[q] * (g * K * Math.tanh(K * h) - o2) / (g * N), p = pos[q]; dat[p] = A * cw[q]; dat[p + 1] = A * sw[q]; }
    f.run();
    // cut the weak tail of D off at the zone width and restore the far field: by line-source theory the zone radiates
    // the amplitude -(g/om) int D cos(kn xi) dxi / c_gn, which is exactly 1 for the complete profile
    let I = 0; for (let j = 0; j < nS; j++) { const xi = (j + 0.5) * d, v = dat[2 * j] * (1 - chi((xi / ((nS + 0.5) * d) - 0.7) / 0.3)); out[j] = v; I += v * Math.cos(kn * xi) * d; }
    const r = I !== 0 ? -cgn * om / (g * I) : 1, sc = r > 0.75 && r < 1.35 ? r : 1; for (let j = 0; j < nS; j++) out[j] *= sc;
  };
}

export class SeaDriver {
  /**
   * tank: HOSTank.  opts.walls: [{ axis: 'x' | 'z', hi: false | true, weight(s) }]  the walls that carry a zone
   * (hi = the wall at x1 / z1), weight = 0..1 along the wall (default: x0 and both z walls, weight 1).
   * opts.cellWeight(x, z): optional factor 0..1 on the forcing of a cell (0 = not driven).
   */
  constructor(tank, opts = {}) {
    const o = this.o = { seed: 1, nComp: 1500, kLo: 0.035, kHi: null, thetaMax: 85, ramp: 9, zone: 16, sigma: 0.45, reflect: 0.25, blendTime: 1.6, decayTime: 5, gamma: null, alphaMax: 0.035, gammaMax: 40, every: 2, ...opts };
    this.tank = tank; const { h, Lx, Lz, nx, nz, dx, dz, x0, z0 } = tank, rnd = rng(o.seed), g = tank.g;
    const kHi = this.kHi = o.kHi ?? 0.6 * tank.kc, dkx = this.dkx = 2 * Math.PI / (4 * Lx), dkz = this.dkz = 2 * Math.PI / (4 * Lz);
    // ---- components: lattice points with kx > 0, thinned towards high k (kept with probability p, energy weight 1/p),
    //      mirror pairs (m, +-n) are kept or dropped together
    const mMax = Math.floor(kHi / dkx), nMax = Math.floor(kHi / dkz), tMax = o.thetaMax * D2R, cand = [];
    for (let m = 1; m <= mMax; m++) for (let n = 0; n <= nMax; n++) { const k = Math.hypot(m * dkx, n * dkz); if (k < o.kLo || k > kHi || Math.atan2(n * dkz, m * dkx) > tMax) continue; cand.push([m, n, k, rnd()]); }
    // choose kFull so that the expected number of kept points is nComp
    let kFull = kHi; const count = kf => cand.reduce((s, c) => s + (c[1] ? 2 : 1) * Math.min(1, (kf / c[2]) ** 2), 0);
    if (count(kHi) > o.nComp) { let a = o.kLo, b = kHi; for (let i = 0; i < 40; i++) { kFull = 0.5 * (a + b); if (count(kFull) > o.nComp) b = kFull; else a = kFull; } }
    const list = []; for (const [m, n, k, u] of cand) { const p = Math.min(1, (kFull / k) ** 2); if (u < p) { list.push([m, n, k, p]); if (n) list.push([m, -n, k, p]); } }
    const Nc = this.Nc = list.length, A = () => new Float64Array(Nc);
    this.m = new Int32Array(Nc); this.k = A(); this.om = A(); this.cg = A(); this.th = A(); this.ckx = A(); this.ckz = A(); this.phi = A(); this.shape = A(); this.amp = A();
    this.eb = A(); this.ep = A(); this.cth = A(); this.sth = A(); this.partner = new Int32Array(Nc).fill(-1); this.zr = A(); this.zi = A(); this.br = A(); this.bi = A(); this.act = new Int32Array(Nc); this.nAct = 0;
    const key = new Map();
    list.forEach(([m, n, k, p], c) => {
      this.m[c] = m; this.k[c] = k; this.ckx[c] = m * dkx; this.ckz[c] = n * dkz; this.th[c] = Math.atan2(n * dkz, m * dkx); this.cth[c] = Math.cos(this.th[c]); this.sth[c] = Math.sin(this.th[c]);
      const om = this.om[c] = omegaOfK(k, h, g), cg = this.cg[c] = groupVelocity(k, h, g); this.phi[c] = 2 * Math.PI * rnd();
      // energy of the lattice cell: S(om) D(theta) (d om/dk) / k dkx dkz; JONSWAP's om^-5 and the TMA depth factor are static
      this.shape[c] = Math.pow(om, -5) * tmaFactor(om, h, g) * cg / k / p; key.set(m + ':' + n, c);
    });
    for (let c = 0; c < Nc; c++) { const n = Math.round(this.ckz[c] / dkz); if (n) this.partner[c] = key.get(this.m[c] + ':' + (-n)) ?? -1; }
    // ---- wall zones: grid lines parallel to a wall (columns for x walls, rows for z walls), their cells and tables
    const Lw = o.ramp, W = o.zone, sig = xi => xi < W ? o.sigma * (1 - xi / W) ** 2 : 0, one = () => 1;
    const walls = (o.walls || [{ axis: 'x', hi: false }, { axis: 'z', hi: false }, { axis: 'z', hi: true }]).map(w => ({ weight: one, ...w }));
    this.walls = walls; const rows = [], cols = [], cellOf = new Map(), cells = [];
    for (const w of walls) {
      const isX = w.axis === 'x', d = isX ? dx : dz, nL = isX ? nx : nz, nS = Math.min(Math.floor(W / d), nL >> 1); w.nS = nS; w.n = w.hi ? -1 : 1; w.at = isX ? (w.hi ? x0 + Lx : x0) : (w.hi ? z0 + Lz : z0);
      w.first = (isX ? cols : rows).length; for (let s = 0; s < nS; s++) (isX ? cols : rows).push({ idx: w.hi ? nL - 1 - s : s, xi: (s + 0.5) * d, wall: w });
    }
    const nR = rows.length, nC = cols.length;
    // a cell in the zone of a wall takes the value of its line; where the ramp of a wall of the other axis is near
    // (a corner) the line's wave must stand against that wall as well: f = (1+chi)/2 exp(i kn xi) + (1-chi)/2 exp(-i kn xi),
    // i.e. the line value blended with its mirror image in that wall, which the line transform (period 4 L) also holds
    const Nx4 = 4 * nx, Nz4 = 4 * nz, near = (axis, pos, s) => { let b = null; for (const w of walls) if (w.axis === axis) { const xi = w.n * (pos - w.at); if (xi < Lw && w.weight(s) > 0) b = { w, xi, wt: w.weight(s) }; } return b; };
    const cw = o.cellWeight, cell = (p, isRow, line, k, kMir, a, b, sg) => { if (cw) { const f = cw(x0 + (p % nx + 0.5) * dx, z0 + (Math.floor(p / nx) + 0.5) * dz); if (!(f > 1e-6)) return; a *= f; b *= f; sg *= f; } let q = cellOf.get(p); if (q === undefined) { q = cells.length; cellOf.set(p, q); cells.push([p, -1, -1, 0, 0, -1, -1, 0, 0, 0]); } const e = cells[q], o = isRow ? 1 : 5; e[o] = line + k; e[o + 1] = kMir < 0 ? -1 : line + kMir; e[o + 2] = a; e[o + 3] = b; e[9] += sg; };
    rows.forEach((l, r) => { for (let i = 0; i < nx; i++) { const x = x0 + (i + 0.5) * dx, wt = l.wall.weight(x); if (!(wt > 1e-6)) continue; const m = near('x', x, z0 + (l.idx + 0.5) * dz), bl = m ? 0.5 * (1 - chi(m.xi / Lw)) * m.wt : 0; cell(l.idx * nx + i, true, r * Nx4, i, m ? (m.w.hi ? 2 * nx - 1 - i : Nx4 - 1 - i) : -1, wt * (1 - bl), wt * bl, wt * sig(l.xi)); } });
    cols.forEach((l, c) => { for (let j = 0; j < nz; j++) { const z = z0 + (j + 0.5) * dz, wt = l.wall.weight(z); if (!(wt > 1e-6)) continue; const m = near('z', z, x0 + (l.idx + 0.5) * dx), bl = m ? 0.5 * (1 - chi(m.xi / Lw)) * m.wt : 0; cell(j * nx + l.idx, false, c * Nz4, j, m ? (m.w.hi ? 2 * nz - 1 - j : Nz4 - 1 - j) : -1, wt * (1 - bl), wt * bl, wt * sig(l.xi)); } });
    const nCell = this.nCell = cells.length, I = () => new Int32Array(nCell), Fc = () => new Float64Array(nCell); this.cell = I(); this.cR = I(); this.cRm = I(); this.cC = I(); this.cCm = I(); this.aR = Fc(); this.bR = Fc(); this.aC = Fc(); this.bC = Fc();
    tank.sink.fill(0); cells.forEach((e, q) => { this.cell[q] = e[0]; this.cR[q] = e[1]; this.cRm[q] = e[2]; this.aR[q] = e[3]; this.bR[q] = e[4]; this.cC[q] = e[5]; this.cCm[q] = e[6]; this.aC[q] = e[7]; this.bC[q] = e[8]; tank.sink[e[0]] = e[9]; }); tank.hasSink = nCell > 0 && o.sigma > 0;
    this.rows = rows; this.cols = cols;
    // per line and component: [sigma f - (g/om) D] exp(i k_n * wall position); the real part of the sum over the
    // components (times Z exp -i om t and the phase along the line) is  S + sigma eta*
    this.tRow = new Float64Array(2 * nR * Nc); this.tCol = new Float64Array(2 * nC * Nc);
    const nSx = Math.max(0, ...walls.filter(w => w.axis === 'x').map(w => w.nS)), nSz = Math.max(0, ...walls.filter(w => w.axis === 'z').map(w => w.nS));
    const profX = nSx ? profiler(dx, Lw, h, g) : null, profZ = nSz ? profiler(dz, Lw, h, g) : null, Dx = new Float64Array(nSx), Dz = new Float64Array(nSz);
    for (let c = 0; c < Nc; c++) {
      const kx = this.ckx[c], kz = this.ckz[c], akz = Math.abs(kz), om = this.om[c], gw = g / om, sgz = kz < 0 ? -1 : 1;
      if (profX) profX(kx, akz, om, this.cg[c] * kx / this.k[c], Dx, nSx); if (profZ && akz > 0) profZ(akz, kx, om, this.cg[c] * akz / this.k[c], Dz, nSz); else Dz.fill(0);
      cols.forEach((l, r) => { const n = l.wall.n, s = Math.round(l.xi / dx - 0.5), sg = sig(l.xi), fr = sg * Math.cos(kx * l.xi) - gw * n * Dx[s], fi = sg * n * chi(l.xi / Lw) * Math.sin(kx * l.xi), ph = kx * l.wall.at, cr = Math.cos(ph), ci = Math.sin(ph), p = 2 * (r * Nc + c); this.tCol[p] = fr * cr - fi * ci; this.tCol[p + 1] = fr * ci + fi * cr; });
      rows.forEach((l, r) => { const n = l.wall.n, s = Math.round(l.xi / dz - 0.5), sg = sig(l.xi), fr = sg * Math.cos(kz * l.xi) - gw * n * sgz * Dz[s], fi = sg * n * chi(l.xi / Lw) * Math.sin(kz * l.xi), ph = kz * l.wall.at, cr = Math.cos(ph), ci = Math.sin(ph), p = 2 * (r * Nc + c); this.tRow[p] = fr * cr - fi * ci; this.tRow[p + 1] = fr * ci + fi * cr; });
    }
    this.fx = new FFT1(4 * nx); this.fz = new FFT1(4 * nz);
    this.n_ = new Int32Array(Nc); for (let c = 0; c < Nc; c++) this.n_[c] = Math.round(this.ckz[c] / dkz);
    this.rowVal = new Float64Array(nR * Nx4); this.colVal = new Float64Array(nC * Nz4);
    this.s0 = new Float64Array(nCell); this.s1 = new Float64Array(nCell); this.t0 = 0; this.t1 = -1; this.fresh = true;
    this.gx = new Float64Array(2 * (mMax + 1)); this.gx2 = new Float64Array(2 * (mMax + 1)); this.gz = new Float64Array(2 * (2 * nMax + 1)); this.gz2 = new Float64Array(2 * (2 * nMax + 1)); this.mMax = mMax; this.nMax = nMax;
    // phases of the cell centres: x_i = x0 + (i + 1/2) dx  ->  exp(i kx (x0 + dx/2)) is folded into the row gather
    this.eX0r = A(); this.eX0i = A(); this.eZ0r = A(); this.eZ0i = A();
    for (let c = 0; c < Nc; c++) { let a = this.ckx[c] * (x0 + 0.5 * dx); this.eX0r[c] = Math.cos(a); this.eX0i[c] = Math.sin(a); a = this.ckz[c] * (z0 + 0.5 * dz); this.eZ0r[c] = Math.cos(a); this.eZ0i[c] = Math.sin(a); }
    // ---- sea-state parameters: current (smoothed), rates, target
    this.cur = { Hs: 0, lambdaP: 40, windDir: 0, spread: 5, windSpeed: 0, gamma: 3.3 }; this.rate = { Hs: 0, lambdaP: 0, windDir: 0, spread: 0, windSpeed: 0, gamma: 0 }; this.tgt = { ...this.cur }; this.tau = { ...this.cur };
    this.gain = 1; this.settled = true; this._amplitudes();
  }

  /** target sea state; instant = true skips the blending */
  set(p, instant = false) {
    const t = this.tgt;
    if (p.Hs !== undefined) t.Hs = Math.max(0, p.Hs); if (p.lambdaP !== undefined) t.lambdaP = Math.min(150, Math.max(6, p.lambdaP));
    if (p.windDir !== undefined) t.windDir = p.windDir; if (p.spread !== undefined) t.spread = Math.max(1, p.spread); if (p.windSpeed !== undefined) t.windSpeed = Math.max(0, p.windSpeed);
    t.gamma = p.gamma ?? this.o.gamma ?? defaultGamma(t, this.tank);
    // blending times: a rising sea takes over within blendTime (and then has to travel in from the windward wall);
    // when the wind drops the height falls with decayTime while wavelength, peakedness and spread follow twice as
    // slowly, so what is left for a while is the long swell of the old sea
    const falling = t.Hs < 0.8 * this.cur.Hs, b = this.o.blendTime, d = this.o.decayTime, tau = this.tau;
    for (const k in t) tau[k] = falling ? (k === 'Hs' ? d : k === 'windSpeed' || k === 'windDir' ? b : 2 * d) : b;
    if (instant) { for (const k in t) { this.cur[k] = t[k]; this.rate[k] = 0; } this._amplitudes(); this.fresh = true; }
    this.settled = false;
  }

  /** critically damped approach of every parameter to its target (value and rate continuous) */
  advance(dt) {
    if (this.settled) return false;
    const c = this.cur, r = this.rate, t = this.tgt, tau = this.tau; let moving = false;
    for (const k in t) {
      const w = 1 / tau[k], d = c[k] - t[k], a = -w * w * d - 2 * w * r[k]; r[k] += a * dt; c[k] += r[k] * dt;
      if (Math.abs(c[k] - t[k]) > 1e-3 * (0.01 + Math.abs(t[k])) || Math.abs(r[k]) > 1e-3 * w * (0.01 + Math.abs(t[k]))) moving = true; else { c[k] = t[k]; r[k] = 0; }
    }
    if (c.Hs < 0) c.Hs = 0; if (c.spread < 1) c.spread = 1; if (c.gamma < 1) c.gamma = 1;
    this.ampDirty = true; if (!moving) this.settled = true; return true;
  }

  _amplitudes() {
    const { Nc, om, th, k, amp, shape, partner, zr, zi, phi, ckz, act, eb, ep } = this, c = this.cur, T = this.tank, h = T.h, o = this.o;
    const op = omegaOfK(2 * Math.PI / c.lambdaP, h, T.g), t0 = c.windDir * D2R, s2 = 2 * c.spread, kf = T.kFilter, k0 = 0.6 * kf, k1 = 0.92 * kf; let mx = 0;
    // JONSWAP x TMA x cos^2s on the lattice cell, without the level alpha and the peak enhancement gamma^ep;
    // components the tank's filter would remove are not commanded
    for (let i = 0; i < Nc; i++) {
      const w = om[i], r = op / w, r2 = r * r, sg = w <= op ? 0.07 : 0.09, u = (w / op - 1) / sg, cs = Math.cos(0.5 * (th[i] - t0)), q = k[i] <= k0 ? 1 : k[i] >= k1 ? 0 : 1 - chi((k[i] - k0) / (k1 - k0));
      eb[i] = cs > 0 && q > 0 ? shape[i] * Math.exp(-1.25 * r2 * r2) * Math.pow(cs, s2) * q : 0; ep[i] = Math.exp(-0.5 * u * u);
    }
    const m0of = lg => { let s = 0; for (let i = 0; i < Nc; i++) if (eb[i] > 0) s += eb[i] * Math.exp(lg * ep[i]); return s; };
    // variance of a cell = alpha g^2 N(s) dkx dkz * eb gamma^ep  (N = normalisation of cos^2s). The level alpha that
    // gives the wanted Hs must not exceed the saturation level of the equilibrium range (Phillips): a sea that is
    // higher than that for its peak wavelength can only carry the excess in its peak, i.e. with a larger gamma
    const C = T.g * T.g * this.dkx * this.dkz * cos2s(0, c.spread), need = c.Hs * c.Hs / 16; let lg = Math.log(c.gamma), m0 = m0of(lg), alpha = m0 > 0 ? need / (C * m0) : 0;
    if (alpha > o.alphaMax) {
      let a = lg, b = Math.log(o.gammaMax); if (C * o.alphaMax * m0of(b) <= need) lg = b; else { for (let i = 0; i < 24; i++) { lg = 0.5 * (a + b); if (C * o.alphaMax * m0of(lg) > need) b = lg; else a = lg; } }
      m0 = m0of(lg); alpha = o.alphaMax;
    }
    this.alpha = alpha; this.gammaEff = Math.exp(lg); this.HsCommanded = 4 * Math.sqrt(alpha * C * m0);
    for (let i = 0; i < Nc; i++) { amp[i] = eb[i] > 0 ? Math.sqrt(2 * alpha * C * eb[i] * Math.exp(lg * ep[i])) : 0; if (amp[i] > mx) mx = amp[i]; }
    // complex amplitudes incl. the first reflection off the side wall the mirror partner runs into
    const R = this.o.reflect, zLo = T.z0, zHi = T.z0 + T.Lz; let n = 0;
    for (let i = 0; i < Nc; i++) {
      let re = amp[i] * Math.cos(phi[i]), im = amp[i] * Math.sin(phi[i]); const p = partner[i];
      if (R !== 0 && p >= 0) { const kz = ckz[p], a = phi[p] + 2 * kz * (kz > 0 ? zHi : zLo); re += R * amp[p] * Math.cos(a); im += R * amp[p] * Math.sin(a); }
      zr[i] = re; zi[i] = im; if (re * re + im * im > 1e-8 * mx * mx && mx > 0) act[n++] = i;
    }
    this.nAct = n; this.omegaP = op; this.kp = 2 * Math.PI / c.lambdaP; this.ampDirty = false;
  }

  /** zone forcing S + sigma eta* at time t into s (per zone cell) */
  _snapshot(t, s) {
    if (this.ampDirty) this._amplitudes();
    const { Nc, om, zr, zi, br, bi, act, nAct, m, n_, rows, cols, tRow, tCol, fx, fz, rowVal, colVal, eX0r, eX0i, eZ0r, eZ0i } = this, T = this.tank, nx = T.nx, nz = T.nz, G = this.gain;
    for (let l = 0; l < nAct; l++) { const c = act[l], a = om[c] * t, cs = Math.cos(a), sn = Math.sin(a); br[c] = G * (zr[c] * cs + zi[c] * sn); bi[c] = G * (zi[c] * cs - zr[c] * sn); } // Z e^{-i om t}
    // rows (side strips): F_z along x, two rows per FFT (real and imaginary slot)
    const Nx = fx.n, dX = fx.d, pX = fx.pos, gx = this.gx, gx2 = this.gx2, M1 = this.mMax + 1;
    for (let r = 0; r < rows.length; r += 2) {
      gx.fill(0); gx2.fill(0); const two = r + 1 < rows.length;
      for (let l = 0; l < nAct; l++) {
        const c = act[l]; let p = 2 * (r * Nc + c); const vr = br[c] * eX0r[c] - bi[c] * eX0i[c], vi = br[c] * eX0i[c] + bi[c] * eX0r[c], q = 2 * m[c];
        let tr = tRow[p], ti = tRow[p + 1]; gx[q] += vr * tr - vi * ti; gx[q + 1] += vr * ti + vi * tr;
        if (two) { p += 2 * Nc; tr = tRow[p]; ti = tRow[p + 1]; gx2[q] += vr * tr - vi * ti; gx2[q + 1] += vr * ti + vi * tr; }
      }
      dX.fill(0);
      for (let k = 1; k < M1; k++) { const ar = 0.5 * gx[2 * k], ai = 0.5 * gx[2 * k + 1], cr = 0.5 * gx2[2 * k], ci = 0.5 * gx2[2 * k + 1]; let p = pX[k]; dX[p] = ar - ci; dX[p + 1] = ai + cr; p = pX[Nx - k]; dX[p] = ar + ci; dX[p + 1] = cr - ai; }
      fx.run();
      for (let i = 0, o = r * Nx; i < Nx; i++) { rowVal[o + i] = dX[2 * i]; if (two) rowVal[o + Nx + i] = dX[2 * i + 1]; }
    }
    // columns (base strip): F_x along z
    const Nz = fz.n, dZ = fz.d, pZ = fz.pos, gz = this.gz, gz2 = this.gz2, nM = this.nMax;
    for (let r = 0; r < cols.length; r += 2) {
      gz.fill(0); gz2.fill(0); const two = r + 1 < cols.length;
      for (let l = 0; l < nAct; l++) {
        const c = act[l]; let p = 2 * (r * Nc + c); const vr = br[c] * eZ0r[c] - bi[c] * eZ0i[c], vi = br[c] * eZ0i[c] + bi[c] * eZ0r[c], q = 2 * (n_[c] + nM);
        let tr = tCol[p], ti = tCol[p + 1]; gz[q] += vr * tr - vi * ti; gz[q + 1] += vr * ti + vi * tr;
        if (two) { p += 2 * Nc; tr = tCol[p]; ti = tCol[p + 1]; gz2[q] += vr * tr - vi * ti; gz2[q + 1] += vr * ti + vi * tr; }
      }
      dZ.fill(0);
      for (let k = -nM; k <= nM; k++) { const q = 2 * (k + nM), ar = 0.5 * gz[q], ai = 0.5 * gz[q + 1], cr = 0.5 * gz2[q], ci = 0.5 * gz2[q + 1]; let p = pZ[(k + Nz) % Nz]; dZ[p] += ar - ci; dZ[p + 1] += ai + cr; p = pZ[(Nz - k) % Nz]; dZ[p] += ar + ci; dZ[p + 1] += cr - ai; }
      fz.run();
      for (let j = 0, o = r * Nz; j < Nz; j++) { colVal[o + j] = dZ[2 * j]; if (two) colVal[o + Nz + j] = dZ[2 * j + 1]; }
    }
    const { nCell, cR, cRm, cC, cCm, aR, bR, aC, bC } = this;
    for (let q = 0; q < nCell; q++) { let v = 0, a = cR[q]; if (a >= 0) { v += aR[q] * rowVal[a]; a = cRm[q]; if (a >= 0) v += bR[q] * rowVal[a]; } a = cC[q]; if (a >= 0) { v += aC[q] * colVal[a]; a = cCm[q]; if (a >= 0) v += bC[q] * colVal[a]; } s[q] = v; }
  }

  /** fill tank.src with the zone forcing at time t (snapshots every `every` steps, linear in between) */
  source(t) {
    const T = this.tank, src = T.src, { cell, nCell } = this, span = this.o.every * T.dt;
    if (!(this.cur.Hs > 0) && !(this.tgt.Hs > 0) && !this.fresh) { if (T.hasSrc) { for (let q = 0; q < nCell; q++) src[cell[q]] = 0; T.hasSrc = false; } return; }
    if (this.fresh || t < this.t0 - 1e-9 || t > this.t1 + span) { this.t0 = t; this._snapshot(t, this.s0); this.t1 = t + span; this._snapshot(this.t1, this.s1); this.fresh = false; }
    else if (t > this.t1 + 1e-9) { const s = this.s0; this.s0 = this.s1; this.s1 = s; this.t0 = this.t1; this.t1 = this.t0 + span; this._snapshot(this.t1, this.s1); }
    const f = (t - this.t0) / (this.t1 - this.t0), s0 = this.s0, s1 = this.s1;
    for (let q = 0; q < nCell; q++) src[cell[q]] = s0[q] + (s1[q] - s0[q]) * f;
    T.hasSrc = true;
  }

  /** the commanded (linear) sea on the tank grid at time t, with its standing form in the wall zones: elevation and surface potential */
  targetState(t, eta, psi) {
    if (this.ampDirty) this._amplitudes();
    const T = this.tank, { nx, nz, dx, dz, x0, z0 } = T, { act, nAct, zr, zi, om, ckx, ckz, rows, cols } = this, G = this.gain, Lw = this.o.ramp;
    const xr = new Float64Array(nx), xi_ = new Float64Array(nx), wr = new Float64Array(nz), wi = new Float64Array(nz); eta.fill(0); if (psi) psi.fill(0);
    for (let l = 0; l < nAct; l++) {
      const c = act[l], f = T.g / om[c], kx = ckx[c], kz = ckz[c];
      for (let i = 0; i < nx; i++) { const a = kx * (x0 + (i + 0.5) * dx) - om[c] * t; xr[i] = Math.cos(a); xi_[i] = Math.sin(a); }
      for (let j = 0; j < nz; j++) { const a = kz * (z0 + (j + 0.5) * dz); wr[j] = Math.cos(a); wi[j] = Math.sin(a); }
      for (const q of cols) { const a = kx * q.wall.at - om[c] * t, cr = Math.cos(a), ci = Math.sin(a), fr = Math.cos(kx * q.xi), fi = q.wall.n * chi(q.xi / Lw) * Math.sin(kx * q.xi); xr[q.idx] = cr * fr - ci * fi; xi_[q.idx] = cr * fi + ci * fr; }
      for (const q of rows) { const a = kz * q.wall.at, cr = Math.cos(a), ci = Math.sin(a), fr = Math.cos(kz * q.xi), fi = q.wall.n * chi(q.xi / Lw) * Math.sin(kz * q.xi); wr[q.idx] = cr * fr - ci * fi; wi[q.idx] = cr * fi + ci * fr; }
      for (let j = 0; j < nz; j++) {
        const o = j * nx, ar = G * (zr[c] * wr[j] - zi[c] * wi[j]), ai = G * (zr[c] * wi[j] + zi[c] * wr[j]);
        for (let i = 0; i < nx; i++) eta[o + i] += ar * xr[i] - ai * xi_[i];
        if (psi) for (let i = 0; i < nx; i++) psi[o + i] += f * (ar * xi_[i] + ai * xr[i]);
      }
    }
  }
  /** commanded elevation at a point */
  targetElevation(x, z, t) { if (this.ampDirty) this._amplitudes(); let e = 0; const { act, nAct, zr, zi, om, ckx, ckz } = this; for (let l = 0; l < nAct; l++) { const c = act[l], a = ckx[c] * x + ckz[c] * z - om[c] * t; e += zr[c] * Math.cos(a) - zi[c] * Math.sin(a); } return e * this.gain; }
}

/** peak enhancement from the wave age: young wind sea 3.3, swell (waves outrunning the wind) narrower */
export function defaultGamma(p, tank) {
  const k = 2 * Math.PI / p.lambdaP, c = omegaOfK(k, tank.h, tank.g) / k, age = c / Math.max(p.windSpeed, 0.1);
  return age < 0.8 ? 3.3 : age > 2 ? 7 : 3.3 + (7 - 3.3) * (age - 0.8) / 1.2;
}
