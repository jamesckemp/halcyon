// Message protocol and real-time clock around Simulation. Platform free: post(msg, transfer), now() in ms, later(fn, ms).
//   in : init{assets:{hydro,sails}, seed, nx, nz, weather, options} | weather{preset, instant?} | tap{x,z,strength,radius} | tilt{ax,az}
//        pause{on} | timeScale{value} | advance{seconds, id} | recycle{frame} | debug{...}
//   out: ready{table, nx, nz, sailLength, sprayStride} | frame{frame, advanceId?} | error{message}
import { Simulation, DT } from './sim.js';
import { SPRAY_STRIDE } from './spray.js';
const transferOf = f => [f.field.buffer, f.pose.buffer, f.sails.buffer, f.sailState.buffer, f.spray.buffer];

export class Host {
  constructor({ post, now, later, makeWater }) { Object.assign(this, { post, now, later, makeWater }); this.pool = []; this.made = 0; this.paused = false; this.scale = 1; this.anchorSim = 0; this.anchorWall = 0; this.sim = null; this.running = false; this.queue = Promise.resolve(); }
  onMessage(m) { this.queue = this.queue.then(() => this.handle(m)).catch(e => this.post({ type: 'error', message: String(e && e.stack || e) })); return this.queue; }
  async handle(m) {
    const s = this.sim; if (!s && m.type !== 'init') return;
    switch (m.type) {
      case 'init': {
        const { hydro, sails } = m.assets, args = { seed: m.seed ?? 1, nx: m.nx, nz: m.nz, options: m.options || {} }, w = await this.makeWater(args); let k = 0;
        this.sim = new Simulation({ hydro, sails, ...w, seed: m.seed ?? 1, nx: m.nx ?? w.water.nx, nz: m.nz ?? w.water.nz, weather: m.weather || 'breeze', settle: m.settle ?? 8, options: { remake: () => { const r = this.makeWater({ ...args, seed: args.seed + 101 * ++k }); return r.water; }, ...m.options } });
        this.post({ type: 'ready', table: this.sim.rig.table.map(e => ({ ...e })), nx: this.sim.nx, nz: this.sim.nz, sailLength: this.sim.rig.length, sprayStride: SPRAY_STRIDE, domain: this.sim.water.domain || null, mass: this.sim.ship.m }); this.emit(true); this.reanchor(); this.running = true; if (!m.manual) this.tick(); break; }
      case 'weather': s.setWeather(m.preset, !!m.instant); if (m.instant) { s.settle(m.settle ?? 8); this.anchorSim = s.t; this.reanchor(); this.emit(true); } break;
      case 'tap': s.tap(m.x, m.z, m.strength ?? 1, m.radius); break;
      case 'tilt': s.tilt(m.ax || 0, m.az || 0); break;
      case 'pause': this.paused = m.on !== false; this.reanchor(); if (!this.paused && !this.ticking) this.tick(); break;
      case 'timeScale': this.scale = Math.max(0, Math.min(4, m.value)); this.reanchor(); break;
      case 'advance': { const n = Math.max(0, Math.round(m.seconds / DT)); for (let i = 0; i < n; i++) { if (i === n - 3) s.spray.begin(); s.step(); } this.emit(true, m.id); this.reanchor(); break; }
      case 'recycle': if (this.pool.length < 6 && m.frame.field.length) this.pool.push(m.frame); break;
    }
  }
  reanchor() { this.anchorWall = this.now(); if (this.sim) this.anchorSim = this.sim.t; }
  emit(force, advanceId) {
    let f = this.pool.pop(); if (!f) { if (this.made >= 5 && !force) return false; f = this.sim.makeFrame(); this.made++; }
    this.sim.writeFrame(f); this.post({ type: 'frame', frame: f, advanceId }, transferOf(f)); return true;
  }
  /** one pass of the clock: catch up with wall time by at most 3 steps, drop the rest (slow motion instead of a spiral) */
  pump() {
    if (this.paused || !this.sim || this.scale === 0) return 0; const target = this.anchorSim + (this.now() - this.anchorWall) / 1000 * this.scale; let n = 0; const cap = Math.max(3, Math.ceil(3 * this.scale));
    while (this.sim.t + DT * 0.5 < target && n < cap) { this.sim.step(); n++; } if (n) this.emit(false); if (target - this.sim.t > 4 * DT * Math.max(1, this.scale)) this.reanchor(); return n;
  }
  tick() { if (!this.running) return; this.ticking = true; this.pump(); const next = (this.sim.t + DT - this.anchorSim) / Math.max(0.05, this.scale) * 1000 - (this.now() - this.anchorWall); this.later(() => this.tick(), this.paused ? 30 : Math.max(0, Math.min(16, next))); }
}
