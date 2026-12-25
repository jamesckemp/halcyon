import * as THREE from 'three';
import { Engine } from './render/engine.js';
import { WeatherFX } from './render/weatherfx.js';
import { WEATHER, WEATHER_ORDER } from './shared/weather.js';
import { orbit } from './ui/orbit.js';
import { Sound } from './ui/audio.js';
import { loadWorld } from './render/world.js';
import { makeSim, GRID } from './sim/bridge.js';
const $ = i => document.getElementById(i), Q = new URLSearchParams(location.search), shot = Q.has('shot');
const QUAL = {
  high: { msaa: 4, msaaRoom: 2, msaaMain: 2, pano: 4096, water: 1024, shadow: 4096, mesh: 256, bottleSeg: 224, refl: .5, photon: 1024, photonGrid: 360, dpr: 2, px: 3.2e6 },
  medium: { msaa: 4, msaaRoom: 0, msaaMain: 2, pano: 2048, water: 1024, shadow: 2048, mesh: 224, bottleSeg: 192, refl: .5, photon: 768, photonGrid: 260, dpr: 1.5, px: 3.2e6 },
  low: { msaa: 2, msaaRoom: 0, msaaMain: 0, pano: 2048, water: 512, shadow: 2048, mesh: 192, bottleSeg: 144, refl: .35, photon: 512, photonGrid: 180, dpr: 1, px: 1.5e6 } };
const mobile = matchMedia('(pointer: coarse)').matches; const quality = QUAL[Q.get('q')] || QUAL[mobile ? 'low' : 'high'];
if (Q.has('set')) Object.assign(quality, JSON.parse(Q.get('set'))); // dev override
const canvas = $('gl'); const load = (m, f) => { $('loadmsg').textContent = m; $('bar').firstChild.style.width = f * 100 + '%'; };
const lerp = (a, b, k) => a + (b - a) * k; const blendW = (a, b, k) => { for (const n in b) { if (typeof b[n] === 'number') a[n] = lerp(a[n], b[n], k); else if (n === 'light') for (const c in b.light) a.light[c] = a.light[c].map((v, i) => lerp(v, b.light[c][i], k)); else if (n === 'label') a.label = b.label; } };

async function boot() {
  let E; try { E = new Engine(canvas, { ...GRID, quality }); } catch (e) { load('This scene needs WebGL 2, which this browser did not provide.', 0); throw e; }
  const world = await loadWorld(E, load); load('Filling the sea', .94); const first = WEATHER[Q.get('w')] ? Q.get('w') : 'breeze'; const sim = await makeSim(E, world, { manual: shot, weather: first }); const fx = new WeatherFX(E), snd = new Sound(), ctl = orbit(E.cam, canvas);
  let name = first, W = structuredClone(WEATHER[name]), scale = 1; const st = { time: 0, first: true };
  const H = window.H = { hold: v => hold(v), E, sim, fx, ctl, THREE, world, get W() { return W; } };
  H.setWeather = (n, instant) => { name = n; if (instant) W = structuredClone(WEATHER[n]); sim.setWeather(WEATHER[n], instant); const i = WEATHER_ORDER.indexOf(n); $('needle').style.left = (i + .5) / 6 * 100 + '%'; const r = document.querySelector(`#scale input[value=${n}]`); if (r) r.checked = true; };
  const size = () => { let d = +(Q.get('dpr') || Math.min(devicePixelRatio, quality.dpr)); if (!shot) d *= Math.min(1, Math.sqrt(quality.px / (innerWidth * innerHeight * d * d))); d *= scale; E.resize(Math.max(2, Math.round(innerWidth * d)), Math.max(2, Math.round(innerHeight * d))); };
  addEventListener('resize', size); size();
  // interface
  $('scale').innerHTML = WEATHER_ORDER.map(k => `<label><input type="radio" name="w" value="${k}">${WEATHER[k].label}</label>`).join(''); $('scale').addEventListener('change', e => H.setWeather(e.target.value));
  const VIEWS = { Bottle: { az: 7, el: 8, d: 430, tx: 33, ty: 5, tz: 0 }, Ship: { az: 24, el: 6, d: 205, tx: 2, ty: 15, tz: 0 }, Deck: { az: 38, el: 24, d: 86, tx: 4, ty: 6, tz: 0 }, Waterline: { az: -14, el: 2.2, d: 120, tx: 6, ty: 2, tz: 4 } }; H.VIEWS = VIEWS;
  $('views').innerHTML = Object.keys(VIEWS).map(k => `<button data-v="${k}">${k}</button>`).join(''); $('views').addEventListener('click', e => { const v = VIEWS[e.target.dataset.v]; if (v) ctl.go(fit(v)); });
  const fit = v => { const a = innerWidth / innerHeight; return { ...v, d: Math.min(1100, v.d * Math.max(1, 1.5 / a)) }; };
  $('sound').onclick = () => { snd.on ? snd.stop() : snd.start(); $('sound').setAttribute('aria-pressed', snd.on); };
  let held = false; const hold = v => { held = v; sim.pause(v); $('hold').setAttribute('aria-pressed', v); }; $('hold').onclick = () => hold(!held); fx.onStrike = () => snd.thunder(.5 + Math.random());
  const ray = new THREE.Raycaster(); ctl.onTap = (x, y) => { ray.setFromCamera(new THREE.Vector2(x / innerWidth * 2 - 1, 1 - y / innerHeight * 2), E.cam); const h = ray.intersectObject(E.bottle)[0]; if (!h) return; snd.tap(); const p = h.point; sim.tap(Math.max(-60, Math.min(80, p.x)), Math.max(-30, Math.min(30, p.z * .92)), 1); };
  addEventListener('keydown', e => { if (e.metaKey || e.ctrlKey || e.altKey) return; const k = e.key; if (/^[1-6]$/.test(k)) H.setWeather(WEATHER_ORDER[k - 1]); else if (k === 'm') $('sound').click(); else if (k === 'h') hold(!held); else if (document.activeElement === canvas || document.activeElement === document.body) { const s = { ArrowLeft: [-6, 0], ArrowRight: [6, 0], ArrowUp: [0, 3], ArrowDown: [0, -3] }[k]; if (s) { ctl.g.az += s[0]; ctl.g.el += s[1]; e.preventDefault(); } else if (k === '+' || k === '=') ctl.zoom(.88); else if (k === '-') ctl.zoom(1.14); } });
  let idle = 0; const wake = () => { idle = 0; document.body.classList.remove('quiet'); }; for (const e of ['pointermove', 'pointerdown', 'keydown', 'wheel', 'focusin']) addEventListener(e, wake, { passive: true });
  ctl.jump(fit(VIEWS.Bottle)); H.setWeather(name, true);

  function frame(dt) {
    ctl.update(dt); if (!held) st.time += dt; const step = held ? 0 : dt; if (held) st.time += 0; blendW(W, WEATHER[name], 1 - Math.exp(-step / 1.7)); const f = sim.sample(st.time, step); if (!f) return;
    Object.assign(st, { dt: step, mix: f.mix, wind: f.wind, Hs: f.stats?.Hs ?? W.Hs, shipPos: f.pos, shipQuat: f.quat, shipSpeed: f.speed || 0, weather: W, reset: st.first, hold: held && !(H.fx.flash > .02) }); st.first = false;
    fx.update(st); if (f.spray?.length) fx.emit(f.spray, st.time); E.render(st); snd.update({ weather: W, wind: f.wind, rollRate: f.rollRate || 0, Hs: st.Hs, dist: ctl.s.d });
    H.f = f;
  }
  H.frame = frame; H.advance = async s => { if (sim.stub) { await sim.advance(Math.max(.5, s)); const n = Math.min(90, Math.max(8, s * 15 | 0)); for (let i = 0; i < n; i++) frame(1 / 30); return; } const n = Math.min(90, Math.max(8, Math.round(s * 30))); if (s > n / 30) await sim.advance(s - n / 30); for (let i = 0; i < n; i++) { await sim.advance(1 / 30); frame(1 / 30); } };
  let last = performance.now(), logT = 0, win = [], best = 99, holdT = 0; const FORCE = ['calm', 'light air', 'light breeze', 'gentle breeze', 'moderate breeze', 'fresh breeze', 'strong breeze', 'near gale', 'gale', 'strong gale', 'storm', 'violent storm', 'hurricane'];
  function loop(now) { requestAnimationFrame(loop); const raw = now - last; last = now; if (shot || document.hidden) return; const dt = Math.min(.1, raw / 1000); frame(dt); // hold the display's own refresh rate (120/144/165 Hz included): shed resolution when frames are missed, win it back when they are not
    win.push(Math.min(raw, 100)); if (win.length >= 90) { const v = win.sort((x, y) => x - y), typ = v[27], late = v.filter(x => x > typ * 1.45).length / v.length; win = []; // typ: the refresh interval when most frames land
      if (typ > 0 && now > 4000) { best = Math.min(best, typ); const miss = late > .12 || typ > best * 1.45; if (miss && scale > .6) { scale = Math.max(.6, scale * .9); holdT = now + 20000; size(); } else if (!miss && late < .02 && scale < 1 && now > holdT) { scale = Math.min(1, scale * 1.08); holdT = now + 6000; size(); } } }
    idle += dt; if (idle > 6 && !mobile) document.body.classList.add('quiet');
    if ((logT += dt) > .5 && H.f) { logT = 0; const s = Math.hypot(...H.f.wind), b = Math.min(12, Math.round((s / .836) ** (2 / 3))), roll = H.f.rollAmp; $('log').textContent = `${FORCE[b][0].toUpperCase() + FORCE[b].slice(1)}, seas ${st.Hs < .15 ? 'smooth' : st.Hs.toFixed(1) + ' m'}${roll > .6 ? `, rolling ${roll.toFixed(0)}°` : ''}`; } }
  load('Ready', 1); if (shot) document.body.classList.add('shot'); requestAnimationFrame(loop); $('veil').classList.add('done'); if (shot) { $('veil').style.display = 'none'; if (!Q.has('ui')) $('ui').style.display = 'none'; } H.ready = true;
}
boot();
