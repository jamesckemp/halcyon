// Spray events: slamming of the flare and counter, seas breaking against the ship's side, seas running into the glass.
// An event is {x,y,z, vx,vy,vz, amount}; world position and launch velocity (m, m/s), amount 0..1 (1 = about 2 m3 of water thrown).
import { clamp, rng } from './math.js';
import { B, halfWidth } from '../../shared/bottle.js';
export const SPRAY_STRIDE = 7, SPRAY_MAX = 96;
export class Spray {
  constructor(seed = 1) {
    this.r = rng(seed * 97 + 3); this.buf = new Float32Array(SPRAY_STRIDE * SPRAY_MAX); this.count = 0; this.total = 0; this.last = null; this.v = [0, 0, 0];
    this.ring = []; const add = (x, z, nx, nz) => this.ring.push({ x, z, nx, nz, e: 0, hot: 0 }); // points just inside the glass along the waterline
    for (let i = 0; i <= 30; i++) { const x = -56 + i * (B.X_SH1 - 4 + 56) / 30, w = halfWidth(x) - 1.2, s = (halfWidth(x + 1) - halfWidth(x - 1)) / 2, l = Math.hypot(1, s); if (w < 3) continue; add(x, w, -s / l, 1 / l); add(x, -w, -s / l, -1 / l); }
    for (let i = 1; i < 10; i++) { const z = -26 + 52 * i / 10; add(-57, z, -1, 0); }
  }
  emit(x, y, z, vx, vy, vz, a) { if (this.count >= SPRAY_MAX || !(a > 0.004)) return; const o = this.count++ * SPRAY_STRIDE, b = this.buf; b[o] = x; b[o + 1] = y; b[o + 2] = z; b[o + 3] = vx; b[o + 4] = vy; b[o + 5] = vz; b[o + 6] = Math.min(1, a); this.total += a; }
  begin() { this.count = 0; }
  step(dt, ship, water, wind) {
    const h = ship.hull, R = ship.R, r = this.r, wx = wind.U * wind.c, wz = wind.U * wind.s, n = h.ns; if (!this.last) this.last = new Float64Array(2 * n);
    for (let i = 0; i < n; i++) {
      const S = ship.sect[i], x = h.x[i], end = Math.abs(x) > 0.24 * ship.LWL, ry = S.wrel; // <0 : section entering the water
      const lev = clamp((S.eta - ship.pos[1] - R[3] * x), h.keel[i], h.deck[i]), b = Math.max(0.6, h.beam(i, lev)) / 2;
      for (let s = 0; s < 2; s++) {
        const sg = s ? -1 : 1, e = ship.etaS[2 * i + s], de = (e - this.last[2 * i + s]) / dt; this.last[2 * i + s] = e; if (S.imm < 0.4) continue;
        const px = ship.pos[0] + R[0] * x + R[1] * lev + R[2] * sg * b, pz = ship.pos[2] + R[6] * x + R[7] * lev + R[8] * sg * b, dry = ship.pos[1] + R[3] * x + R[4] * h.deck[i] + R[5] * sg * h.deckHalf[i] - e;
        const flare = (h.beam(i, lev + 0.8) - h.beam(i, lev)) / 1.6; // half-angle of the entering side
        if (end && ry < -1.4 && S.imm > 0.3 * ship.d0[i] && flare > 0.05) {
          const q = (-ry - 1.4), a = 0.02 * q * q * (0.5 + 3 * flare) * h.dx[i]; if (r() < clamp(a * 25, 0.05, 0.9)) { const vo = (-ry) * (0.9 + 0.9 * r()), vu = (-ry) * (0.7 + 1.1 * r()); this.emit(px, e + 0.15, pz, S.uw[0] * 0.5 + R[2] * sg * vo + 0.08 * wx + (r() - 0.5), vu, R[8] * sg * vo + 0.08 * wz + (r() - 0.5), a * (1 + 2 * r())); }
        }
        // sea running up the side: water moving into the plating while the level climbs quickly
        const un = -(S.uw[2] - (ship.nu[2] - ship.nu[4] * x)) * sg; if (un > 1.1 && de > 1.2) { const a = 0.012 * (un - 0.8) * de * h.dx[i]; if (r() < clamp(a * 12, 0, 0.6)) this.emit(px, e + 0.2, pz, R[2] * sg * (0.5 + 1.2 * r()) + 0.1 * wx, de * (0.8 + 0.9 * r()) + 0.6 * un, R[8] * sg * (0.5 + 1.2 * r()) + 0.1 * wz, a * (0.6 + r())); }
        if (dry < 0 && r() < 0.5) this.emit(px, e, pz, S.uw[0] - R[2] * sg * 1.5, 1 + 2 * r(), -R[8] * sg * 1.5, 0.25 * Math.min(1, -dry)); // solid water over the rail
      }
    }
    for (let k = this.tick = ((this.tick | 0) + 1) % 2; k < this.ring.length; k += 2) { // glass, every other point per step
      const g = this.ring[k], e = water.elevation(g.x, g.z), de = (e - g.e) / (2 * dt); g.e = e; g.hot -= dt; if (e < 0.25 || de < 1.0) continue; const o = water.velocity(g.x, Math.min(0, e), g.z, this.v) || this.v, un = o[0] * g.nx + o[2] * g.nz; const q = Math.max(0, un) + 0.6 * de; if (q < 1.7) continue;
      const a = 0.05 * (q - 1.5) * (q - 1.5) * Math.min(1.5, e); if (r() < clamp(a * 6, 0, 0.7)) this.emit(g.x, e + 0.2, g.z, -g.nx * (0.4 + 0.8 * r()) - g.nz * (r() - 0.5) * 2, q * (0.9 + 1.1 * r()), -g.nz * (0.4 + 0.8 * r()) + g.nx * (r() - 0.5) * 2, a * (0.5 + r()));
    }
  }
}
