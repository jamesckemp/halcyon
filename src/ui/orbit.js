// Damped orbit camera with elevation/zoom limits that keep the lens outside the glass and above the desk.
import * as THREE from 'three';
import { sdOuterJS } from '../shared/bottle.js';
export function orbit(cam, el) {
  const s = { az: 6, el: 9, d: 430, tx: 32, ty: 8, tz: 0, fov: 28 }, g = { ...s }; const o = { s, g, idle: 0 };
  let soft = 0; let p = null; const ptrs = new Map(); let pinch = 0;
  el.addEventListener('pointerdown', e => { el.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]); p = { x: e.clientX, y: e.clientY, b: e.button || (e.shiftKey ? 2 : 0), t: performance.now() }; soft = 0; o.idle = 0; });
  el.addEventListener('pointermove', e => { if (!ptrs.has(e.pointerId)) return; const pr = ptrs.get(e.pointerId); const dx = e.clientX - pr[0], dy = e.clientY - pr[1]; ptrs.set(e.pointerId, [e.clientX, e.clientY]); o.idle = 0;
    if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; const L = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(pinch / L); pinch = L; pan(dx / 2, dy / 2); return; }
    if (p.b === 2) return pan(dx, dy); const k = .22 * Math.min(1, g.d / 300 + .15); g.az -= dx * k; g.el += dy * k * .8; });
  const up = e => { ptrs.delete(e.pointerId); pinch = 0; if (e.type === 'pointerup' && p && !ptrs.size && Math.hypot(e.clientX - p.x, e.clientY - p.y) < 5 && performance.now() - p.t < 400) o.onTap?.(e.clientX, e.clientY); }; el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up); el.addEventListener('contextmenu', e => e.preventDefault());
  const pan = (dx, dy) => { const u = 2 * g.d * Math.tan(g.fov * Math.PI / 360) / el.clientHeight, a = g.az * Math.PI / 180; g.tx -= dx * u * Math.cos(a); g.tz += dx * u * Math.sin(a); g.ty += dy * u; };
  const zoom = f => { g.d *= f; }; o.zoom = zoom;
  el.addEventListener('wheel', e => { e.preventDefault(); o.idle = 0; zoom(Math.exp(Math.max(-60, Math.min(60, e.deltaY)) * .0016)); }, { passive: false });
  o.go = v => { const w = { ...v }; if (w.az != null) { while (w.az - s.az > 180) w.az -= 360; while (w.az - s.az < -180) w.az += 360; } Object.assign(g, w); soft = 1; };
  o.jump = v => { Object.assign(g, v); Object.assign(s, g); };
  o.update = dt => { g.el = Math.min(62, Math.max(1.2, g.el)); g.d = Math.min(1100, Math.max(48, g.d)); g.tx = Math.min(110, Math.max(-60, g.tx)); g.ty = Math.min(46, Math.max(-14, g.ty)); g.tz = Math.min(24, Math.max(-24, g.tz)); soft *= Math.exp(-dt * .5); const k = 1 - Math.exp(-dt * (soft > .15 ? 1.9 : 7)); for (const n in g) s[n] += (g[n] - s[n]) * k;
    const a = s.az * Math.PI / 180, e = s.el * Math.PI / 180, dir = new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)), t = new THREE.Vector3(s.tx, s.ty, s.tz); let d = s.d; const c = new THREE.Vector3(); for (let i = 0; i < 60; i++) { c.copy(t).addScaledVector(dir, d); if (sdOuterJS(c.x, c.y, c.z) > 14) break; d += 3; } c.y = Math.max(c.y, -22);
    cam.position.copy(c); cam.fov = s.fov; cam.up.set(0, 1, 0); cam.lookAt(t); cam.updateProjectionMatrix(); };
  o.update(1); return o;
}
