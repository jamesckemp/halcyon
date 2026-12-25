// Nonlinear potential-flow free surface in a rectangular tank with rigid vertical walls.
//
// Unknowns: surface elevation eta(x,z,t) and the velocity potential on the surface psi(x,z,t) = phi(x, eta, z, t)
// (Zakharov 1968; Craig & Sulem 1993). Horizontal coordinates x, z; y is up; still water y = 0; flat bottom y = -h.
//
//   eta_t = (1 + |grad eta|^2) W - grad psi . grad eta                                   + S
//   psi_t = -g eta - 1/2 |grad psi|^2 + 1/2 (1 + |grad eta|^2) W^2 + (sigma/rho) lap eta - p_a/rho - a.(x - xc) + D
//
// W = phi_y on the surface comes from the High-Order Spectral expansion of the Dirichlet-Neumann operator
// (West et al. 1987, Dommermuth & Yue 1987) to order M = 3 (or 2), with West's consistent truncation of the products,
// which makes the system the Hamilton equations of the Hamiltonian truncated at fourth (third) order.
// Basis: cosines in x and z (exact no-flux walls). Time: the linear part is integrated exactly (integrating factor),
// the rest with 3rd-order Adams-Bashforth (one evaluation per step) or classical RK4.
// See docs/PHYSICS-WATER.md for the equations, the references and the list of approximations.

import { Transforms, CC, SC, CS } from './fft.js';

const DEFAULTS = {
  nx: 192, nz: 96, x0: -68, x1: 88, z0: -33.2, z1: 33.2, depth: 16,
  g: 9.81, rho: 1025, sigma: 0.074,
  order: 3, dt: 1 / 60, integrator: 'ab3',
  limAcc0: 1.1, limAcc1: 1.8,              // [g] limiter ramp in the vertical acceleration of the surface
  limJet0: 4, limJet1: 6, limJetFloor: 0.05, // limiter ramp in W / sqrt(g sigma_eta); floor of sigma_eta [m]
  limEta0: 0.4, limEta1: 0.55,             // [depth] limiter ramp in |eta|: run-up no uniform-depth model can describe
  jetNu: 5, jetCq: 1.5,                                // [m/s] absorbing pressure of the limiter, p = rho jetNu lm W
  w3Floor: 0.5,                             // [m/s] see _rhs: bound of the third-order vertical velocity
  filterOrder: 12, filterRate: 6,          // exp(-rate*dt*(k/kc)^order) per step on both fields
  viscosity: 0,                            // uniform kinematic viscosity [m2/s]: exp(-2 nu k^2 dt), Dias et al. 2008
  breaking: true,
  // particle/front speed ratio B = u_n/c_n on the front face: onset and (once breaking) continuation. Barthelemy et
  // al. (2018) find B = 0.85 at the crest of a fully resolved wave; B of the resolved (M = 3, filtered) face at
  // slope > brkSlopeGate stays lower, and 0.5 is the value that puts the onset of breaking of a focusing group
  // between global steepness S = 0.25 (no breaking) and 0.30 (breaks at the focus), as measured by Rapp & Melville 1990
  brkBon: 0.5, brkBoff: 0.30,
  brkSlopeGate: 0.32, brkSlopeOff: 0.14, brkSlopeMax: 0.70, brkEtatMin: 0.25,
  limSlope0: 0.6, limSlope1: 1.0,          // slope limiter: grid-scale diffusion ramps in between these slopes
  brkAlpha: 0.0126,                        // nu = alpha c^3 / g  (= 2 x Tian et al. eddy viscosity, see doc)
  brkTauOn: 0.12, brkTauOff: 0.6, brkCsat: 8,
  layers: [-1.6, -3.6, -6.4, -11],         // levels of the sub-surface velocity / pressure fields
  layersPerStep: 1,
};

export class HOSTank {
  constructor(opts = {}) {
    const o = this.o = { ...DEFAULTS, ...opts };
    const nx = this.nx = o.nx, nz = this.nz = o.nz, n = this.n = nx * nz;
    this.x0 = o.x0; this.z0 = o.z0; this.Lx = o.x1 - o.x0; this.Lz = o.z1 - o.z0; this.dx = this.Lx / nx; this.dz = this.Lz / nz;
    this.h = o.depth; this.g = o.g; this.rho = o.rho; this.sigma = o.sigma; this.order = o.order; this.dt = o.dt;
    if (o.order !== 2 && o.order !== 3) throw new Error('order must be 2 or 3');
    const T = this.T = new Transforms(nx, nz), Mx = this.Mx = T.Mx, Mz = this.Mz = T.Mz, M = this.M = Mx * Mz;
    const F = () => new Float64Array(n), Sp = () => new Float64Array(M);

    // ---- wavenumbers, linear operator, dealiasing mask
    this.kx = new Float64Array(Mx); this.kz = new Float64Array(Mz);
    for (let m = 0; m < Mx; m++) this.kx[m] = Math.PI * m / this.Lx;
    for (let j = 0; j < Mz; j++) this.kz[j] = Math.PI * j / this.Lz;
    this.kc = Math.min(Math.PI * (Mx - 0.5) / this.Lx, Math.PI * (Mz - 0.5) / this.Lz); // circular cut-off
    this.lambdaCut = 2 * Math.PI / this.kc;
    this.K = Sp(); this.G0 = Sp(); this.K2 = Sp(); this.K2G0 = Sp(); this.NKX = Sp(); this.NKZ = Sp(); this.om = Sp(); this.geff = Sp(); this.mask = new Uint8Array(M); this.wgt = Sp();
    for (let j = 0, q = 0; j < Mz; j++) for (let m = 0; m < Mx; m++, q++) {
      const k = Math.hypot(this.kx[m], this.kz[j]); this.K[q] = k; this.mask[q] = k <= this.kc ? 1 : 0;
      const th = Math.tanh(k * this.h); this.G0[q] = k * th; this.K2[q] = k * k; this.K2G0[q] = k * k * k * th; this.NKX[q] = -this.kx[m]; this.NKZ[q] = -this.kz[j];
      this.geff[q] = this.g + this.sigma * k * k / this.rho; this.om[q] = Math.sqrt(this.geff[q] * k * th);
      this.wgt[q] = (m ? 0.5 : 1) * (j ? 0.5 : 1); // integral of cos^2 cos^2 over the tank / (Lx Lz)
    }
    this._tables(this.dt);

    // ---- state (band spectra) and Adams-Bashforth history
    this.eH = Sp(); this.pH = Sp(); this.NeH = Sp(); this.NpH = Sp(); this.H1e = Sp(); this.H1p = Sp(); this.H2e = Sp(); this.H2p = Sp();
    this.f2H = Sp(); this.f3H = Sp(); this.sH = Sp(); this.phiH = Sp(); this.phiHprev = Sp(); this.phiT = Sp();
    this.nHist = 0; this.dirty = true; this.t = 0; this.steps = 0; this.acc = 0;

    // ---- physical fields (cell centres, index j*nx + i)
    this.eta = F(); this.psi = F(); this.ex = F(); this.ez = F(); this.px = F(); this.pz = F();
    this.w1 = F(); this.zz1 = F(); this.zzz1 = F(); this.f2z = F(); this.f2zz = F(); this.f3z = F(); this.ta = F(); this.tb = F();
    this.W = F(); this.us = F(); this.uz = F(); this.etat = F();
    this.src = F(); this.hasSrc = false;          // volume source in the eta equation [m/s] (wavemaker)
    this.sigmaEta = 0; this.Wp = F(); this._wpValid = false; this.lm = F(); this.lmT = F(); // limiter state (smoothed / raw)
    this.sink = F(); this.hasSink = false;        // relaxation rate of eta [1/s]: eta_t = ... - sink*eta (+ src holds sink*target)
    this.damp = F(); this.hasDamp = false;        // absorbing pressure p = rho*damp*W [m/s]
    this.pa = new Float32Array(n);                // user surface pressure [Pa], persistent, caller may write
    this.paTot = new Float32Array(n); this.hasPa = false; this._pFns = []; this._pGrids = [];
    this.brk = F(); this.brkPrev = F(); this.cb = F(); this.nu = F(); this.lim = F(); this.crit = new Uint8Array(n); this.brkActive = false; this.nBreaking = 0;
    this.wind = 0; this.windX = 1; this.windZ = 0;       // wind pressure p/rho = wind * d eta/d s along (windX, windZ) [m2/s2]
    this.etaC = F(); this.etaCap = o.etaCap ?? Infinity;
    this.modeDrag = null; this.modeDragAmp = 1;          // optional {idx, rate}: d psi_q/dt -= amp * rate * psi_q
    this.gain = null;                                    // optional per-mode growth/decay rate [1/s]
    this.ax = 0; this.az = 0;
    // cosine coefficients of (x - xc) and (z - zc): the potential of a uniform horizontal acceleration
    this.XH = new Float64Array(Mx); this.ZH = new Float64Array(Mz);
    for (let m = 1; m < Mx; m += 2) this.XH[m] = this.mask[m] ? -4 * this.Lx / (Math.PI * Math.PI * m * m) : 0;
    for (let j = 1; j < Mz; j += 2) this.ZH[j] = this.mask[j * Mx] ? -4 * this.Lz / (Math.PI * Math.PI * j * j) : 0;
    this.diag = { Efilter: 0, Ebreak: 0, guard: 0 };

    // ---- sub-surface layers on a half-resolution grid
    this.layerY = Float64Array.from(o.layers || []);
    if (this.layerY.length) {
      const lx = this.lnx = nx >> 1, lz = this.lnz = nz >> 1, ln = lx * lz;
      this.LT = new Transforms(lx, lz, Mx, Mz);
      this.layerData = []; this.layerTime = new Float64Array(this.layerY.length); this.layerCur = 0;
      this.lC = []; this.lS = [];
      for (const y of this.layerY) {
        this.layerData.push(new Float32Array(ln * 4)); // ux, uy, uz, p_dyn
        const C = Sp(), S = Sp();
        for (let q = 0; q < M; q++) {
          if (!this.mask[q]) continue; const k = this.K[q], a = k * (y + this.h), b = k * this.h;
          // cosh(k(y+h))/cosh(kh), k sinh(k(y+h))/cosh(kh), written without overflow
          const e1 = Math.exp(k * y), e2 = Math.exp(-2 * a), e3 = Math.exp(-2 * b);
          C[q] = e1 * (1 + e2) / (1 + e3); S[q] = k * e1 * (1 - e2) / (1 + e3);
        }
        this.lC.push(C); this.lS.push(S);
      }
      this.la = new Float64Array(ln); this.lb = new Float64Array(ln); this.lc = new Float64Array(ln); this.ld = new Float64Array(ln);
      this.lsA = Sp(); this.lsB = Sp();
    }
  }

  // ------------------------------------------------------------------ tables
  _tables(dt) {
    const M = this.M, o = this.o;
    const mk = (d) => { const C = new Float64Array(M), S1 = new Float64Array(M), S2 = new Float64Array(M); for (let q = 0; q < M; q++) { const w = this.om[q]; if (w > 0) { const s = Math.sin(w * d); C[q] = Math.cos(w * d); S1[q] = s * this.G0[q] / w; S2[q] = s * this.geff[q] / w; } else { C[q] = 1; S1[q] = 0; S2[q] = this.geff[q] * d; } } return [C, S1, S2]; };
    [this.ifC, this.ifS1, this.ifS2] = mk(dt); [this.hfC, this.hfS1, this.hfS2] = mk(dt / 2);
    this.filt = new Float64Array(M); this.kFilter = 0; this.setFilterCutoff(o.kFilter ?? this.kc);
  }

  // ------------------------------------------------------------------ right-hand side
  /**
   * Nonlinear + forcing terms at the state (eH, pH) -> (NeH, NpH), and all surface fields of that state.
   * full = true also advances the breaking model and the bookkeeping that must happen once per step.
   */
  _rhs(eH, pH, NeH, NpH, full) {
    const T = this.T, n = this.n, o = this.o, M3 = this.order === 3;
    const { eta, psi, ex, ez, px, pz, w1, zz1, zzz1, f2z, f2zz, f3z, ta, tb, W, us, uz, etat, src, sink, damp, crit, cb } = this;
    T.inversePair(eH, null, CC, eta, pH, null, CC, psi);
    T.inversePair(eH, this.NKX, SC, ex, eH, this.NKZ, CS, ez);
    T.inversePair(pH, this.NKX, SC, px, pH, this.NKZ, CS, pz);
    T.inversePair(pH, this.G0, CC, w1, pH, this.K2, CC, zz1);
    // The expansion of the Dirichlet-Neumann operator about y = 0 is evaluated with the elevation limited to
    // +-etaCap (smooth knee from 0.8 etaCap): beyond k_filter |eta| ~ 4 the series stops converging, and a crest
    // that high is then treated as one of height etaCap. Infinity (bare tank) switches this off.
    const ec = this.etaC, cap = this.etaCap;
    if (cap < Infinity) { const c0 = 0.8 * cap, c1 = 0.2 * cap, ic = 1 / c1; for (let i = 0; i < n; i++) { const e = eta[i]; ec[i] = e > c0 ? c0 + c1 * Math.tanh((e - c0) * ic) : e < -c0 ? -c0 - c1 * Math.tanh((-e - c0) * ic) : e; } }
    else ec.set(eta);
    // phi2 = -eta W1
    for (let i = 0; i < n; i++) ta[i] = -ec[i] * w1[i];
    T.forwardPair(ta, this.f2H, null, null, this.mask);
    T.inversePair(this.f2H, this.G0, CC, f2z, this.f2H, this.K2, CC, f2zz);
    if (M3) {
      for (let i = 0; i < n; i++) { const e = ec[i]; ta[i] = -e * (f2z[i] + 0.5 * e * zz1[i]); }
      T.forwardPair(ta, this.f3H, null, null, this.mask);
      T.inversePair(this.f3H, this.G0, CC, f3z, pH, this.K2G0, CC, zzz1);
    }
    // ---- assemble
    const brkOn = o.breaking, hasD = this.hasDamp, hasS = this.hasSrc, hasK = this.hasSink, hasP = this.hasPa, pat = this.paTot, iRho = 1 / this.rho;
    const Bon = o.brkBon, Boff = o.brkBoff, sg2 = o.brkSlopeGate ** 2, so2 = o.brkSlopeOff ** 2, sm2 = o.brkSlopeMax ** 2, etMin = o.brkEtatMin;
    const l02 = o.limSlope0 ** 2, l12 = o.limSlope1 ** 2, il = 1 / (l12 - l02), lim = this.lim;
    let any = 0, guard = 0, eJet = 0, e2 = 0; const sg = Math.max(this.sigmaEta, o.limJetFloor), j0 = o.limJet0 ** 2 * this.g * sg, j1 = o.limJet1 ** 2 * this.g * sg, ij = 1 / (j1 - j0), lm = this.lm, jetNu = o.jetNu, jetCq = o.jetCq, Wp = this.Wp, accOn = this._wpValid, idt = 1 / this.dt, a0 = o.limAcc0 * this.g, a1 = o.limAcc1 * this.g, ia = 1 / (a1 - a0), r0 = o.limEta0 * this.h, r1 = o.limEta1 * this.h, ir = 1 / (r1 - r0), brkA = this.brkActive, brk = this.brk, w3Floor = o.w3Floor, wnd = this.wind, wx = this.windX, wz = this.windZ;
    for (let i = 0; i < n; i++) {
      const e = eta[i], q = ec[i], a = ex[i], b = ez[i], c = px[i], d = pz[i], v1 = w1[i];
      const w2 = f2z[i] + q * zz1[i], sl2 = a * a + b * b, gp = c * a + d * b;
      let ne, np, Wf;
      if (M3) {
        let w3 = f3z[i] + q * (f2zz[i] + 0.5 * q * zzz1[i]);
        // where the expansion of the Dirichlet-Neumann operator stops converging (third order larger than the two
        // lower ones together: a face about to overturn) the third order is cut back to that size
        const wl = Math.abs(v1) + Math.abs(w2) + w3Floor; if (w3 > wl) { w3 = wl; guard = 1; } else if (w3 < -wl) { w3 = -wl; guard = 1; }
        Wf = v1 + w2 + w3; ne = w2 + w3 + sl2 * v1 - gp; np = -0.5 * (c * c + d * d) + v1 * (0.5 * v1 + w2);
      }
      else { Wf = v1 + w2; ne = w2 - gp; np = -0.5 * (c * c + d * d) + 0.5 * v1 * v1; }
      const et = v1 + ne;
      W[i] = Wf; etat[i] = et; e2 += e * e; us[i] = c - Wf * a; uz[i] = d - Wf * b;
      if (hasD) np -= damp[i] * Wf;
      const lmi = brkA ? lm[i] : 0;
      if (lmi > 0) { const nj = (jetNu + jetCq * (Wf < 0 ? -Wf : Wf)) * lmi; np -= nj * Wf; if (full) eJet += nj * Wf * Wf; } // limiter, pressure part: p = rho (nu_j + c_q |W|) W
      if (hasP) np -= pat[i] * iRho;
      if (wnd !== 0) np -= wnd * (wx * a + wz * b);
      // wall-zone forcing; it yields where the surface breaks or is about to (slope between limSlope0 and limSlope1)
      if (hasS || hasK) { let y = sl2 <= l02 ? 1 : sl2 >= l12 ? 0 : 1 - (sl2 - l02) * il; if (brkA) y = Math.min(y, 1 - lmi) * (1 - brk[i]); if (hasS) ne += y * src[i]; if (hasK) ne -= y * sink[i] * e; }
      // ceiling of the model: the surface does not rise (or fall) beyond limEta1 * depth; what a jet would throw
      // higher comes back through the mean level (NeH[0] = 0 below), i.e. spread over the whole surface
      if ((e > r0 && ne + v1 > 0) || (e < -r0 && ne + v1 < 0)) { const ae = e < 0 ? -e : e, f = ae >= r1 ? 0 : 1 - (ae - r0) * ir; ne = f * (ne + v1) - v1; }
      ta[i] = ne; tb[i] = np;
      if (brkOn && full) {
        // A = -u_s.grad(eta) = |grad eta| u_n ; front speed c_n = eta_t/|grad eta| ; B = u_n/c_n = A/eta_t
        let cr = 0;
        if (et > etMin) {
          const A = Wf * sl2 - gp;
          if ((sl2 > sg2 && A > Bon * et) || sl2 > sm2) cr = 2; else if (sl2 > so2 && A > Boff * et) cr = 1;
          if (cr) { any = 1; cb[i] = et / Math.sqrt(sl2); }
        }
        // limiter: slope beyond limSlope0; a surface accelerating vertically faster than gravity allows (|dW/dt|
        // beyond limAcc0 g); or a vertical jet (flip-through at a wall, collapsing cavity): the surface moves
        // faster than the steepest standing wave of this sea could, W^2 > limJet0^2 g sigma
        let l = sl2 > l02 ? (sl2 >= l12 ? 1 : (sl2 - l02) * il) : 0;
        if (accOn) { const ac = Math.abs(Wf - Wp[i]) * idt; if (ac > a0) { const q = ac >= a1 ? 1 : (ac - a0) * ia; if (q > l) l = q; } }
        const w2j = Wf * Wf; if (w2j > j0) { const q = w2j >= j1 ? 1 : (w2j - j0) * ij; if (q > l) l = q; }
        if (e > r0 || e < -r0) { const ae = e < 0 ? -e : e, q = ae >= r1 ? 1 : (ae - r0) * ir; if (q > l) l = q; } // run-up beyond the validity of the model
        if (l > 0) { any = 1; cr |= 4; lim[i] = l; }
        crit[i] = cr; Wp[i] = Wf;
      }
    }
    if (guard && full) this.diag.guard++;
    if (full) this.sigmaEta = Math.sqrt(e2 / n);
    if (eJet > 0) this.diag.Ebreak += this.rho * eJet * this.dx * this.dz * this.dt;
    if (brkOn && full) this._wpValid = true;
    if (brkOn) { if (full) this._breakingUpdate(any); if (this.brkActive) this._breakingTerms(ta, tb, full); }
    T.forwardPair(ta, NeH, tb, NpH, this.mask);
    NeH[0] = 0; NpH[0] = 0; // mean level is an invariant (mass); the mean of psi is a gauge
    if (this.gain && this.gainAmp !== 0) { const gn = this.gain, ga = this.gainAmp; for (let q = 0; q < this.M; q++) { const r = gn[q]; if (r !== 0) { NeH[q] += ga * r * eH[q]; NpH[q] += ga * r * pH[q]; } } }
    if (this.modeDrag) { const { idx, rate } = this.modeDrag, f = this.modeDragAmp; for (let i = 0; i < idx.length; i++) NpH[idx[i]] -= f * rate[i] * pH[idx[i]]; } // friction on chosen (seiche) modes
    if (this.ax !== 0) { const Mx = this.Mx, XH = this.XH, a = this.ax; for (let m = 1; m < Mx; m += 2) NpH[m] -= a * XH[m]; }
    if (this.az !== 0) { const Mx = this.Mx, Mz = this.Mz, ZH = this.ZH, a = this.az; for (let j = 1; j < Mz; j += 2) NpH[j * Mx] -= a * ZH[j]; }
    if (full) { const ph = this.phiH, f2 = this.f2H, f3 = this.f3H; if (M3) for (let q = 0; q < this.M; q++) ph[q] = pH[q] + f2[q] + f3[q]; else for (let q = 0; q < this.M; q++) ph[q] = pH[q] + f2[q]; }
  }

  /** breaking state: hysteresis follows the moving front; eddy viscosity from the front speed */
  /**
   * cut-off wavenumber of the smoothing filter exp(-rate dt (k/kf)^order), kf <= kc. The expansion of the
   * Dirichlet-Neumann operator about y = 0 only converges while kf * max|eta| stays moderate, so a very high sea
   * has to be run with a lower kf (the sea driver does that).
   */
  setFilterCutoff(kf) {
    kf = Math.min(this.kc, Math.max(kf, 4 * Math.PI / Math.max(this.Lx, this.Lz))); if (Math.abs(kf - this.kFilter) < 1e-3 * this.kc) return;
    const o = this.o, dt = this.dt, K = this.K, K2 = this.K2, mask = this.mask, filt = this.filt; this.kFilter = kf;
    for (let q = 0; q < this.M; q++) filt[q] = mask[q] ? Math.exp(-dt * (o.filterRate * Math.pow(K[q] / kf, o.filterOrder) + 2 * o.viscosity * K2[q])) : 0;
  }
  /** uniform kinematic viscosity [m2/s] of the linear step: every mode decays as exp(-2 nu k^2 t) */
  setViscosity(nu) { this.o.viscosity = nu; const kf = this.kFilter; this.kFilter = -1; this.setFilterCutoff(kf); }
  _breakingUpdate(any) {
    const { n, nx, nz, crit, cb, nu, o, lim, lm, lmT } = this, kL = Math.exp(-this.dt / 0.25); let b = this.brk, bp = this.brkPrev;
    if (!any && !this.brkActive) return;
    this.brk = bp; this.brkPrev = b; const tmp = b; b = bp; bp = tmp; // b: new, bp: previous
    const dt = this.dt, kOn = 1 - Math.exp(-dt / o.brkTauOn), kOff = Math.exp(-dt / o.brkTauOff), aG = o.brkAlpha / this.g;
    const dmin = Math.min(this.dx, this.dz), nuMax = 0.09 * dmin * dmin / dt, cMax = 1.3 * Math.sqrt(this.g * this.h);
    let live = 0, count = 0;
    for (let j = 0, i = 0; j < nz; j++) {
      const jm = j > 0 ? -nx : 0, jp = j < nz - 1 ? nx : 0;
      for (let q = 0; q < nx; q++, i++) {
        const cf = crit[i], cr = cf & 3; let v = bp[i], on = cr === 2;
        if (cr === 1) {
          const im = q > 0 ? -1 : 0, ip = q < nx - 1 ? 1 : 0;
          const m = Math.max(v, bp[i + im], bp[i + ip], bp[i + jm], bp[i + jp], bp[i + jm + im], bp[i + jm + ip], bp[i + jp + im], bp[i + jp + ip]);
          on = m > 0.25;
        }
        if (on) { v += (1 - v) * kOn; count++; } else { v *= kOff; if (v < 1e-3) v = 0; }
        b[i] = v;
        let nv = 0;
        if (v > 0) { live = 1; let c = cb[i]; if (c > cMax) c = cb[i] = cMax; nv = aG * v * c * c * c; } else cb[i] = 0;
        // limiter state: instant attack, 0.25 s release
        let lv = lmT[i] * kL; if (cf & 4 && lim[i] > lv) lv = lim[i]; if (lv < 1e-3) lv = 0; else live = 1; lmT[i] = lv;
        nu[i] = nv;
      }
    }
    // ... spread to the neighbours (no grid-scale pattern in the dissipation), then added to the eddy viscosity
    if (live) for (let j = 0, i = 0; j < nz; j++) {
      const jm = j > 0 ? -nx : 0, jp = j < nz - 1 ? nx : 0;
      for (let q = 0; q < nx; q++, i++) {
        const c0 = lmT[i], av = 0.25 * (lmT[i + (q > 0 ? -1 : 0)] + lmT[i + (q < nx - 1 ? 1 : 0)] + lmT[i + jm] + lmT[i + jp]), l = c0 > av ? c0 : av; lm[i] = l;
        const nv = nu[i] + nuMax * l * l * (3 - 2 * l); nu[i] = nv < nuMax ? nv : nuMax;
      }
    } else if (this.brkActive) lm.fill(0);
    this.brkActive = live === 1; this.nBreaking = count;
  }

  /** flux-form eddy diffusion of eta and psi: exactly conservative on the cell-centred grid, zero flux through the walls */
  _breakingTerms(ne, np, book) {
    const { nx, nz, nu, eta, psi, etat } = this, rx = 0.5 / (this.dx * this.dx), rz = 0.5 / (this.dz * this.dz), g = this.g; let dE = 0;
    for (let j = 0; j < nz; j++) {
      const o = j * nx, up = j < nz - 1, dn = j > 0;
      for (let q = 0; q < nx; q++) {
        const i = o + q, v = nu[i];
        // faces: +x and +z of this cell (each interior face is visited once)
        if (q < nx - 1) { const w = (v + nu[i + 1]); if (w > 0) { const f = w * rx, fe = f * (eta[i + 1] - eta[i]), fp = f * (psi[i + 1] - psi[i]); ne[i] += fe; ne[i + 1] -= fe; np[i] += fp; np[i + 1] -= fp; dE += g * fe * (eta[i + 1] - eta[i]) + fp * (etat[i + 1] - etat[i]); } }
        if (up) { const w = (v + nu[i + nx]); if (w > 0) { const f = w * rz, fe = f * (eta[i + nx] - eta[i]), fp = f * (psi[i + nx] - psi[i]); ne[i] += fe; ne[i + nx] -= fe; np[i] += fp; np[i + nx] -= fp; dE += g * fe * (eta[i + nx] - eta[i]) + fp * (etat[i + nx] - etat[i]); } }
      }
    }
    // energy taken out: -dH = rho * sum( g d(eta)^2 + d(psi) d(eta_t) ) * face coefficient (to leading order in the slope)
    if (book) this.diag.Ebreak += this.rho * dE * this.dx * this.dz * this.dt;
  }

  // ------------------------------------------------------------------ time stepping
  /** advance by dt seconds of simulated time in fixed internal steps (at most maxSub per call) */
  step(dt = this.dt, maxSub = 8) {
    this.acc += dt; let k = Math.floor(this.acc / this.dt + 1e-6); this.acc -= k * this.dt;
    if (k > maxSub) { k = maxSub; this.acc = 0; } if (this.acc < 0) this.acc = 0;
    for (let i = 0; i < k; i++) this._step();
    return k;
  }

  _forcing(/* t */) {}      // hook: sea driver fills this.src etc. for time t
  _prePressure() {
    const fns = this._pFns, grids = this._pGrids;
    if (!fns.length && !grids.length) { this.paTot = this.pa; let any = this._paUser; this.hasPa = !!any; return; }
    if (this.paTot === this.pa) this.paTot = new Float32Array(this.n);
    const p = this.paTot; p.set(this.pa);
    for (const g of grids) { const a = g.grid; for (let i = 0; i < this.n; i++) p[i] += a[i]; }
    for (const f of fns) {
      const i0 = Math.max(0, Math.floor((f.x0 - this.x0) / this.dx)), i1 = Math.min(this.nx - 1, Math.ceil((f.x1 - this.x0) / this.dx));
      const j0 = Math.max(0, Math.floor((f.z0 - this.z0) / this.dz)), j1 = Math.min(this.nz - 1, Math.ceil((f.z1 - this.z0) / this.dz));
      for (let j = j0; j <= j1; j++) { const z = this.z0 + (j + 0.5) * this.dz; for (let i = i0; i <= i1; i++) p[j * this.nx + i] += f.fn(this.x0 + (i + 0.5) * this.dx, z, this.t); }
    }
    this.hasPa = true;
  }

  _evaluate() { // fields and tendencies of the current state at the current time
    this._forcing(this.t); this._prePressure();
    this._rhs(this.eH, this.pH, this.NeH, this.NpH, true);
    this.dirty = false;
  }

  _step() {
    if (this.dirty) { this._evaluate(); this.phiHprev.set(this.phiH); }
    const { M, dt, eH, pH, NeH, NpH, H1e, H1p, H2e, H2p, ifC: C, ifS1: S1, ifS2: S2, filt } = this;
    if (this.o.integrator === 'rk4') this._rk4();
    else {
      let c0, c1, c2;
      if (this.nHist === 0) { c0 = dt; c1 = 0; c2 = 0; } else if (this.nHist === 1) { c0 = 1.5 * dt; c1 = -0.5 * dt; c2 = 0; } else { c0 = dt * 23 / 12; c1 = -dt * 16 / 12; c2 = dt * 5 / 12; }
      let dE = 0; const wgt = this.wgt, G0 = this.G0, ge = this.geff;
      for (let q = 0; q < M; q++) {
        const ne = NeH[q], np = NpH[q], h1e = H1e[q], h1p = H1p[q];
        const ae = eH[q] + c0 * ne + c1 * h1e + c2 * H2e[q], ap = pH[q] + c0 * np + c1 * h1p + c2 * H2p[q];
        const c = C[q], s1 = S1[q], s2 = S2[q], f = filt[q];
        const re = ae * c + ap * s1, rp = ap * c - ae * s2;
        if (f < 1) dE += (1 - f * f) * wgt[q] * (ge[q] * re * re + G0[q] * rp * rp);
        eH[q] = f * re; pH[q] = f * rp;
        H2e[q] = h1e * c + h1p * s1; H2p[q] = h1p * c - h1e * s2;
        H1e[q] = ne * c + np * s1; H1p[q] = np * c - ne * s2;
      }
      this.diag.Efilter += 0.5 * this.rho * this.Lx * this.Lz * dE;
      if (this.nHist < 2) this.nHist++;
    }
    this.t += dt; this.steps++;
    this.phiHprev.set(this.phiH);
    this._evaluate();
    { const a = this.phiT, b = this.phiH, c = this.phiHprev, r = 1 / dt; for (let q = 0; q < M; q++) a[q] = (b[q] - c[q]) * r; }
    this._layers();
  }

  _rk4() {
    const { M, dt, eH, pH, ifC: C, ifS1: S1, ifS2: S2, hfC: hC, hfS1: hS1, hfS2: hS2, filt } = this;
    const W = this._rk || (this._rk = Array.from({ length: 12 }, () => new Float64Array(M)));
    const [ae, ap, be, bp, ce, cp, de, dp, ue, up, ve, vp] = W, t0 = this.t;
    ae.set(this.NeH); ap.set(this.NpH);
    // u2 = E_half (u + a dt/2)
    for (let q = 0; q < M; q++) { const e = eH[q] + 0.5 * dt * ae[q], p = pH[q] + 0.5 * dt * ap[q]; ue[q] = e * hC[q] + p * hS1[q]; up[q] = p * hC[q] - e * hS2[q]; }
    this._forcing(t0 + dt / 2); this._rhs(ue, up, be, bp, false);
    // u3 = E_half u + b dt/2
    for (let q = 0; q < M; q++) { const e = eH[q], p = pH[q]; ve[q] = e * hC[q] + p * hS1[q]; vp[q] = p * hC[q] - e * hS2[q]; ue[q] = ve[q] + 0.5 * dt * be[q]; up[q] = vp[q] + 0.5 * dt * bp[q]; }
    this._rhs(ue, up, ce, cp, false);
    // u4 = E u + E_half c dt
    for (let q = 0; q < M; q++) { const e = ve[q] + dt * ce[q], p = vp[q] + dt * cp[q]; ue[q] = e * hC[q] + p * hS1[q]; up[q] = p * hC[q] - e * hS2[q]; }
    this._forcing(t0 + dt); this._rhs(ue, up, de, dp, false);
    for (let q = 0; q < M; q++) {
      const e0 = eH[q] + dt * ae[q] / 6, p0 = pH[q] + dt * ap[q] / 6;               // E (u + a/6)
      const e1 = dt * (be[q] + ce[q]) / 3, p1 = dt * (bp[q] + cp[q]) / 3;           // E_half (b + c)/3
      const f = filt[q];
      eH[q] = f * (e0 * C[q] + p0 * S1[q] + e1 * hC[q] + p1 * hS1[q] + dt * de[q] / 6);
      pH[q] = f * (p0 * C[q] - e0 * S2[q] + p1 * hC[q] - e1 * hS2[q] + dt * dp[q] / 6);
    }
  }

  // ------------------------------------------------------------------ sub-surface layers
  _layers() {
    if (!this.layerY.length) return;
    const k = Math.min(this.o.layersPerStep, this.layerY.length);
    for (let r = 0; r < k; r++) { this._layer(this.layerCur); this.layerCur = (this.layerCur + 1) % this.layerY.length; }
  }
  _layer(l) {
    const { LT, la, lb, lc, ld, lsA, lsB, M } = this, C = this.lC[l], S = this.lS[l], ph = this.phiH, pt = this.phiT, out = this.layerData[l], rho = this.rho;
    for (let q = 0; q < M; q++) lsA[q] = ph[q] * C[q];
    LT.inversePair(lsA, this.NKX, SC, la, lsA, this.NKZ, CS, lb);
    for (let q = 0; q < M; q++) { lsA[q] = ph[q] * S[q]; lsB[q] = pt[q] * C[q]; }
    LT.inversePair(lsA, null, CC, lc, lsB, null, CC, ld);
    for (let i = 0, p = 0, ln = la.length; i < ln; i++, p += 4) { const u = la[i], v = lc[i], w = lb[i]; out[p] = u; out[p + 1] = v; out[p + 2] = w; out[p + 3] = -rho * (ld[i] + 0.5 * (u * u + v * v + w * w)); }
    this.layerTime[l] = this.t;
  }
  /** recompute every layer for the current state (tests, or after setState) */
  refreshLayers() { for (let l = 0; l < this.layerY.length; l++) this._layer(l); }

  // ------------------------------------------------------------------ state access
  /** set the state from physical fields eta(x,z), psi(x,z) given as functions or Float64Array(nx*nz) */
  setState(etaF, psiF) {
    const { nx, nz, n } = this, a = new Float64Array(n), b = new Float64Array(n);
    const fill = (f, dst) => { if (typeof f === 'function') for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) dst[j * nx + i] = f(this.x0 + (i + 0.5) * this.dx, this.z0 + (j + 0.5) * this.dz); else if (f) dst.set(f); };
    fill(etaF, a); fill(psiF, b);
    this.T.forwardPair(a, this.eH, b, this.pH, this.mask); this.pH[0] = 0;
    this.nHist = 0; this.dirty = true; this._wpValid = false; this._evaluate(); this.phiHprev.set(this.phiH); this.phiT.fill(0); this.refreshLayers(); return this;
  }
  /** add delta psi = -I(x,z)/rho for a separable impulse I = I0 gx(x) gz(z) given by its 1-D cosine coefficients */
  _impulse(cx, cz, amp) {
    const { Mx, Mz, pH, mask } = this;
    for (let j = 0, q = 0; j < Mz; j++) for (let m = 0; m < Mx; m++, q++) if (mask[q]) pH[q] += amp * cx[m] * cz[j];
    pH[0] = 0; this.dirty = true;
  }
  /** pressure impulse [Pa s] with Gaussian footprint of standard radius r [m] centred at (x, z) */
  impulse(x, z, I, r = 2.5) {
    const c1 = (N, M, L, o, c) => { const a = new Float64Array(M), d = L / N; for (let m = 0; m < M; m++) { let s = 0; for (let i = 0; i < N; i++) { const xi = o + (i + 0.5) * d, u = (xi - c) / r; if (u * u < 40) s += Math.exp(-0.5 * u * u) * Math.cos(Math.PI * m * (i + 0.5) / N); } a[m] = s * (m ? 2 : 1) / N; } return a; };
    this._impulse(c1(this.nx, this.Mx, this.Lx, this.x0, x), c1(this.nz, this.Mz, this.Lz, this.z0, z), -I / this.rho);
  }
  setAcceleration(ax = 0, az = 0) { this.ax = ax; this.az = az; }

  /** persistent pressure sources: fn(x,z,t) -> Pa (optional bbox {x0,x1,z0,z1}) or a Float32Array(nx*nz) kept by reference */
  addPressure(src, box = {}) {
    if (typeof src === 'function') { const f = { fn: src, x0: box.x0 ?? this.x0, x1: box.x1 ?? this.x0 + this.Lx, z0: box.z0 ?? this.z0, z1: box.z1 ?? this.z0 + this.Lz }; this._pFns.push(f); return f; }
    if (src && src.length === this.n) { const g = { grid: src }; this._pGrids.push(g); return g; }
    throw new Error('addPressure: function (x,z,t)=>Pa or array of nx*nz values');
  }
  removePressure(h) { let i = this._pFns.indexOf(h); if (i >= 0) this._pFns.splice(i, 1); i = this._pGrids.indexOf(h); if (i >= 0) this._pGrids.splice(i, 1); }
  /** call after writing into this.pa (false when it is all zero again) */
  pressureChanged(nonZero = true) { this._paUser = nonZero; }

  // ------------------------------------------------------------------ diagnostics
  /** mean surface level [m]: an exact invariant of the scheme */
  meanLevel() { return this.eH[0]; }
  /** total energy [J] of the truncated Hamiltonian: rho/2 * integral( g eta^2 + psi G(eta) psi + (sigma/rho)|grad eta|^2 ) */
  energy() {
    if (this.dirty) this._evaluate();
    const { n, eta, psi, etat, ex, ez } = this; let s = 0; const sg = this.sigma / this.rho;
    for (let i = 0; i < n; i++) s += this.g * eta[i] * eta[i] + psi[i] * etat[i] + sg * (ex[i] * ex[i] + ez[i] * ez[i]);
    return 0.5 * this.rho * s * this.dx * this.dz;
  }
  /** x-momentum of the wave field, rho * integral( eta psi_x ) (and z) */
  momentum() { const { n, eta, px, pz } = this; let a = 0, b = 0; for (let i = 0; i < n; i++) { a += eta[i] * px[i]; b += eta[i] * pz[i]; } const c = this.rho * this.dx * this.dz; return [a * c, b * c]; }
  maxSlope() { const { n, ex, ez } = this; let m = 0; for (let i = 0; i < n; i++) { const s = ex[i] * ex[i] + ez[i] * ez[i]; if (s > m) m = s; } return Math.sqrt(m); }

  // ------------------------------------------------------------------ sampling
  _bil(a, x, z) {
    const nx = this.nx, nz = this.nz; let fx = (x - this.x0) / this.dx - 0.5, fz = (z - this.z0) / this.dz - 0.5;
    if (fx < 0) fx = 0; else if (fx > nx - 1) fx = nx - 1; if (fz < 0) fz = 0; else if (fz > nz - 1) fz = nz - 1;
    let i = fx | 0, j = fz | 0; if (i > nx - 2) i = nx - 2; if (j > nz - 2) j = nz - 2; fx -= i; fz -= j;
    const p = j * nx + i; return (a[p] * (1 - fx) + a[p + 1] * fx) * (1 - fz) + (a[p + nx] * (1 - fx) + a[p + nx + 1] * fx) * fz;
  }
  /** surface elevation [m] */
  elevation(x, z) { return this._bil(this.eta, x, z); }
  /** surface state: out = [eta, d eta/dx, d eta/dz, ux, uy, uz, d eta/dt] (fluid velocity on the surface) */
  surface(x, z, out = new Float64Array(7)) {
    out[0] = this._bil(this.eta, x, z); out[1] = this._bil(this.ex, x, z); out[2] = this._bil(this.ez, x, z);
    out[3] = this._bil(this.us, x, z); out[4] = this._bil(this.W, x, z); out[5] = this._bil(this.uz, x, z); out[6] = this._bil(this.etat, x, z); return out;
  }
  _lay(l, x, z, o) { // bilinear sample of layer l: o[0..3] = ux, uy, uz, p_dyn
    const nx = this.lnx, nz = this.lnz, a = this.layerData[l]; let fx = (x - this.x0) / (2 * this.dx) - 0.5, fz = (z - this.z0) / (2 * this.dz) - 0.5;
    if (fx < 0) fx = 0; else if (fx > nx - 1) fx = nx - 1; if (fz < 0) fz = 0; else if (fz > nz - 1) fz = nz - 1;
    let i = fx | 0, j = fz | 0; if (i > nx - 2) i = nx - 2; if (j > nz - 2) j = nz - 2; fx -= i; fz -= j;
    const p = 4 * (j * nx + i), q = p + 4 * nx, w00 = (1 - fx) * (1 - fz), w10 = fx * (1 - fz), w01 = (1 - fx) * fz, w11 = fx * fz;
    for (let c = 0; c < 4; c++) o[c] = a[p + c] * w00 + a[p + 4 + c] * w10 + a[q + c] * w01 + a[q + 4 + c] * w11;
  }
  /**
   * fluid velocity and dynamic pressure at a point: out = [ux, uy, uz, p_dyn].
   * p_dyn [Pa] = p + rho g y (pressure in excess of the still-water hydrostatic value); on the surface it equals
   * rho g eta + p_a. At and above the surface the surface values are returned.
   */
  sample(x, y, z, out = new Float64Array(4)) {
    const e = this._bil(this.eta, x, z), s = this._s0 || (this._s0 = new Float64Array(4)), s1 = this._s1 || (this._s1 = new Float64Array(4));
    s[0] = this._bil(this.us, x, z); s[1] = this._bil(this.W, x, z); s[2] = this._bil(this.uz, x, z);
    s[3] = this.rho * this.g * e + (this.hasPa ? this._bil(this.paTot, x, z) : 0);
    const L = this.layerY, nl = L.length;
    if (y >= e || nl === 0) { out[0] = s[0]; out[1] = s[1]; out[2] = s[2]; out[3] = s[3]; return out; }
    // upper node: the surface, or the deepest layer that is above y; lower node: the next layer down
    let lo = 0; while (lo < nl && (L[lo] >= y || L[lo] > e - 0.3)) lo++;
    // layers 0..lo-1 are above y or too close to / above the surface
    let yu = e, k = lo - 1; while (k >= 0 && L[k] > e - 0.3) k--;
    if (k >= 0) { this._lay(k, x, z, s); yu = L[k]; }
    if (lo >= nl) { // below the deepest layer: decay towards the bed with the vertical structure of the peak wave
      const f = Math.max(0, (y + this.h) / (yu + this.h)); out[0] = s[0] * (0.5 + 0.5 * f); out[1] = s[1] * f; out[2] = s[2] * (0.5 + 0.5 * f); out[3] = s[3] * (0.5 + 0.5 * f); return out;
    }
    this._lay(lo, x, z, s1); const f = (yu - y) / (yu - L[lo]);
    for (let c = 0; c < 4; c++) out[c] = s[c] + (s1[c] - s[c]) * f; return out;
  }
  /** fluid velocity [m/s] at (x, y, z): out = [ux, uy, uz] */
  velocity(x, y, z, out = [0, 0, 0]) { const s = this._s2 || (this._s2 = new Float64Array(4)); this.sample(x, y, z, s); out[0] = s[0]; out[1] = s[1]; out[2] = s[2]; return out; }
  /** dynamic pressure [Pa] at (x, y, z): p + rho g y */
  pressure(x, y, z) { const s = this._s2 || (this._s2 = new Float64Array(4)); this.sample(x, y, z, s); return s[3]; }

  /** breaking intensity 0..1 at cell i: activation x front speed / brkCsat, or 0.6 x the limiter (steep face, jet) */
  breakingAt(i) { const b = this.brk[i]; let s = b > 0 ? b * this.cb[i] / this.o.brkCsat : 0; const l = 0.6 * this.lm[i]; if (l > s) s = l; return s > 1 ? 1 : s; }
  /** out: Float32Array(nx*nz*4) = [eta, ux, uz, breaking] per cell, index 4*(j*nx + i) */
  exportField(out) {
    const { n, eta, us, uz } = this;
    if (this.brkActive) for (let i = 0, p = 0; i < n; i++, p += 4) { out[p] = eta[i]; out[p + 1] = us[i]; out[p + 2] = uz[i]; out[p + 3] = this.breakingAt(i); }
    else for (let i = 0, p = 0; i < n; i++, p += 4) { out[p] = eta[i]; out[p + 1] = us[i]; out[p + 2] = uz[i]; out[p + 3] = 0; }
    return out;
  }
}
