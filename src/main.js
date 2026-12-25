import * as THREE from 'three';
import { Engine } from './render/engine.js';
import { WeatherFX } from './render/weatherfx.js';
import { WEATHER, WEATHER_ORDER } from './shared/weather.js';
import { orbit } from './ui/orbit.js';
import { Sound } from './ui/audio.js';
import { Turn } from './ui/turn.js';
import { Scaler, watchRefresh } from './ui/scaler.js';
import { Log } from './ui/log.js';
import { loadWorld } from './render/world.js';
import { makeSim, GRID } from './sim/bridge.js';
window.halcyonStarted = 1;
const $ = i => document.getElementById(i), Q = new URLSearchParams(location.search), shot = Q.has('shot'), own = (o, k) => k !== null && Object.hasOwn(o, k) ? o[k] : undefined;
const QUAL = {
  high: { msaa: 4, msaaRoom: 2, msaaMain: 2, pano: 4096, water: 1024, shadow: 4096, mesh: 256, bottleSeg: 224, refl: .5, photon: 1024, photonGrid: 360, dpr: 2, px: 3e6 },
  medium: { msaa: 4, msaaRoom: 0, msaaMain: 2, pano: 2048, water: 1024, shadow: 2048, mesh: 224, bottleSeg: 192, refl: .5, photon: 768, photonGrid: 260, dpr: 1.5, px: 3.2e6 },
  low: { msaa: 2, msaaRoom: 0, msaaMain: 2, pano: 2048, water: 512, shadow: 2048, mesh: 192, bottleSeg: 144, refl: .35, photon: 512, photonGrid: 180, dpr: 2, px: 1.5e6 } };
const mobile = matchMedia('(pointer: coarse)').matches; const quality = own(QUAL, Q.get('q')) || QUAL[!mobile ? 'high' : Math.min(screen.width, screen.height) >= 768 ? 'medium' : 'low'];
if (import.meta.env.DEV && Q.has('set')) Object.assign(quality, JSON.parse(Q.get('set'))); // for tools/, on the dev server only
const canvas = $('gl'); let shown = 0, stall = 0; const load = (m, f) => { $('loadmsg').textContent = m; shown = Math.max(shown, f); $('bar').firstChild.style.width = shown * 100 + '%'; clearTimeout(stall); if (f < .9) stall = setTimeout(() => curtain('The download has stopped.', 'Try again'), 30000); };
/** put the dark screen back up with a message, and a button to load the page again if asked */
const curtain = (msg, retry) => { $('veil').classList.remove('done'); $('veil').classList.add('back'); $('veil').style.display = ''; $('ui').inert = true; $('loadmsg').textContent = msg; $('bar').hidden = true; if (retry && !$('again')) { const b = document.createElement('button'); b.id = 'again'; b.textContent = retry; b.onclick = () => location.reload(); $('veil').append(b); b.focus(); } };
const KEEP = 'halcyon-view'; // where the lens was when the graphics context was lost

async function boot() {
  let E; try { E = new Engine(canvas, { ...GRID, quality }); } catch (e) { e.told = true; curtain('This scene needs WebGL 2, which this browser did not provide.'); throw e; } const refresh = watchRefresh();
  const world = await loadWorld(E, load); $('bar').className = 'slow'; load('Filling the sea', .97); const first = own(WEATHER, Q.get('w')) ? Q.get('w') : 'breeze'; const sim = await makeSim(E, world, { manual: shot, weather: first }); if (sim.stub && !Q.has('stub')) throw new Error('the physics worker did not start'); const fx = new WeatherFX(E), snd = new Sound(), ctl = orbit(E.cam, canvas, { bounds: world.room?.room?.bounds });
  let name = first, W = structuredClone(WEATHER[name]), scale = 1; let turn = new Turn(W), lost = false, scaler = new Scaler(); const st = { time: 0, first: true };
  const H = window.H = { hold: v => hold(v), E, sim, fx, ctl, THREE, world, get W() { return W; } };
  H.setWeather = (n, instant) => { name = n; if (instant) turn = new Turn(W = structuredClone(WEATHER[n])); scaler.fresh(false); sim.setWeather(WEATHER[n], instant); const i = WEATHER_ORDER.indexOf(n); $('needle').style.left = (i + .5) / 6 * 100 + '%'; const r = document.querySelector(`#scale input[value=${n}]`); if (r) { r.checked = true; if ($('scale').contains(document.activeElement)) r.focus({ preventScroll: true }); } };
  const size = () => { let d = Math.min(3, Math.max(.25, +Q.get('dpr') || Math.min(devicePixelRatio, quality.dpr))); if (!shot) d *= Math.min(1, Math.sqrt(quality.px / (innerWidth * innerHeight * d * d))); d *= scale; E.resize(Math.max(2, Math.round(innerWidth * d)), Math.max(2, Math.round(innerHeight * d))); };
  // a narrow window needs the lens further back; a resized or turned one keeps its framing, and gets it back exactly when turned back
  const narrow = () => Math.max(1, 1.5 * innerHeight / innerWidth); let slim = narrow(), full = 0, kept = 0; const reach = d => kept = Math.min(1100, Math.max(48, full = d));
  addEventListener('resize', () => { scaler.fresh(); scaler.clear(); size(); const n = narrow(), k = n / slim; slim = n; if (k !== 1) { ctl.g.d = reach((ctl.g.d === kept ? full : ctl.g.d) * k); ctl.s.d = Math.min(1100, Math.max(48, ctl.s.d * k)); } }); size();
  // interface
  $('scale').innerHTML = WEATHER_ORDER.map(k => `<label><input type="radio" name="w" value="${k}">${WEATHER[k].label}</label>`).join(''); let tell = 0; const choose = n => { if (held) hold(false); H.setWeather(n); tell = 12; }; $('scale').addEventListener('change', e => choose(e.target.value));
  const VIEWS = { Bottle: { az: 7, el: 8, d: 430, tx: 33, ty: 5, tz: 0 }, Ship: { az: 24, el: 6, d: 240, tx: 6, ty: 9, tz: 0 }, Deck: { az: 38, el: 24, d: 86, tx: 4, ty: 6, tz: 0 }, Waterline: { az: -14, el: 3.2, d: 135, tx: 6, ty: 9, tz: 4 } }; H.VIEWS = VIEWS;
  $('views').innerHTML = Object.keys(VIEWS).map(k => `<button data-v="${k}">${k}</button>`).join(''); $('views').addEventListener('click', e => { const v = VIEWS[e.target.dataset.v]; if (v) ctl.go(fit(v)); });
  const fit = v => ({ ...v, d: reach(v.d * narrow()) });
  $('sound').onclick = () => { snd.on ? snd.stop() : snd.start(); $('sound').setAttribute('aria-pressed', snd.on); };
  let held = false; const hold = v => { held = v; scaler.clear(); sim.pause(v || document.hidden); $('hold').setAttribute('aria-pressed', v); }; $('hold').onclick = () => hold(!held); fx.onStrike = () => snd.thunder(.5 + Math.random());
  const ray = new THREE.Raycaster(); ctl.onTap = (x, y) => { ray.setFromCamera(new THREE.Vector2(x / innerWidth * 2 - 1, 1 - y / innerHeight * 2), E.cam); const h = ray.intersectObject(E.bottle)[0]; if (!h) return; snd.tap(); const p = h.point; sim.tap(Math.max(-60, Math.min(80, p.x)), Math.max(-26, Math.min(26, p.z * .92)), 6, 4); };
  let byHand = false; addEventListener('pointerdown', () => { byHand = true; document.body.classList.add('byhand'); }, true);
  addEventListener('keydown', e => { if (e.metaKey || e.ctrlKey || e.altKey) return; const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (k === 'Tab') document.body.classList.remove('byhand'); if (byHand && /^([1-6mh+=-]|Arrow\w+)$/.test(k) && $('ui').contains(document.activeElement)) document.activeElement.blur(); byHand = false; // a control last clicked with the mouse gets no keyboard ring
    if (/^[1-6]$/.test(k)) choose(WEATHER_ORDER[k - 1]); else if (k === 'm') $('sound').click(); else if (k === 'h') hold(!held); else if (k === '+' || k === '=') ctl.zoom(.88); else if (k === '-') ctl.zoom(1.14); else if ((k === 'Enter' || k === ' ') && document.activeElement === canvas) { e.preventDefault(); if (!e.repeat) ctl.onTap(innerWidth / 2, innerHeight / 2); }
    else if (!(document.activeElement instanceof HTMLInputElement)) { const s = { ArrowLeft: [-6, 0], ArrowRight: [6, 0], ArrowUp: [0, 3], ArrowDown: [0, -3] }[k]; if (s) { ctl.g.az += s[0]; ctl.g.el += s[1]; e.preventDefault(); } } });
  let idle = 0; const wake = () => { idle = 0; document.body.classList.remove('quiet'); }; for (const e of ['pointermove', 'pointerdown', 'keydown', 'wheel', 'focusin']) addEventListener(e, wake, { passive: true });
  ctl.jump(fit(VIEWS.Bottle)); try { const v = JSON.parse(sessionStorage.getItem(KEEP)); sessionStorage.removeItem(KEEP); if (v) ctl.jump(v); } catch { /* storage may be blocked */ } H.setWeather(name, true);

  function frame(dt) {
    ctl.update(dt); const step = held ? 0 : dt; st.time += step; turn.step(WEATHER[name], step); const f = sim.sample(st.time, step); if (!f) return;
    Object.assign(st, { dt: step, mix: f.mix, wind: f.wind, Hs: f.stats?.Hs ?? W.Hs, shipPos: f.pos, shipQuat: f.quat, shipSpeed: f.speed || 0, weather: W, reset: st.first, hold: held }); st.first = false;
    fx.update(st); if (f.spray?.length) fx.emit(f.spray, st.time); E.render(st); snd.update({ weather: W, wind: f.wind, rollRate: f.rollRate || 0, Hs: st.Hs, dist: ctl.s.d, held });
    H.f = f;
  }
  H.frame = frame; H.advance = async s => { if (sim.stub) { await sim.advance(Math.max(.5, s)); const n = Math.min(90, Math.max(8, s * 15 | 0)); for (let i = 0; i < n; i++) frame(1 / 30); return; } const n = Math.min(90, Math.max(8, Math.round(s * 30))); if (s > n / 30) { await sim.advance(s - n / 30); st.time += s - n / 30; } for (let i = 0; i < n; i++) { await sim.advance(1 / 30); frame(1 / 30); } };
  let last = performance.now(); const log = new Log(t => { $('log').textContent = t; });
  function loop(now) { requestAnimationFrame(loop); const raw = now - last; last = now; if (shot || lost || document.hidden) return; const dt = Math.min(.1, raw / 1000); frame(dt);
    const k = now > 4000 && !held ? scaler.feed(raw, now) : 0; // a held picture costs more per frame on purpose, so it is not judged
    if (k) { scale = k; size(); }
    idle += dt; if (idle > 6 && !mobile) document.body.classList.add('quiet');
    if (H.f && !held) { if (tell > 0 && (tell -= dt) <= 0) $('news').textContent = `Turning to ${WEATHER[name].label}. Now: ${$('log').textContent}.`; log.step(dt, { mean: H.f.windMean ?? sim.raw?.curr?.wind.mean, speed: Math.hypot(...H.f.wind), Hs: st.Hs, roll: H.f.rollAmp || 0 }); } }
  // nobody is looking: stop the sea and the sound, and forget the timings from before
  const away = () => { const h = document.hidden; sim.pause(h || held); snd.sleep(h); if (!h) { last = performance.now(); scaler.clear(); } }; if (!shot) { document.addEventListener('visibilitychange', away); if (document.hidden) away(); }
  // a lost graphics context takes every one-time picture with it, so the page is loaded afresh, in the same weather and from the same place
  let rescue = 0; canvas.addEventListener('webglcontextlost', () => { lost = true; curtain('The picture was lost. Restoring it.'); sim.pause(true); snd.sleep(true); clearTimeout(rescue); rescue = setTimeout(() => { remember(); curtain('The picture was lost and has not come back.', 'Load it again'); }, 5000); });
  const remember = () => { Q.set('w', name); history.replaceState(null, '', '?' + Q); try { sessionStorage.setItem(KEEP, JSON.stringify(ctl.g)); } catch { /* storage may be blocked */ } }; canvas.addEventListener('webglcontextrestored', () => { remember(); location.reload(); });
  if (!shot) snd.prepare(); $('bar').className = ''; load('Ready', 1); if (shot) document.body.classList.add('shot'); scaler.native = refresh(); requestAnimationFrame(loop); $('ui').inert = false; $('veil').classList.remove('back'); $('veil').classList.add('done'); if (shot) { $('veil').style.display = 'none'; if (!Q.has('ui')) $('ui').style.display = 'none'; } H.ready = true;
}
boot().catch(e => { console.error(e); if (!e.told) curtain('The ship could not be loaded. Check your connection.', 'Try again'); });
