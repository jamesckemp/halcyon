// The ship's own waves on open water: a small linear finite-depth wave solver driven by the pressure the hull exerts on
// the sea. The full solver (src/sim/water) receives the same pressure, so its surface = incident + reflected + own waves.
// Strip theory already contains the force of the ship's own (radiated and scattered) waves on the hull; subtracting this
// field from what the hull reads keeps that force from being counted twice, while waves that come back from the glass stay.
// Cosine modes on a box around the ship with an absorbing rim; each mode is advanced exactly.
import { G, RHO_W } from './math.js';
export class OwnField {
  constructor({ x0 = -72, x1 = 64, z1 = 40, nx = 48, nz = 32, mx = 28, mz = 17, depth = 16, levels = [-1.6, -3.6, -6.4], mid = 0, applied = false, kcut = 0.62, draught = 0, rim = 17, rate = 2.6 } = {}) {
    Object.assign(this, { x0, z0: -z1, nx, nz, mx, mz, depth, applied }); this.dx = (x1 - x0) / nx; this.dz = 2 * z1 / nz; const Lx = x1 - x0, Lz = 2 * z1;
    const basis = (n, m) => { const C = new Float64Array(n * m); for (let i = 0; i < n; i++) for (let k = 0; k < m; k++) C[i * m + k] = Math.cos(Math.PI * k * (i + 0.5) / n); return C; }; this.Cx = basis(nx, mx); this.Cz = basis(nz, mz);
    this.Sz = new Float64Array(nz * mz); for (let i = 0; i < nz; i++) for (let k = 0; k < mz; k++) this.Sz[i * mz + k] = -Math.PI * k / Lz * Math.sin(Math.PI * k * (i + 0.5) / nz);
    const M = this.M = mx * mz, N = this.N = nx * nz; this.k = new Float64Array(M); this.om = new Float64Array(M); this.lev = levels; this.mid = mid; const ch = (k, y) => (Math.exp(k * y) + Math.exp(-k * (y + 2 * depth))) / (1 + Math.exp(-2 * k * depth));
    this.pf = levels.map(() => new Float64Array(M)); this.vf = new Float64Array(M); this.wf = new Float64Array(M); this.filt = new Float64Array(M);
    for (let b = 0; b < mz; b++) for (let a = 0; a < mx; a++) { const q = b * mx + a, k = Math.hypot(Math.PI * a / Lx, Math.PI * b / Lz); this.k[q] = k; this.om[q] = Math.sqrt(G * k * Math.tanh(k * depth)); this.filt[q] = Math.exp(-((k / kcut) ** 4) - 0.5 * k * draught); levels.forEach((y, l) => { this.pf[l][q] = ch(k, y); }); this.wf[q] = ch(k, mid); this.vf[q] = k ? k * (Math.exp(k * mid) - Math.exp(-k * (mid + 2 * depth))) / (1 + Math.exp(-2 * k * depth)) : 0; }
    this.e = new Float64Array(M); this.f = new Float64Array(M); this.ph = new Float64Array(M); this.eta = new Float64Array(N); this.phi = new Float64Array(N); this.P = new Float64Array(N); this.tmp = new Float64Array(nz * mx); this.s = new Float64Array(M); this.lv = levels.map(() => new Float64Array(N)); this.v = new Float64Array(N); this.w = new Float64Array(N);
    this.rim = new Float64Array(N); for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { const d = Math.min(i + 0.5, nx - i - 0.5) * this.dx, c = Math.min(j + 0.5, nz - j - 0.5) * this.dz, t = Math.max(0, 1 - Math.min(d, c) / rim); this.rim[j * nx + i] = Math.exp(-rate * t * t / 30); }
    this.power = 0;
  }
  fwd(f, o) { const { nx, nz, mx, mz, Cx, Cz, tmp } = this; tmp.fill(0); for (let j = 0; j < nz; j++) { const r = j * mx; for (let i = 0; i < nx; i++) { const v = f[j * nx + i]; if (v === 0) continue; const c = i * mx; for (let a = 0; a < mx; a++) tmp[r + a] += v * Cx[c + a]; } } o.fill(0); for (let j = 0; j < nz; j++) for (let b = 0; b < mz; b++) { const c = Cz[j * mz + b] * (b ? 2 : 1) / (nx * nz), r = j * mx, q = b * mx; for (let a = 0; a < mx; a++) o[q + a] += c * tmp[r + a] * (a ? 2 : 1); } }
  inv(s, o, Cz = this.Cz) { const { nx, nz, mx, mz, Cx, tmp } = this; tmp.fill(0); for (let j = 0; j < nz; j++) for (let b = 0; b < mz; b++) { const c = Cz[j * mz + b], r = j * mx, q = b * mx; for (let a = 0; a < mx; a++) tmp[r + a] += c * s[q + a]; } for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { let v = 0; const r = j * mx, c = i * mx; for (let a = 0; a < mx; a++) v += tmp[r + a] * Cx[c + a]; o[j * nx + i] = v; } }
  /** low-pass the pressure laid down in this.P: wavelengths below about 9 m are removed and every wavelength
   *  is weakened by exp(-k T/2) because the hull pushes at depth, not at the surface; this.P becomes the smooth field that both solvers feel */
  smooth() { const { M, ph, filt } = this; this.fwd(this.P, ph); for (let q = 0; q < M; q++) ph[q] *= filt[q]; this.inv(ph, this.P); }
  /** advance under that pressure */
  step(dt) {
    const { M, N, e, f, ph, om, rim, eta, phi } = this; 
    for (let q = 1; q < M; q++) { // exact oscillator: eta' = K phi , phi' = -g (eta + p/(rho g)) with K = om^2/g
      const w = om[q], c = Math.cos(w * dt), s = Math.sin(w * dt), h = ph[q] / (RHO_W * G), a = e[q] + h, K = w / G; e[q] = a * c + f[q] * K * s - h; f[q] = f[q] * c - a / K * s; }
    e[0] = 0; f[0] = 0; let W = 0;
    if ((this.n = (this.n | 0) + 1) & 1) { this.inv(e, eta); this.inv(f, phi); for (let k = 0; k < N; k++) { eta[k] *= rim[k]; phi[k] *= rim[k]; } this.fwd(eta, e); this.fwd(phi, f); } else this.inv(e, eta); // absorbing rim every other step
    for (let q = 1; q < M; q++) W -= ph[q] * om[q] * om[q] / G * f[q] * (q % this.mx ? 0.5 : 1) * (q >= this.mx ? 0.5 : 1); this.power = W * this.nx * this.dx * this.nz * this.dz; // work done on the water, W
    this.fields();
  }
  fields() { const { M, s, e, f } = this; for (let l = 0; l < this.lev.length; l++) { for (let q = 0; q < M; q++) s[q] = (e[q] + (this.applied ? this.ph[q] / (RHO_W * G) : 0)) * this.pf[l][q]; this.inv(s, this.lv[l]); } for (let q = 0; q < M; q++) s[q] = f[q] * this.vf[q]; this.inv(s, this.v); for (let q = 0; q < M; q++) s[q] = f[q] * this.wf[q]; this.inv(s, this.w, this.Sz); }
  at(F, x, z) { const u = (x - this.x0) / this.dx - 0.5, v = (z - this.z0) / this.dz - 0.5, i = Math.floor(u), j = Math.floor(v); if (i < 0 || j < 0 || i >= this.nx - 1 || j >= this.nz - 1) return 0; const a = u - i, b = v - j, k = j * this.nx + i; return (F[k] * (1 - a) + F[k + 1] * a) * (1 - b) + (F[k + this.nx] * (1 - a) + F[k + this.nx + 1] * a) * b; }
}
