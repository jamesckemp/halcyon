// Analytic stand-in for src/sim/water: linear superposition of finite-depth Airy waves (no walls, no feedback).
import { rng, G, RHO_W } from '../../src/sim/dynamics/math.js';
export class AiryWater {
  constructor({ seed = 1, nx = 32, nz = 16, depth = 22 } = {}) { this.h = depth; this.coupled = false; this.t = 0; this.nx = nx; this.nz = nz; this.w = []; this.seed = seed; this.ramp = 1; }
  k(om) { let k = om * om / G; for (let i = 0; i < 60; i++) k = om * om / (G * Math.tanh(k * this.h)); return k; }
  regular({ amp, omega, dir = 0, phase = 0 }) { const k = this.k(omega); this.w = [{ a: amp, om: omega, kx: k * Math.cos(dir), kz: k * Math.sin(dir), k, ph: phase }]; return this; }
  setSea({ Hs, lambdaP, windDir, spread = 4 }) { // JONSWAP gamma 3.3 , cos^2s spreading, windDir in degrees
    const r = rng(this.seed), kp = 2 * Math.PI / lambdaP, op = Math.sqrt(G * kp * Math.tanh(kp * this.h)), N = 60, w = []; let m0 = 0;
    for (let i = 0; i < N; i++) {
      const om = op * (0.6 + 1.7 * (i + r()) / N), s = om < op ? 0.07 : 0.09, S = om ** -5 * Math.exp(-1.25 * (op / om) ** 4) * 3.3 ** Math.exp(-(((om / op - 1) / s) ** 2) / 2);
      const th = windDir * Math.PI / 180 + (r() + r() + r() - 1.5) * 1.6 / Math.sqrt(spread), k = this.k(om); m0 += S;
      w.push({ a: Math.sqrt(2 * S), om, k, kx: k * Math.cos(th), kz: k * Math.sin(th), ph: r() * 6.283 });
    }
    const f = Hs / 4 / Math.sqrt(m0); for (const c of w) c.a *= f; this.w = w;
  }
  step(dt) { this.t += dt; }
  elevation(x, z) { let e = 0; for (const c of this.w) e += c.a * Math.cos(c.kx * x + c.kz * z - c.om * this.t + c.ph); return e * this.ramp; }
  velocity(x, y, z, out = [0, 0, 0]) {
    let u = 0, v = 0, w = 0; y = Math.min(y, 0);
    for (const c of this.w) { const p = c.kx * x + c.kz * z - c.om * this.t + c.ph, sh = Math.sinh(c.k * this.h), a = c.a * c.om / sh * Math.cosh(c.k * (y + this.h)) * Math.cos(p); u += a * c.kx / c.k; w += a * c.kz / c.k; v += c.a * c.om / sh * Math.sinh(c.k * (y + this.h)) * Math.sin(p); }
    out[0] = u * this.ramp; out[1] = v * this.ramp; out[2] = w * this.ramp; return out;
  }
  pressure(x, y, z) { y = Math.min(y, 0); let e = 0; for (const c of this.w) e += c.a * Math.cosh(c.k * (y + this.h)) / Math.cosh(c.k * this.h) * Math.cos(c.kx * x + c.kz * z - c.om * this.t + c.ph); return e * this.ramp * RHO_W * G; }
  addPressure() {} tap() {} setAcceleration() {}
  exportField(o) { o.fill(0); return o; }
}
