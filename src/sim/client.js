// Main-thread side of the simulation. All quantities in ship metres / SI, world axes as in docs/CONTRACT.md.
//
//   const sim = await createSim({ hydro, sails, seed: 7, weather: 'breeze' });      // objects or URLs
//   sim.prev, sim.curr      the latest two frames, see Frame below
//   sim.sample()            interpolated ship pose at the display time, plus {a} = blend weight between prev and curr
//   sim.sampleSails(out,a)  interpolated cloth vertices (ship-local)
//   sim.setWeather(name|preset, {instant}) .tap(x,z,strength,radius) .tilt(ax,az) .pause(on) .timeScale(k) .dispose()
//   await sim.advance(seconds)   deterministic stepping while paused (screenshots)
//   sim.onFrame(cb) / sim.drainSpray(cb)   cb(x,y,z,vx,vy,vz,amount) once for every spray event since the last call:
//   position [m], launch velocity [m/s], amount 0..1 (1 = about 2 m3 of water); sources: hull, rail, glass and breaking crests in a gale
//
// Frame = { t, field: Float32Array(nx*nz*4) [eta,u,w,breaking], ship: {pos[3], quat[4] xyzw, vel[3], angVel[3]},
//           wind: {x, z, speed (gusty, 10 m), mean, dir (rad), wet 0..1, frost 0..1}, sails: Float32Array, table: [{id,type,group,mast,offset,nu,nv,set,furled}],
//           spray: Float32Array stride 7, sprayCount, stats {Hs: 4 x rms of the whole surface, 4 s smoothing, ...} }
import { slerp } from './dynamics/math.js';

const load = async a => (typeof a === 'string' || a instanceof URL ? (await fetch(a)).json() : a);
const wrap = (f, table) => { const p = f.pose; return { t: f.t, field: f.field, ship: { pos: p.subarray(0, 3), quat: p.subarray(3, 7), vel: p.subarray(7, 10), angVel: p.subarray(10, 13) }, wind: { x: p[13], z: p[14], speed: p[15], mean: p[16], dir: p[17], wet: p[18], frost: p[19] }, sails: f.sails, table: table.map((e, i) => ({ ...e, set: f.sailState[2 * i], furled: f.sailState[2 * i + 1] > 0.5 })), spray: f.spray, sprayCount: f.sprayCount, stats: f.stats, raw: f }; };

export async function createSim({ hydro, sails, seed = 1, nx, nz, weather = 'breeze', settle, manual = false, options = {}, worker } = {}) {
  const assets = { hydro: await load(hydro), sails: await load(sails) }, w = worker || new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
  const listeners = new Set(), waiting = new Map(); let id = 0, ready, fail, table = [], offset = null, scale = 1, paused = manual; const sprayQ = [];
  const sim = { prev: null, curr: null, table: [], nx: 0, nz: 0, worker: w, error: null };
  const recycle = f => { const r = f.raw, t = [r.field.buffer, r.pose.buffer, r.sails.buffer, r.sailState.buffer, r.spray.buffer]; w.postMessage({ type: 'recycle', frame: r }, t); };
  const onMsg = m => {
    if (m.type === 'ready') { table = m.table; Object.assign(sim, { table, nx: m.nx, nz: m.nz, domain: m.domain, sailLength: m.sailLength, mass: m.mass }); }
    else if (m.type === 'error') { sim.error = m.message; console.error('[sim]', m.message); fail?.(new Error(m.message)); }
    else if (m.type === 'frame') {
      const f = wrap(m.frame, table), old = sim.prev; if (f.sprayCount) sprayQ.push(f.spray.slice(0, f.sprayCount * 7)); if (sprayQ.length > 30) sprayQ.shift();
      sim.prev = sim.curr && f.t >= sim.curr.t && f.t - sim.curr.t < 0.5 ? sim.curr : null; const stale = sim.prev ? old : [old, sim.curr]; sim.curr = f; if (!sim.prev) offset = null;
      for (const s of [stale].flat()) if (s) recycle(s);
      const e = f.t - performance.now() / 1000 * scale; offset = offset === null ? e : e > offset ? offset + (e - offset) * 0.3 : offset + (e - offset) * 0.05; // follows the earliest arrivals, irons out jitter
      for (const c of listeners) c(f); if (m.advanceId !== undefined) { waiting.get(m.advanceId)?.(f); waiting.delete(m.advanceId); } if (ready) { ready(sim); ready = null; }
    }
  };
  if (w.addEventListener) { w.addEventListener('message', e => onMsg(e.data)); w.addEventListener('error', e => { sim.error = e.message; fail?.(e); }); } else w.on('message', onMsg);
  const send = (m, t) => w.postMessage(m, t);
  const pose = { pos: [0, 0, 0], quat: [0, 0, 0, 1], vel: [0, 0, 0], angVel: [0, 0, 0], a: 1, t: 0 };
  Object.assign(sim, {
    /** simulation time to display now: about one step behind the newest frame, so that both neighbours exist */
    time() { const c = sim.curr; if (!c) return 0; if (paused || offset === null || !sim.prev) return c.t; return Math.min(c.t, Math.max(sim.prev.t, performance.now() / 1000 * scale + offset - 1.25 / 60 * Math.max(1, scale))); },
    sample(t = sim.time()) {
      const c = sim.curr, p = sim.prev; if (!c) return null; const a = p && c.t > p.t ? Math.min(1, Math.max(0, (t - p.t) / (c.t - p.t))) : 1, A = (p || c).ship, B = c.ship; pose.a = a; pose.t = t;
      for (let i = 0; i < 3; i++) { pose.pos[i] = A.pos[i] + (B.pos[i] - A.pos[i]) * a; pose.vel[i] = A.vel[i] + (B.vel[i] - A.vel[i]) * a; pose.angVel[i] = A.angVel[i] + (B.angVel[i] - A.angVel[i]) * a; } slerp(A.quat, B.quat, a, pose.quat); return pose; },
    sampleSails(out, a = pose.a) { const c = sim.curr, p = sim.prev || c; if (!c) return out; const x = p.sails, y = c.sails; for (let i = 0; i < out.length; i++) out[i] = x[i] + (y[i] - x[i]) * a; return out; },
    drainSpray(cb) { let n = 0; for (const s of sprayQ) for (let o = 0; o < s.length; o += 7, n++) cb(s[o], s[o + 1], s[o + 2], s[o + 3], s[o + 4], s[o + 5], s[o + 6]); sprayQ.length = 0; return n; },
    onFrame(cb) { listeners.add(cb); return () => listeners.delete(cb); },
    setWeather(p, { instant = false, settle: st } = {}) { send({ type: 'weather', preset: p, instant, settle: st }); }, tap(x, z, strength = 1, radius) { send({ type: 'tap', x, z, strength, radius }); }, tilt(ax, az) { send({ type: 'tilt', ax, az }); },
    pause(on = true) { paused = on; offset = null; send({ type: 'pause', on }); }, timeScale(value) { scale = value; offset = null; send({ type: 'timeScale', value }); },
    advance(seconds) { const k = ++id; return new Promise(r => { waiting.set(k, r); send({ type: 'advance', seconds, id: k }); }); }, dispose() { w.terminate(); },
  });
  const p = new Promise((r, j) => { ready = r; fail = j; }); send({ type: 'init', assets, seed, nx, nz, weather, settle, manual, options }); await p; fail = null; if (manual) send({ type: 'pause', on: true }); return sim;
}
