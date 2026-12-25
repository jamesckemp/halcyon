// Wind over the bottle's sea: logarithmic-type profile, frozen turbulence (Taylor) carried downwind by the mean wind,
// Kaimal along-wind spectrum, partial lateral/vertical coherence, and gust fronts: the slowest components are skewed
// so that the wind rises sharply as a front arrives and dies away slowly. World axes; y = height above still water.
import { clamp, lerp, rng } from './math.js';
const N = 22, NV = 10, FRONT = 5;
export class Wind {
  constructor(seed = 1) {
    const r = rng(seed * 7919 + 13); this.k = new Float64Array(N); this.a = new Float64Array(N); this.kl = new Float64Array(N); this.kv = new Float64Array(N); this.ph = new Float64Array(N);
    this.av = new Float64Array(NV); this.aw = new Float64Array(NV); this.idx = new Int32Array(NV); this.pv = new Float64Array(NV); this.pw = new Float64Array(NV);
    let e = 0; const l0 = 5, l1 = 700, q = Math.pow(l1 / l0, 1 / N);
    for (let i = 0; i < N; i++) { // wavelength bands from 700 m (slow fronts) to 5 m
      const lam = l1 / Math.pow(q, i + r()), z = 18, f = z / lam, S = 105 * f / Math.pow(1 + 33 * f, 5 / 3); // n S(n)/u*^2
      this.k[i] = 2 * Math.PI / lam; const n2 = (r() + r() + r() - 1.5) * 1.2; this.kl[i] = this.k[i] * n2 * (i < FRONT ? 0.35 : 1.1); this.kv[i] = this.k[i] * (r() + r() - 1) * (i < FRONT ? 0.25 : 0.9);
      const w = S * Math.log(q); this.a[i] = Math.sqrt(2 * w); e += w; this.ph[i] = r() * 6.2832;
    }
    const s = 1 / Math.sqrt(e); for (let i = 0; i < N; i++) this.a[i] *= s; // unit variance
    let ev = 0; for (let j = 0; j < NV; j++) { this.idx[j] = 4 + Math.floor(j * (N - 5) / NV); const a = this.a[this.idx[j]] * (1 + j * 0.1); this.av[j] = a; ev += a * a / 2; this.pv[j] = r() * 6.2832; this.pw[j] = r() * 6.2832; }
    for (let j = 0; j < NV; j++) { this.av[j] /= Math.sqrt(ev); this.aw[j] = this.av[j]; }
    this.D = 0; this.U = 0; this.dir = 0.45; this.gust = 0; this.tau = 7; this.target = { U: 0, dir: 0.45, gust: 0 };
  }
  set({ windSpeed, windDir, gust }, instant = false) { this.target = { U: windSpeed, dir: windDir * Math.PI / 180, gust }; if (instant) { this.U = windSpeed; this.dir = this.target.dir; this.gust = gust; } }
  step(dt) {
    const f = 1 - Math.exp(-dt / this.tau), t = this.target; this.U += (t.U - this.U) * f; this.dir += (t.dir - this.dir) * f; this.gust += (t.gust - this.gust) * f; this.D += this.U * dt;
    this.c = Math.cos(this.dir); this.s = Math.sin(this.dir);
  }
  profile(y) { return Math.pow(clamp(y, 1.0, 60) / 10, 0.11); }
  /** along-wind fluctuation in units of the standard deviation */
  g(x, y, z) {
    const s = x * this.c + z * this.s, l = -x * this.s + z * this.c; let u = 0;
    for (let i = 0; i < N; i++) { const th = this.k[i] * (this.D - s) + this.kl[i] * l + this.kv[i] * y + this.ph[i]; u += this.a[i] * (i < FRONT ? Math.sin(th + 0.75 * Math.sin(th)) : Math.sin(th)); }
    return u;
  }
  /** wind vector at a world point; sigma_u = 0.4 * gust * U, so that the 3-s peak is about U (1 + gust) */
  sample(x, y, z, out) {
    const c = this.c, s0 = this.s, U = this.U * this.profile(y), sg = 0.4 * this.gust * this.U, s = x * c + z * s0, l = -x * s0 + z * c; let v = 0, w = 0;
    for (let j = 0; j < NV; j++) { const i = this.idx[j], th = this.k[i] * (this.D - s) + this.kl[i] * 0.7 * l; v += this.av[j] * Math.sin(th + this.kv[i] * y + this.pv[j]); w += this.aw[j] * Math.sin(th - this.kv[i] * y + this.pw[j]); }
    const u = Math.max(0.05 * U, U + sg * this.g(x, y, z)); v *= 0.75 * sg; w *= 0.45 * sg;
    out[0] = u * c - v * s0; out[1] = w; out[2] = u * s0 + v * c; return out;
  }
}
