// Spray events: slamming of the flare and counter, seas breaking against the ship's side, seas running into the glass,
// and spindrift: water torn off breaking crests by a gale.
// An event is 7 floats [x, y, z, vx, vy, vz, amount]: world position (m), launch velocity (m/s), amount 0..1 (1 = about
// 2 m3 of water thrown). Every source uses the same layout. The buffer holds SPRAY_MAX events between two begin() calls
// (one frame); spindrift may only fill the first CREST_MAX of them, so there is always room for the slams.
import { clamp, rng } from './math.js';
import { B, halfWidth } from '../../shared/bottle.js';
export const SPRAY_STRIDE = 7, SPRAY_MAX = 224, CREST_MAX = 128;
const SCAN = 37, CREST_MIN = 0.25, GALE0 = 13, GALE1 = 24; // cells between two samples of the breaking field, threshold in it, wind (m/s) at which spindrift starts / is fully developed
// water thrown by the hull relative to the strip estimate of the jet alone (broken water and air, chosen by eye). In a
// following sea the full counter works all the time and would drown the picture, so most of the gain goes to bow and sides
const SLAM_BOW = 5, SLAM_STERN = 1.5, SLAM_SIDE = 3;
// one breaker must not take the whole budget: a patch of PATCH x PATCH metres throws at most PATCH_RATE events a second
const PATCH = 12, PATCH_RATE = 30, PATCH_N = 14;
export class Spray {
  constructor(seed = 1) {
    this.r = rng(seed * 97 + 3); this.buf = new Float32Array(SPRAY_STRIDE * SPRAY_MAX); this.count = 0; this.total = 0; this.last = null; this.v = [0, 0, 0];
    this.w = [0, 0, 0]; this.crestCount = 0; this.tokens = new Float32Array(PATCH_N * 6).fill(1); this.ring = []; const add = (x, z, nx, nz) => this.ring.push({ x, z, nx, nz, e: 0, hot: 0 }); // points just inside the glass along the waterline
    for (let i = 0; i <= 30; i++) { const x = -56 + i * (B.X_SH1 - 4 + 56) / 30, w = halfWidth(x) - 1.2, s = (halfWidth(x + 1) - halfWidth(x - 1)) / 2, l = Math.hypot(1, s); if (w < 3) continue; add(x, w, -s / l, 1 / l); add(x, -w, -s / l, -1 / l); }
    for (let i = 1; i < 10; i++) { const z = -26 + 52 * i / 10; add(-57, z, -1, 0); }
  }
  emit(x, y, z, vx, vy, vz, a) { if (this.count >= SPRAY_MAX || !(a > 0.004)) return; const o = this.count++ * SPRAY_STRIDE, b = this.buf; b[o] = x; b[o + 1] = y; b[o + 2] = z; b[o + 3] = vx; b[o + 4] = vy; b[o + 5] = vz; b[o + 6] = Math.min(1, a); this.total += a; }
  begin() { this.count = 0; }
  /** a large splash is several jets, each with its own launch velocity: f(amount) emits one of them */
  burst(a, f) { const k = Math.min(6, Math.ceil(a / 0.4)); for (let i = 0; i < k; i++) f(a / k); }
  /** spindrift: sample the breaking field evenly, climb from the breaking face to its crest and let the wind take the top off */
  crests(ship, water, wind) {
    const U = wind.U, gale = clamp((U - GALE0) / (GALE1 - GALE0), 0, 1); if (gale <= 0 || !water.brkActive || !water.cb) return;
    const tk = this.tokens; for (let i = 0; i < tk.length; i++) tk[i] = Math.min(3, tk[i] + PATCH_RATE / 60);
    const { nx, nz, dx, dz, x0, z0, eta, wet } = water, n = nx * nz, r = this.r, R = ship.R, w = this.w;
    for (let i = Math.floor(r() * SCAN); i < n; i += SCAN) {
      const a = water.brk[i]; if (!(a > 0) || wet && !wet[i]) continue; const b = Math.min(1, a * water.cb[i] / water.o.brkCsat); if (b < CREST_MIN || r() > gale) continue; // the breaking field without its limiter part (jets at the glass) if (this.count >= CREST_MAX) return;
      let c = i, q = i % nx, j = (i - q) / nx; for (let s = 0; s < 5; s++) { let m = c, mq = q, mj = j; for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) { const u = q + a, v = j + b; if (u < 0 || v < 0 || u >= nx || v >= nz) continue; const k = v * nx + u; if (eta[k] > eta[m]) { m = k; mq = u; mj = v; } } if (m === c) break; c = m; q = mq; j = mj; }
      const e = eta[c]; if (e < 0.4 || wet && !wet[c]) continue; const x = x0 + (q + r()) * dx, z = z0 + (j + r()) * dz;
      const X = x - ship.pos[0], Z = z - ship.pos[2], lx = R[0] * X + R[6] * Z, lz = R[2] * X + R[8] * Z; if (Math.abs(lx) < 32 && Math.abs(lz) < 6) continue; // the hull is there
      wind.sample(x, 10, z, w); const f = 0.5 + 0.3 * r(), vx = w[0] * f, vz = w[2] * f; if (Math.abs(z + 0.4 * vz) > halfWidth(x + 0.4 * vx, e) - 1) continue; // no room to leeward: it would be in the glass at once
      const d = halfWidth(x, e) - Math.abs(z); if (r() * 6 > d - 2 || r() * 14 > 70 - x) continue; // the swash along the glass and on the shoulder is no crest
      const t = Math.min(PATCH_N - 1, Math.floor((x - x0) / PATCH)) + PATCH_N * clamp(Math.floor((z - z0) / PATCH), 0, 5); if (tk[t] < 1) continue; tk[t]--;
      this.emit(x, e + 0.15, z, vx, 1 + 1.5 * r(), vz, (0.07 + 0.15 * b) * (0.6 + 0.8 * r())); this.crestCount++;
    }
  }
  step(dt, ship, water, wind) {
    const h = ship.hull, R = ship.R, r = this.r, wx = wind.U * wind.c, wz = wind.U * wind.s, n = h.ns; if (!this.last) this.last = new Float64Array(2 * n);
    for (let i = 0; i < n; i++) {
      const S = ship.sect[i], x = h.x[i], end = Math.abs(x) > 0.24 * ship.LWL, ry = S.wrel; // <0 : section entering the water
      const lev = clamp((S.eta - ship.pos[1] - R[3] * x), h.keel[i], h.deck[i]), b = Math.max(0.6, h.beam(i, lev)) / 2;
      for (let s = 0; s < 2; s++) {
        const sg = s ? -1 : 1, e = ship.etaS[2 * i + s], de = (e - this.last[2 * i + s]) / dt; this.last[2 * i + s] = e; if (S.imm < 0.4) continue;
        const px = ship.pos[0] + R[0] * x + R[1] * lev + R[2] * sg * b, pz = ship.pos[2] + R[6] * x + R[7] * lev + R[8] * sg * b, dry = ship.pos[1] + R[3] * x + R[4] * h.deck[i] + R[5] * sg * h.deckHalf[i] - e;
        const flare = (h.beam(i, lev + 0.8) - h.beam(i, lev)) / 1.6; // half-angle of the entering side
        const bow = x > 0, ry0 = bow ? 1.15 : 1.4; if (end && ry < -ry0 && S.imm > 0.3 * ship.d0[i] && flare > 0.05) {
          const q = -ry - ry0, a = 0.02 * q * q * (0.5 + 3 * flare) * h.dx[i]; if (r() < clamp(a * 25, 0.05, 0.9)) this.burst((bow ? SLAM_BOW : SLAM_STERN) * a * (1 + 2 * r()), a => { const vo = (-ry) * (0.9 + 0.9 * r()), vu = (-ry) * (bow ? 1 + 1.3 * r() : 0.7 + 1.1 * r()); this.emit(px, e + 0.15, pz, S.uw[0] * 0.5 + R[2] * sg * vo + 0.08 * wx + (r() - 0.5), vu, R[8] * sg * vo + 0.08 * wz + (r() - 0.5), a); });
        }
        // sea running up the side: water moving into the plating while the level climbs quickly
        const un = -(S.uw[2] - (ship.nu[2] - ship.nu[4] * x)) * sg; if (un > 1.1 && de > 1.2) { const a = 0.012 * (un - 0.8) * de * h.dx[i]; if (r() < clamp(a * 12, 0, 0.6)) this.burst(SLAM_SIDE * a * (0.6 + r()), a => this.emit(px, e + 0.2, pz, R[2] * sg * (0.5 + 1.2 * r()) + 0.1 * wx, de * (0.8 + 0.9 * r()) + 0.6 * un, R[8] * sg * (0.5 + 1.2 * r()) + 0.1 * wz, a)); }
        if (dry < 0 && r() < 0.5) this.emit(px, e, pz, S.uw[0] - R[2] * sg * 1.5, 1 + 2 * r(), -R[8] * sg * 1.5, 0.25 * Math.min(1, -dry)); // solid water over the rail
      }
    }
    this.crests(ship, water, wind);
    for (let k = this.tick = ((this.tick | 0) + 1) % 2; k < this.ring.length; k += 2) { // glass, every other point per step
      const g = this.ring[k], e = water.elevation(g.x, g.z), de = (e - g.e) / (2 * dt); g.e = e; g.hot -= dt; if (e < 0.25 || de < 1.0) continue; const o = water.velocity(g.x, Math.min(0, e), g.z, this.v) || this.v, un = o[0] * g.nx + o[2] * g.nz; const q = Math.max(0, un) + 0.6 * de; if (q < 1.7) continue;
      const a = 0.05 * (q - 1.5) * (q - 1.5) * Math.min(1.5, e); if (r() < clamp(a * 6, 0, 0.7)) this.emit(g.x, e + 0.2, g.z, -g.nx * (0.4 + 0.8 * r()) - g.nz * (r() - 0.5) * 2, q * (0.9 + 1.1 * r()), -g.nz * (0.4 + 0.8 * r()) + g.nx * (r() - 0.5) * 2, a * (0.5 + r()));
    }
  }
}
