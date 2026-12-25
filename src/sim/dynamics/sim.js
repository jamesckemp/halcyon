// The whole bottle: water + ship + rig + wind + spray on one fixed 1/60 s clock. No DOM, no worker API: used by the worker
// host and directly by the tests.
import { Ship } from './ship.js';
import { Rig } from './rig.js';
import { Wind } from './wind.js';
import { Spray, SPRAY_STRIDE } from './spray.js';
import { Coupling } from './coupling.js';
import { G, clamp } from './math.js';
import { WEATHER } from '../../shared/weather.js';
export const DT = 1 / 60, TILT_MAX = 0.4;
const now = () => (globalThis.performance ? performance.now() : 0);

export class Simulation {
  /** water: an instance with the src/sim/water API; options: {ship, rig:{substeps}, coupling: false | {gain}, sails: false} */
  constructor({ hydro, sails, water, seed = 1, nx, nz, weather = 'breeze', settle = true, options = {} }) {
    this.nx = nx ?? water.nx; this.nz = nz ?? water.nz; this.seed = seed; this.water = water; this.t = 0; this.tick = 0; this.o = { sails: true, ...options };
    this.ship = new Ship(hydro, options.ship); this.rig = new Rig(sails, { seed, ...options.rig }); this.wind = new Wind(seed); this.spray = new Spray(seed); this.coupling = new Coupling(this.ship, water, options.coupling === false ? { off: true } : options.coupling); this.setClearance(sails, hydro);
    this.stats = { Hs: 0, roll: 0, pitch: 0, yaw: 0, heave: 0, surge: 0, sway: 0, KE: 0, ms: 0, msWater: 0, msShip: 0, msSails: 0, clearance: 0, green: 0, slam: 0, faults: 0 }; this.fresh = true; this.gauge = [[34, 14], [34, -14], [-44, 13], [-44, -13], [12, 19], [12, -19], [-20, 20], [-20, -20]];
    this.setWeather(weather, true); if (settle) this.settle(typeof settle === 'number' ? settle : 8); else this.measure(0);
  }
  setClearance(js, hy = {}) { // everything that could touch the glass: yardarms, trucks, jibboom, booms, rail
    const p = Object.values(hy.mastTops || {}).map(q => q.slice()), T = js.clearance || js.extremes || []; for (const y of Object.values(js.yards || {})) for (const e of [-0.5, 0.5]) p.push(y.centre.map((c, a) => c + y.dir[a] * y.length * e)); for (const q of T) p.push(q.p || q); for (const s of this.rig.sails) { const K = s.K; if (K.head && !js.yards) { const a = K.head[0], b = K.head[K.head.length - 1]; for (const [u, v] of [[a, b], [b, a]]) p.push([u[0] + 0.05 * (u[0] - v[0]), u[1] + 0.05 * (u[1] - v[1]), u[2] + 0.05 * (u[2] - v[2])]); } else if (K.top) p.push(K.top, K.tack); if (K.clewP) p.push(K.clewP); }
    for (const f of this.rig.flags) p.push(f.def.hoist[0]); for (const m in this.rig.masts || {}) p.push(this.rig.masts[m].b); const h = this.ship.hull; for (const i of [0, 4, h.ns >> 1, h.ns - 5, h.ns - 1]) p.push([h.x[i], h.deck[i], h.deckHalf[i]], [h.x[i], h.deck[i], -h.deckHalf[i]]); this.ship.setClearancePoints(p);
  }
  setWeather(w, instant = false) {
    const p = typeof w === 'string' ? WEATHER[w] : w; if (!p) throw new Error('unknown weather ' + w); this.preset = p; this.wind.set(p, instant); this.rig.setWeather(p, instant); this.water.setSea?.({ Hs: p.Hs, lambdaP: p.lambdaP, windDir: p.windDir, spread: p.spread, windSpeed: p.windSpeed, instant }, instant);
    const k = 2 * Math.PI / p.lambdaP; this.omT = clamp(Math.sqrt(G * k * Math.tanh(22 * k)), 0.8, 1.6); if (instant) { this.fresh = true; this.om = this.omT; this.ship.setWaveFrequency(this.om); }
  }
  /** run in quickly: sea and ship first, canvas for the last seconds */
  settle(sec) { const n = Math.round(sec / DT), k = Math.min(n, Math.round(2.5 / DT)); for (let i = 0; i < n; i++) this.step(i >= n - k); this.t = 0; this.fresh = true; this.measure(0); this.spray.begin(); }
  /** watchdog: a sea that is not finite or stands more than 14 m high in a bottle of 22 m headroom has numerically failed */
  seaBroken() { const e = this.water.eta; if (!e) return false; for (let i = 0; i < e.length; i++) if (!(e[i] < 14 && e[i] > -14)) return true; return false; }
  /** last resort: start a fresh sea in the same state; counted in stats.faults so that it cannot pass unnoticed */
  rebuildSea() {
    this.stats.faults++; if (!this.o.remake || this.stats.faults > 20) return; const w = this.water = this.o.remake(), p = this.preset; w.setSea?.({ Hs: p.Hs, lambdaP: p.lambdaP, windDir: p.windDir, spread: p.spread, windSpeed: p.windSpeed, instant: true }, true);
    for (let i = 0; i < 360; i++) w.step(DT); const s = this.ship; this.coupling = new Coupling(s, w, this.o.coupling === false ? { off: true } : this.o.coupling); s.havePrev = false; if (![...s.pos, ...s.q, ...s.nu].every(Number.isFinite)) { s.pos = s.o.home.slice(); s.q = [0, 0, 0, 1]; s.nu.fill(0); s.nudot.fill(0); }
  }
  /** tap on the glass: strength 0..8 (x 3 kPa s at the centre), radius = standard radius of the pressure patch [m].
   *  In a calm 3 / 2.5 m raises a ring of 0.4 m, 6 / 4 m one of 0.6 m that is still 0.35 m high after 4 s */
  tap(x, z, strength = 1, radius = 2.5) { this.water.tap?.(x, z, clamp(strength, 0, 8), clamp(radius || 2.5, 1, 10)); }
  /** bottle acceleration, m/s2 at full scale. Limited to TILT_MAX: g/25 already heaps the sea 3 m high at the ends; approached within 0.6 s */
  tilt(ax, az) { const l = Math.hypot(ax, az), k = l > TILT_MAX ? TILT_MAX / l : 1; this.accT = [ax * k, az * k]; }

  step(canvas = true) {
    const dt = DT, { ship, rig, wind } = this, t0 = now(); let water = this.water;
    if (this.tick % 30 === 0 && Math.abs(this.om - this.omT) > 0.01) { this.om += (this.omT - this.om) * 0.12; ship.setWaveFrequency(this.om); }
    if (this.accT) { const a = ship.acc; for (let i = 0; i < 2; i++) a[i] += (this.accT[i] - a[i]) * dt / 0.6; water.setAcceleration?.(a[0], a[1]); }
    wind.step(dt); this.coupling.apply(dt); water.step(dt); if (this.tick % 6 === 0 && this.seaBroken()) { this.rebuildSea(); water = this.water; } this.coupling.advance(dt); const t1 = now();
    ship.wind.x = wind.U * wind.c; ship.wind.z = wind.U * wind.s; ship.step(dt, this.coupling.field); const t2 = now();
    if (canvas && this.o.sails) { const L = rig.step(dt, ship, wind), k = 0.25; for (let i = 0; i < 6; i++) ship.ext[i] += (L[i] - ship.ext[i]) * k; }
    const t3 = now(); this.spray.step(dt, ship, water, wind); this.t += dt; this.tick++;
    const s = this.stats, f = 0.04, e = ship.euler(); s.msWater += (t1 - t0 - s.msWater) * f; s.msShip += (t2 - t1 + now() - t3 - s.msShip) * f; s.msSails += (t3 - t2 - s.msSails) * f; s.ms = s.msWater + s.msShip + s.msSails;
    s.roll = e.roll; s.pitch = e.pitch; s.yaw = e.yaw; s.heave = ship.pos[1]; s.surge = ship.pos[0] - ship.o.home[0]; s.sway = ship.pos[2]; s.clearance = ship.clearance; s.green = ship.wetDeck; s.slam = ship.slamMax; s.KE = ship.kineticEnergy();
    if (this.tick % 6 === 0) this.measure(6 * dt);
  }
  /** significant wave height now: 4 x rms of the surface over the whole water plane, smoothed over 4 s, so that the log
   *  line, the light and the sound follow the sea they show (water.Hs, a 12 s mean of the ship's area, is the solver's own) */
  measure(dt) {
    const w = this.water, e = w.eta; let v = 0, n = 0; if (e) { const m = w.wet; for (let i = 0; i < e.length; i++) if (!m || m[i]) { v += e[i] * e[i]; n++; } } else for (const g of this.gauge) { const q = w.elevation(g[0], g[1]); v += q * q; n++; }
    const h = 4 * Math.sqrt(v / n), ok = Number.isFinite(h); this.stats.Hs = this.fresh || !ok ? h : this.stats.Hs + (h - this.stats.Hs) * (1 - Math.exp(-dt / 4)); this.fresh = !ok; // not finite: passed on, the page checks it
  }
  /** fills a frame made by makeFrame(); spray events accumulate since the last call */
  writeFrame(f) {
    const { ship, rig, wind } = this; f.t = this.t; this.water.exportField(f.field); const p = f.pose; for (let i = 0; i < 3; i++) p[i] = ship.pos[i]; for (let i = 0; i < 4; i++) p[3 + i] = ship.q[i]; const v = ship.velWorld(), w = ship.angVelWorld(), g = this.gv ||= [0, 0, 0]; for (let i = 0; i < 3; i++) { p[7 + i] = v[i]; p[10 + i] = w[i]; }
    wind.sample(ship.pos[0], 10, ship.pos[2], g); p[13] = g[0]; p[14] = g[2]; p[15] = Math.hypot(g[0], g[2]); p[16] = wind.U; p[17] = wind.dir; p[18] = rig.wet; p[19] = rig.frost;
    rig.writeVertices(f.sails); rig.table.forEach((e, i) => { f.sailState[2 * i] = e.set; f.sailState[2 * i + 1] = e.furled ? 1 : 0; }); f.spray.set(this.spray.buf.subarray(0, this.spray.count * SPRAY_STRIDE)); f.sprayCount = this.spray.count; this.spray.begin(); f.stats = { ...this.stats }; return f;
  }
  makeFrame() { return { t: 0, field: new Float32Array(this.nx * this.nz * 4), pose: new Float32Array(20), sails: new Float32Array(this.rig.length), sailState: new Float32Array(2 * this.rig.table.length), spray: new Float32Array(this.spray.buf.length), sprayCount: 0, stats: null }; }
}
