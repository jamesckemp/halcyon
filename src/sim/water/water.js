// The sea in the bottle: HOSTank configured with the bottle's water plane, its depth-derived absorbing rim and beach,
// the wall wavemakers and the weather interface. Plain ES module, no DOM: runs in a Worker and in node.
//
// Grid (cell centres):  x_i = x0 + (i + 1/2) dx,  z_j = z0 + (j + 1/2) dz,  i < nx, j < nz,  array index j*nx + i
// with x0 = -68, z0 = -33.2, dx = 156/nx, dz = 66.4/nz (default 192 x 96 -> 0.8125 m x 0.6917 m).

import { HOSTank } from './core.js';
import { SeaDriver } from './sea.js';
import { B, rInner, halfWidth } from '../../shared/bottle.js';

const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const X1 = 88; // the still-water plane ends on the shoulder at x = 86.3; the box ends in the dry glass beyond

/** local depth of the glass below still water [m]; <= 0 or NaN where the plane y = 0 is outside the bottle */
export function glassDepth(x, z) { const r = rInner(x), q = r * r - z * z; return q > 0 ? Math.sqrt(q) - B.AXIS_Y : -B.AXIS_Y; }

export class Water extends HOSTank {
  constructor(opts = {}) {
    const o = { seed: 1, beachDepth: 9, beachNu: 6, beachPower: 2, beachStart: B.X_SH0 - 12, cornerNu: 4, cornerWidth: 3, wallReflect: 0.25, filterKEta: 3.2, dnoKEta: 4, windBeta: 0.04, trim: true, trimAverage: 40, trimTime: 60, trimMax: 1.25, trimMaxSaturated: 1.12, accMax: 0.5, decayViscosity: 0.1, instantSteepness: 0.3, startLevel: 1.4, seicheRate: 0.025, seicheAmp: 1.5, windGrowthMax: 0.02, windGrowthGain: 0.03, windGrowthP: 0.07, trimLow: 0.5, stormGrowthMax: 0.12, stormGrowthP: 0.5, riseDeficit: 0.75, shipBox: [-40, 43, -20, 20], ...opts };
    super({ nx: 192, nz: 96, ...o, x0: B.X_BASE, x1: X1, z0: -33.2, z1: 33.2, depth: o.depth ?? 16 });
    this.wo = o; const { nx, nz, n, dx, dz, x0, z0 } = this;
    // ---- bathymetry of the water plane, wet mask, absorbing beach on the shoulder
    this.depthMap = new Float32Array(n); this.wet = new Uint8Array(n); let wetCount = 0;
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
      const x = x0 + (i + 0.5) * dx, d = glassDepth(x, z0 + (j + 0.5) * dz), p = j * nx + i; this.depthMap[p] = d; if (d > 0) { this.wet[p] = 1; wetCount++; }
      // absorbing pressure p = rho nu W where the glass is less than d0 below the surface: the shoulder shoals into a
      // beach, and the box beyond the glass is damped throughout
      const d0 = o.beachDepth * smooth(o.beachStart, B.X_SH0 + 2, x), s = d0 > 0 ? Math.min(1, Math.max(0, (d0 - d) / (d0 + 1.5))) : 0; this.damp[p] = o.beachNu * Math.pow(s, o.beachPower);
      // the two heel corners of the box lie outside the glass: whatever gets there is absorbed
      if (x < B.X_BASE + B.HEEL) this.damp[p] += o.cornerNu * smooth(0, o.cornerWidth, Math.abs(z0 + (j + 0.5) * dz) - halfWidth(x, 0));
    }
    this.wetArea = wetCount * dx * dz; this.hasDamp = o.beachNu > 0;
    // ---- statistics region (the ship's area)
    const [bx0, bx1, bz0, bz1] = o.shipBox, cells = [];
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { const x = x0 + (i + 0.5) * dx, z = z0 + (j + 0.5) * dz; if (x >= bx0 && x <= bx1 && z >= bz0 && z <= bz1) cells.push(j * nx + i); }
    this.shipCells = Int32Array.from(cells); this.m0 = 0; this.m0Fast = 0; this.m0Slow = 0; this.windGrowth = 0; this._wgBase = 0; this._wgI = 0; this._wgKp = 0; this.gain = null; this.gainAmp = 0;
    // ---- wall zones of the sea driver: the base and the two straight sides, fading out where the beach begins.
    // (The heel corners of the box outside the glass are part of the numerical tank: driven up to 0.5 - 2.5 m beyond
    // the glass, absorbing further out.)
    const fade = x => 1 - smooth(o.beachStart, B.X_SH0 + 2, x);
    const outside = (x, z) => x < B.X_BASE + B.HEEL ? Math.abs(z) - halfWidth(x, 0) : -1; // metres beyond the glass of the heel
    this.sea = new SeaDriver(this, { seed: o.seed, reflect: o.wallReflect, cellWeight: (x, z) => 1 - smooth(0.5, 2.5, outside(x, z)), walls: [{ axis: 'x', hi: false }, { axis: 'z', hi: false, weight: fade }, { axis: 'z', hi: true, weight: fade }], ...(o.sea || {}) });
    // ---- friction on the seiches (modes longer than ~100 m, below every sea state): stands for the losses of the
    // long slosh on the shoulder and at the glass, which the absorbing pressure of the beach (tuned to wind waves)
    // does not give. Acts on psi only, so a steady tilt still gives the exact static set-up. Linear part: decay time
    // of the lowest mode 1/seicheRate = 40 s (Q = 5); it grows with the seiche variance (quadratic drag).
    { const idx = [], rate = []; for (let q = 1; q < this.M; q++) { const wq = Math.exp(-((this.K[q] / 0.06) ** 2)); if (this.mask[q] && wq > 0.05) { idx.push(q); rate.push(2 * o.seicheRate * wq); } } this.modeDrag = { idx: Int32Array.from(idx), rate: Float64Array.from(rate) }; }
    // ---- variance of the elevation over the whole tank without the seiche modes, from the spectrum
    this.varW = new Float32Array(this.M); { const d = this.modeDrag, low = new Float32Array(this.M); for (let i = 0; i < d.idx.length; i++) low[d.idx[i]] = d.rate[i] / (2 * o.seicheRate); for (let j = 0, q = 0; j < this.Mz; j++) for (let m = 0; m < this.Mx; m++, q++) this.varW[q] = q && this.mask[q] ? (m ? 0.5 : 1) * (j ? 0.5 : 1) * (1 - low[q]) : 0; }
    this.m0Tank = 0; this._nuSet = 0;
    this.domain = { x0, x1: X1, z0, z1: z0 + this.Lz, nx, nz, dx, dz, depth: this.h };
    this.tapUnit = o.tapUnit ?? 3 * this.rho; // Pa s per unit strength
    this._tick = 0; this._bakE = new Float64Array(this.M); this._bakP = new Float64Array(this.M); this.diag.resets = 0;
  }

  /** target sea state {Hs [m], lambdaP [m], windDir [deg from +X towards +Z], spread (cos-2s s), windSpeed [m/s], gamma?} */
  setSea(p, instant = false) {
    instant = instant || p.instant === true; this.sea.set(p, instant);
    if (instant) { // start from the fully developed commanded sea instead of spinning up from rest
      const e = new Float64Array(this.n), q = new Float64Array(this.n); this.sea.targetState(this.t, e, q);
      // ... a linear superposition is not a solution of the nonlinear problem: a very steep sea starts at
      // the height of the steepness instantSteepness at most. (Phases are random and the tank is 3 x 1.4 peak waves
      // wide: a start that falls short of its height by chance is scaled up to it, by startLevel at most.)
      const st = 0.5 * this.sea.kp * this.sea.cur.Hs, fs = st > this.wo.instantSteepness ? this.wo.instantSteepness / st : 1;
      if (this.wo.startLevel) { let v = 0; for (const c of this.shipCells) v += e[c] * e[c]; v = 4 * Math.sqrt(v / this.shipCells.length); if (v > 0) { const f = Math.min(this.wo.startLevel, Math.max(1, this.sea.cur.Hs / v)); for (let i = 0; i < this.n; i++) { e[i] *= f; q[i] *= f; } } }
      const d = this.damp; for (let i = 0; i < this.n; i++) { const f = fs / (1 + 4 * d[i]); e[i] *= f; q[i] *= f; } // nothing on the beach
      const lvl = this.eH[0]; this.setState(e, q); this.eH[0] = lvl; this.dirty = true; // the water volume stays what it was
      const m = (fs * this.sea.cur.Hs) ** 2 / 16; this.m0 = this.m0Fast = this.m0Slow = this.m0Tank = m; this.sea.gain = 1;
    }
    this.dirty = true; return this;
  }

  /** a tap on the glass: downward pressure impulse of strength x 3 kPa s over a 2.5 m (std) Gaussian patch at (x, z) */
  tap(x, z, strength = 1, radius = 2.5) { this.impulse(x, z, strength * this.tapUnit, radius); }

  /**
   * uniform horizontal acceleration of the bottle [m/s2] (tilt: g sin(angle)). The magnitude is limited to accMax
   * (0.5 m/s2 = 2.9 deg): the static set-up is a x / g, already +-4 m at the ends of the 156 m long water plane, twice
   * that in the slosh after a step, and the solver assumes |eta| << depth (16 m).
   */
  setAcceleration(ax = 0, az = 0) { const l = Math.hypot(ax, az), m = this.wo.accMax, k = l > m ? m / l : 1; this.ax = Number.isFinite(k) ? ax * k : 0; this.az = Number.isFinite(k) ? az * k : 0; }

  _forcing(t) { this.sea.source(t); }
  _step() {
    const sea = this.sea, o = this.wo;
    // the filter cut-off follows the height of the sea (commanded or still present): kf * Hs / 2 <= filterKEta
    const Href = Math.max(sea.cur.Hs, sea.tgt.Hs, 4 * Math.sqrt(this.m0Fast)), kf = Math.min(this.kc, 2 * o.filterKEta / Math.max(Href, 1e-6));
    if (Math.abs(kf - this.kFilter) > 0.04 * this.kFilter) { this.setFilterCutoff(kf); sea.ampDirty = true; }
    this.etaCap = o.dnoKEta / this.kFilter;
    { const { idx, rate } = this.modeDrag, eH = this.eH; let v = 0; for (let i = 0; i < idx.length; i++) v += rate[i] * eH[idx[i]] ** 2; this.modeDragAmp = Math.min(12, 1 + v / (4 * o.seicheRate * o.seicheAmp ** 2)); }
    sea.advance(this.dt);
    super._step();
    // running variance of the elevation in the ship's area
    const c = this.shipCells, e = this.eta; let s = 0; for (let i = 0; i < c.length; i++) { const v = e[c[i]]; s += v * v; } s /= c.length;
    if (!(s < 1e4) || !Number.isFinite(this.pH[1] + this.NeH[1])) return this._recover();
    const dt = this.dt; this.m0 += (s - this.m0) * Math.min(1, dt / 12); this.m0Fast += (s - this.m0Fast) * Math.min(1, dt / 2); this.m0Slow += (s - this.m0Slow) * Math.min(1, dt / o.trimAverage);
    // A sea higher than the one commanded has lost its wind (the weather fell): its short waves are taken out by an
    // eddy viscosity (decay rate 2 nu k^2: 20 s for a 10 m wave, 6 min for a 48 m one at nu = decayViscosity), so
    // that what remains while it decays is the long swell. Off (nu = 0) in a steady or rising sea.
    if (this._tick % 6 === 0) {
      const vw = this.varW, eH = this.eH; let tv = 0; for (let q = 1; q < this.M; q++) tv += vw[q] * eH[q] * eH[q]; this.m0Tank += (tv - this.m0Tank) * Math.min(1, 6 * dt / 2);
      const ex = 4 * Math.sqrt(this.m0Tank) / Math.max(sea.cur.Hs, 0.05), nu = o.decayViscosity * Math.min(1, Math.max(0, (ex - 1.3) / 0.7));
      if (Math.abs(nu - this._nuSet) > 0.1 * Math.max(nu, this._nuSet)) { this._nuSet = nu; this.setViscosity(nu); }
    }
    // wind: sheltering pressure p/rho = beta u*^2 d eta/d s (Plant 1982), u*^2 = Cd U10^2 (Wu 1982)
    const U = sea.cur.windSpeed, a = sea.cur.windDir * Math.PI / 180; this.wind = o.windBeta * (0.8 + 0.065 * U) * 1e-3 * U * U; this.windX = Math.cos(a); this.windZ = Math.sin(a);
    // Holding the target Hs of the ship's area (40 s mean), only while the sea is near its target (a building or
    // decaying sea is not chased):  1. trim of the wavemaker amplitude, a slow integral controller; a sea whose
    // spectrum is saturated (sea.alpha = alphaMax) is not driven harder than commanded, the surplus would only break
    // at the wavemaker.  2. what the trim cannot give is fed along the fetch as wind input: growth rate
    // windGrowth * w(K) of the modes around the spectral peak (the form of Miles' S_in = gamma E), <= windGrowthMax.
    const Ht = sea.tgt.Hs, r = Ht > 0 ? 4 * Math.sqrt(this.m0Slow) / Ht : 0, cap = sea.alpha >= sea.o.alphaMax * 0.999 ? o.trimMaxSaturated : o.trimMax;
    if (o.trim && sea.settled && r > o.trimLow && r < 1.33) {
      const e = -dt / o.trimTime * Math.log(r); let g = sea.gain * Math.exp(e), I = this._wgI;
      if (g > cap) { g = cap; I = Math.min(o.windGrowthMax, I + e * o.windGrowthGain); } else if (I > 0) { I = Math.max(0, I + e * o.windGrowthGain); g = sea.gain; }
      sea.gain = Math.max(1 / o.trimMax, g); this._wgI = I;
      // integral part (40 s mean) plus a proportional part on the 12 s mean, which keeps the loop from hunting
      const r12 = 4 * Math.sqrt(this.m0) / Ht; this._wgBase = g >= cap || I > 0 ? Math.min(o.windGrowthMax, Math.max(0, I - o.windGrowthP * Math.log(r12))) : 0;
    } else if (!sea.settled) { const f = 1 - Math.min(1, dt / 20); sea.gain = 1 + (sea.gain - 1) * f; const fw = Ht < 0.95 * sea.cur.Hs ? 1 - Math.min(1, dt / 1.5) : f; this._wgI *= fw; this._wgBase *= fw; } // the wind has dropped: no more input
    // 3. a saturated sea (the storm) loses to breaking and to the hull more than the walls can send in, and a rising sea
    // would have to travel in from the windward wall first: there the growth answers the height of the whole tank
    // (2 s mean) at once, not only through the slow integral. e-folding time of the height at most 1/stormGrowthMax = 8 s
    const sat = sea.alpha >= sea.o.alphaMax * 0.999, want = sat && sea.settled ? 1 : o.riseDeficit;
    if (Ht > 0 && sea.cur.Hs <= Ht * 1.05) { const q = Math.min(o.stormGrowthMax, this._wgI - o.stormGrowthP * Math.log(4 * Math.sqrt(this.m0Tank) / (want * Ht))); this.windGrowth = Math.max(sat ? 0 : this._wgBase, q); } else this.windGrowth = this._wgBase;
    if (this.windGrowth > 0 && (!this.gain || Math.abs(sea.kp - this._wgKp) > 0.03 * sea.kp)) this._setGrowth();
    this.gainAmp = this.windGrowth;
    if (++this._tick % 20 === 0) { this._bakE.set(this.eH); this._bakP.set(this.pH); }
  }
  /** spectral shape of the distributed wind input: log-normal band around the peak wavenumber */
  _setGrowth() {
    const kp = this._wgKp = this.sea.kp, K = this.K, g = this.gain || (this.gain = new Float64Array(this.M));
    for (let q = 0; q < this.M; q++) { const l = K[q] > 0 ? Math.log(K[q] / kp) : -9; g[q] = this.mask[q] ? Math.exp(-l * l / (2 * 0.35 * 0.35)) : 0; }
  }
  /** numerical failure (not seen in the tests): fall back to the state of at most 1/3 s ago at 70 % amplitude */
  _recover() { const e = this._bakE, p = this._bakP; for (let q = 0; q < this.M; q++) { this.eH[q] = 0.7 * e[q]; this.pH[q] = 0.7 * p[q]; } e.set(this.eH); p.set(this.pH); this.brk.fill(0); this.brkPrev.fill(0); this.nu.fill(0); this.lm.fill(0); this.lmT.fill(0); this.brkActive = false; this.nHist = 0; this.dirty = true; this._wpValid = false; this.diag.resets++; this._evaluate(); this.phiHprev.set(this.phiH); this.phiT.fill(0); this.refreshLayers(); }
  /** significant wave height 4 sqrt(m0) measured in the ship's area (12 s running mean) */
  get Hs() { return 4 * Math.sqrt(this.m0); }
  /** mean level over the wet area [m] */
  wetMeanLevel() { const { n, eta, wet } = this; let s = 0, c = 0; for (let i = 0; i < n; i++) if (wet[i]) { s += eta[i]; c++; } return s / c; }
}
