// Two-way coupling between hull and sea.
//  1. After each ship step the pressure by which the hull disturbs the sea is laid over the waterplane: hydrostatic part of
//     the relative immersion, plus the strip forces (added mass, wave damping, slam), plus an antisymmetric part for sway
//     (a horizontal force X radiates like a vertical dipole X/k), all reduced by exp(-kT/2) because the hull pushes at depth.
//     The wedge of rolling is left out: for this B/T it is cancelled by the shift of buoyancy, a rolling hull hardly radiates.
//  2. The full solver gets it through addPressure; the linear own-wave solver gets the same, and the hull reads (full - own).
import { G, RHO_W, clamp } from './math.js';
import { OwnField } from './ownfield.js';

const LEAD = 1; // steps: the pressure is found from the last state and acts on the next one; extrapolated, it does no spurious work on the waves

export class Coupling {
  constructor(ship, water, { gain = 1, own = true, off = false } = {}) {
    this.ship = ship; this.water = water; this.gain = gain; this.on = !off && typeof water.addPressure === 'function' && water.coupled !== false;
    this.own = own && this.on ? new OwnField({ depth: water.h || 16, applied: true, draught: ship.T, ...(own === true ? {} : own) }) : null;
    const n = ship.hull.ns, o = this.own; this.ps = new Float64Array(n); this.pa = new Float64Array(n); this.last = new Float64Array(2 * n); this.lead = LEAD; this.hb = new Float64Array(n); this.pmax = 0;
    // what the hull reads: full solution minus its own waves. Water motion is taken from the surface fields (fresh every step)
    // and carried to the section's effective depth with the decay of the peak wave.
    const s7 = new Float64Array(7), rg = RHO_W * G, surf = typeof water.surface === 'function';
    const cx = (water.x0 ?? 0) + (water.Lx ?? 0) / 2, cz = (water.z0 ?? 0) + (water.Lz ?? 0) / 2;
    this.field = !this.on ? water : {
      elevation: (x, z) => water.elevation(x, z) - (o ? o.at(o.eta, x, z) : 0),
      pressure: (x, y, z) => { const l = o ? o.lev.indexOf(y) : -1, a = ship.acc; return water.pressure(x, y, z) - (l < 0 ? 0 : rg * o.at(o.lv[l], x, z)) - RHO_W * (a[0] * (x - cx) + a[1] * (z - cz)); }, // the solver's layers carry the wave part only; add the level surfaces of an accelerated bottle
      velocity: (x, y, z, out) => {
        if (surf) { water.surface(x, z, s7); const f = Math.exp(ship.omega * ship.omega / G * Math.min(0, y - s7[0])); out[0] = s7[3] * f; out[1] = (s7[4] - (o ? o.at(o.v, x, z) : 0)) * f; out[2] = (s7[5] - (o ? o.at(o.w, x, z) : 0)) * f; }
        else water.velocity(x, y, z, out); return out; } };
  }
  /** pressure per station from the last ship step: p(z) = ps + pa z  for |z| < hb */
  stations() {
    const s = this.ship, h = s.hull, nu = s.nu, a = s.nudot, k = Math.max(0.06, s.omega * s.omega / G), R = s.R, rg = RHO_W * G; let m = 0;
    for (let i = 0; i < h.ns; i++) {
      const S = s.sect[i], x = h.x[i], T = Math.max(0.3, -h.keel[i]), kap = Math.exp(-k * T * 0.5), yo = s.pos[1] + R[3] * x, lev = clamp(kap * S.eta - yo, Math.max(-3, h.keel[i]), Math.min(3, h.deck[i])), b = h.beam(i, clamp(S.eta - yo, h.keel[i], h.deck[i])); if (b < 0.5 || S.imm <= 0.05) { this.ps[i] = this.pa[i] = this.hb[i] = this.last[2 * i] = this.last[2 * i + 1] = 0; continue; }
      const dx = h.dx[i], ay = a[1] + a[5] * x, az = a[2] - a[4] * x, r = s.reactions[i], fy = -r.fy / dx - r.ay * ay, fz = -r.fz / dx - r.az * az;
      const below = h.keel[i] < 0 ? 1 : clamp(S.imm, 0, 1); const q = this.own ? 1 : kap, ps = clamp(q * below * (rg * lev + fy / b), -3.2e4, 3.2e4), pa = clamp(q * below * fz / k / (b * b * b / 12), -8e3, 8e3); this.ps[i] = ps + this.lead * clamp(ps - this.last[2 * i], -4e3, 4e3); this.pa[i] = pa + this.lead * clamp(pa - this.last[2 * i + 1], -1e3, 1e3); this.last[2 * i] = ps; this.last[2 * i + 1] = pa; this.hb[i] = b / 2; m = Math.max(m, Math.abs(this.ps[i]));
    }
    this.pmax = m;
  }
  /** pressure at a world point (0 outside the waterplane); soft = smoothing length of the edge */
  sampler(soft) {
    const s = this.ship, h = s.hull, c = Math.cos(s.euler().yaw), sn = Math.sin(s.euler().yaw), x0 = h.x[0], n = h.ns, { ps, pa, hb } = this, px = s.pos[0], pz = s.pos[2], inv = (n - 1) / (h.x[n - 1] - x0);
    return (X, Z) => { const dx = X - px, dz = Z - pz, x = c * dx - sn * dz, z = sn * dx + c * dz; if (z > 6.5 || z < -6.5) return 0; let i = Math.floor((x - x0) * inv); if (i < 0 || i >= n - 1) return 0; while (i < n - 2 && h.x[i + 1] < x) i++; while (i > 0 && h.x[i] > x) i--; const t = (x - h.x[i]) / (h.x[i + 1] - h.x[i]), b = hb[i] + (hb[i + 1] - hb[i]) * t, e = (b - Math.abs(z)) / soft + 0.5; if (e <= 0) return 0; const zz = z > b ? b : z < -b ? -b : z; return (e < 1 ? e : 1) * (ps[i] + (ps[i + 1] - ps[i]) * t + (pa[i] + (pa[i + 1] - pa[i]) * t) * zz); };
  }
  bounds(m = 0) { const s = this.ship, L = 34 + m, W = 12 + m; return [s.pos[0] - L, s.pos[0] + L, s.pos[2] - W, s.pos[2] + W]; }
  apply(dt) {
    if (!this.on) return; this.stations(); const g = this.gain;
    if (!this.own) this.deposit(this.sampler(3)); else { const o = this.own, f = this.sampler(o.dz), [a, b, c, d] = this.bounds(); o.P.fill(0); const i0 = Math.max(0, Math.floor((a - o.x0) / o.dx)), i1 = Math.min(o.nx, Math.ceil((b - o.x0) / o.dx)), j0 = Math.max(0, Math.floor((c - o.z0) / o.dz)), j1 = Math.min(o.nz, Math.ceil((d - o.z0) / o.dz)); for (let j = j0; j < j1; j++) for (let i = i0; i < i1; i++) o.P[j * o.nx + i] = g * f(o.x0 + (i + 0.5) * o.dx, o.z0 + (j + 0.5) * o.dz); o.smooth(); this.deposit((x, z) => o.at(o.P, x, z), 6); }
  }
  deposit(f, m = 0) { // one persistent source, re-aimed at the hull every step
    this.fn = f; const b = this.bounds(m); if (!this.src) this.src = this.water.addPressure((x, z) => this.fn(x, z), { x0: b[0], x1: b[1], z0: b[2], z1: b[3] }); const q = this.src; if (q) { q.x0 = b[0]; q.x1 = b[1]; q.z0 = b[2]; q.z1 = b[3]; }
  }
  advance(dt) { if (this.own) this.own.step(dt); }
}
