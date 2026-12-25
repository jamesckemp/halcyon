// Connects the renderer to the physics worker. In development an analytic stand-in replaces it when it cannot start; in a
// production build makeSim() rejects instead, so that the page can say so.
import * as THREE from 'three';
import { StubSim } from './stub.js';
import { createSim } from './client.js';
import { buildSails } from '../render/world.js';
import { WEATHER } from '../shared/weather.js';

export const GRID = { nx: 192, nz: 96 };
const CORNER = { clewP: (e, t) => t === 'square' ? [0, 1] : [1, 1], clewS: () => [1, 1], clew: () => [1, 1], headP: () => [0, 0], headS: () => [1, 0], head: () => [0, 0], throat: () => [0, 0], peak: () => [1, 0], tack: () => [0, 1] };

export async function makeSim(E, world, { manual = false, weather = 'breeze' } = {}) {
  const ship = world?.ship; if (!ship?.hydro || !ship?.sails) return fallback(E, new Error('ship data missing (hydro.json, sails.json)'));
  const start = (w, seed) => createSim({ hydro: ship.hydro, sails: ship.sails, seed, ...GRID, weather: w, settle: 10, manual });
  let sim; try { sim = await start(weather, 11); } catch (e) { return fallback(E, e); }
  let last = WEATHER[weather], held = false;
  // cloth
  const verts = new Float32Array(sim.sailLength), index = sim.table.map(e => ({ ...e, offset: e.offset / 3 })), cloth = buildSails(E, index, ship.sails, sim.sailLength / 3);
  const at = Object.fromEntries(sim.table.map(e => [e.id, e])), defs = Object.fromEntries(ship.sails.sails.map(s => [s.id, s]));
  // running rigging made fast to sail corners: displacement of the corner from where the rigger tied it
  const ends = ship.corners.names.map((n, i) => { const [id, c] = n.split(':'), e = at[id], f = CORNER[c]; if (!e || !f) return null; const [u, v] = f(e, e.type), k = e.offset + 3 * (v * (e.nv - 1) * e.nu + u * (e.nu - 1)), r = defs[id]?.corners?.[c]; return { k, rest: r ? new THREE.Vector3(...r) : ship.corners.rest[i], out: ship.corners.vec[i] }; });
  const sound = f => Number.isFinite(f.ship.pos[1] + f.ship.quat[0] + f.stats.Hs + f.field[f.field.length >> 1]); let bad = false; const feed = f => { if (sound(f)) E.water.push(f.field); else if (!bad) { bad = true; console.error('[sim] diverged at t =', f.t); revive(); } };
  // a diverged solver is replaced by a fresh one; the last good picture stays up meanwhile
  let tries = 0; const revive = async () => { if (tries++ > 3) return; const old = sim; try { const n = await start(last, 11 + tries); sim = n; api.raw = n; bad = false; n.onFrame(feed); feed(n.curr); if (held) n.pause(true); } catch (e) { console.error('[sim] restart failed', e.message || e); } old.dispose(); };
  const pos = new THREE.Vector3(), quat = new THREE.Quaternion(), spray = []; let roll = 0, amp = 0, rate = 0, shown = '';
  const q = new THREE.Quaternion(), ax = new THREE.Vector3();
  const api = {
    raw: sim, cloth,
    setWeather(w, instant) { if (instant && last === w) return; last = w; sim.setWeather(w, { instant: !!instant, settle: 10 }); },
    pause(v) { held = v; sim.pause(v); }, tap(x, z, s, r) { sim.tap(x, z, s, r); }, tilt(a, b) { sim.tilt(a, b); }, advance: s => sim.advance(s),
    sample(_, dt) {
      const p = sim.sample(), f = sim.curr; if (!p || bad) return null; pos.fromArray(p.pos); quat.fromArray(p.quat);
      sim.sampleSails(verts, p.a); cloth.set(verts);
      const key = f.table.map(e => +e.furled).join(''); if (key !== shown) { shown = key; for (const [i, e] of f.table.entries()) { cloth.list[i].obj.mesh.visible = !e.furled; for (const o of ship.furled[e.id] || []) o.mesh.visible = e.furled; } }
      for (const e of ends) if (e) e.out.set(verts[e.k], verts[e.k + 1], verts[e.k + 2]).sub(e.rest);
      spray.length = 0; sim.drainSpray((x, y, z, vx, vy, vz, amount) => spray.push({ x, y, z, vx, vy, vz, amount }));
      // heel to leeward and its swing, for the log line and the creaking of the hull
      ax.set(0, 0, 1).applyQuaternion(quat); roll = Math.asin(Math.max(-1, Math.min(1, ax.y))) * 180 / Math.PI; rate = p.angVel[0]; amp = Math.max(Math.abs(roll), amp * Math.exp(-dt / 14));
      return { mix: p.a, wind: [f.wind.x, f.wind.z], windMean: f.wind.mean, windDir: f.wind.dir, windMeanV: [f.wind.mean * Math.cos(f.wind.dir), f.wind.mean * Math.sin(f.wind.dir)], pos, quat, speed: Math.hypot(p.vel[0], p.vel[2]), spray, stats: f.stats, rollRate: rate, rollAmp: amp, wet: f.wind.wet, frost: f.wind.frost };
    } };
  if (sim.prev) feed(sim.prev); feed(sim.curr); sim.onFrame(feed); return api;
}
function fallback(E, e) { if (!import.meta.env.DEV) throw e instanceof Error ? e : new Error(e?.message || 'the simulation could not start'); console.warn('physics worker failed, analytic stand-in in use:', e.message || e); return stub(E); }
function stub(E) {
  const s = new StubSim(E.water.nx, E.water.nz); let W = WEATHER.breeze, t = 0;
  return { stub: true, setWeather(w) { W = w; s.set(w); }, pause() {}, tap() {}, async advance(a) { t += a; }, sample(_, dt) { t += dt; s.step(t); E.water.push(s.field); E.water.push(s.field); const a = W.windDir * Math.PI / 180; return { mix: 1, wind: [W.windSpeed * Math.cos(a), W.windSpeed * Math.sin(a)], windMean: W.windSpeed, windDir: a, windMeanV: [W.windSpeed * Math.cos(a), W.windSpeed * Math.sin(a)], pos: s.pos, quat: s.quat, speed: 0, spray: [] }; } };
}
