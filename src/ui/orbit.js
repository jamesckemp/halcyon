// Damped orbit camera with elevation/zoom limits that keep the lens outside the glass and above the desk.
import * as THREE from 'three';
import { sdOuterJS } from '../shared/bottle.js';
const still = matchMedia('(prefers-reduced-motion: reduce)');
// Things on the desk the lens must not enter are hopped over; the lamp, too tall for that, is passed on the bottle's side.
const LOW = ['books', 'compass', 'inkwell', 'spyglass', 'spectacles', 'logbook', 'magnifier'], ease = t => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); }, RAD = Math.PI / 180;
/** how far any glass or wood must stay from the lens, so that the corners of the near plane never cut into it */
export const clearance = (near, fov, aspect) => near * Math.sqrt(1 + Math.tan(fov * RAD / 2) ** 2 * (1 + aspect * aspect)) + 1;
/** Where the lens goes for a wanted view: outside the glass, clear of the desk's things. It depends on the view alone (no memory,
 *  no fixed steps) and is continuous in every part of it, so nothing can jump while turning, panning or zooming. */
export function placer(bounds) {
  const low = LOW.filter(k => bounds?.[k]).map(k => bounds[k]), W = bounds?.stand, L = bounds?.lamp_body, lamp = L && { x: (L[0][0] + L[1][0]) / 2, z: (L[0][2] + L[1][2]) / 2, r: Math.hypot(L[1][0] - L[0][0], L[1][2] - L[0][2]) / 2, top: (bounds.lamp_chimney || L)[1][1] };
  const box = ([a, b], x, y, z) => { const p = Math.max(a[0] - x, x - b[0]), q = Math.max(a[1] - y, y - b[1]), r = Math.max(a[2] - z, z - b[2]); return Math.hypot(Math.max(p, 0), Math.max(q, 0), Math.max(r, 0)) + Math.min(0, Math.max(p, q, r)); };
  const solid = (x, y, z) => { const g = sdOuterJS(x, y, z); return W ? Math.min(g, box(W, x, y, z)) : g; };
  // Out along the ray until R clear. A near miss counts too, the less the wider it misses, so that the way out of a grazing view
  // (down the neck) is begun in good time: the distance changes by at most TURN per radian.
  const TURN = 4, STEP = 1.5;
  const out = (t, u, d, R) => { let m = d, was = 0; for (let i = Math.floor(d / STEP), e; (e = i * STEP) < 260; i++) { const g = solid(t.x + u.x * e, t.y + u.y * e, t.z + u.z * e) - R; if (g > 0) { if (was < 0) m = Math.max(m, e - STEP * g / (g - was)); m = Math.max(m, e * Math.exp(-TURN * Math.asin(Math.min(1, g / e)))); } else m = Math.max(m, e); was = g; } return m; };
  // Seen past the lamp, the lens comes in to stand before it, over a wide angle. Zoomed out from there it first rises, then goes over the top.
  let rise = 0; const before = (t, u, d) => { rise = 0; if (!lamp) return d; const h = Math.hypot(u.x, u.z), lx = lamp.x - t.x, lz = lamp.z - t.z, l = Math.hypot(lx, lz), front = l - lamp.r - 24, past = d * h - l; rise = ease((past - 90) / 140); if (d * h <= front) return d;
    const turn = Math.acos(Math.max(-1, Math.min(1, (u.x * lx + u.z * lz) / (h * l)))) / RAD; const low = ease((lamp.top + 26 - t.y - u.y * d) / 60); rise = Math.max(rise, ease((1 - low) / .2)); return d + (front / h - d) * ease((75 - turn) / 60) * ease((460 - past) / 300) * low; };
  const hop = c => { let y = c.y; const over = (h, top, ramp, k = 1) => { if (h < 26 + ramp && c.y < top + 26) y = Math.max(y, c.y + (top + 26 - c.y) * k * ease((26 + ramp - h) / ramp)); }; for (const [a, b] of low) over(Math.hypot(Math.max(a[0] - c.x, 0, c.x - b[0]), Math.max(a[2] - c.z, 0, c.z - b[2])), b[1], 90); if (rise) over(Math.hypot(c.x - lamp.x, c.z - lamp.z) - lamp.r, lamp.top, 160, rise); return y; };
  const u = new THREE.Vector3();
  return (s, t, R, c) => { const a = s.az * RAD, e = s.el * RAD; u.set(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)); c.copy(t).addScaledVector(u, out(t, u, before(t, u, s.d), R));
    const y = hop(c); if (y > c.y) { c.y = y; const d = u.subVectors(c, t).length(); u.divideScalar(d); c.copy(t).addScaledVector(u, out(t, u, d, R)); } return c; };
}
export function orbit(cam, el, { bounds } = {}) {
  const s = { az: 6, el: 9, d: 430, tx: 32, ty: 8, tz: 0, fov: 28 }, g = { ...s }; const o = { s, g, idle: 0 };
  const place = placer(bounds), c = new THREE.Vector3(), t = new THREE.Vector3();
  let soft = 0; let p = null; const ptrs = new Map(); let pinch = 0;
  el.addEventListener('pointerdown', e => { el.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]); p = { x: e.clientX, y: e.clientY, b: e.button || (e.shiftKey ? 2 : 0), t: performance.now() }; soft = 0; o.idle = 0; });
  el.addEventListener('pointermove', e => { if (!ptrs.has(e.pointerId)) return; const pr = ptrs.get(e.pointerId); const dx = e.clientX - pr[0], dy = e.clientY - pr[1]; ptrs.set(e.pointerId, [e.clientX, e.clientY]); o.idle = 0;
    if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; const L = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(pinch / L); pinch = L; pan(dx / 2, dy / 2); return; }
    if (p.b === 2) return pan(dx, dy); const k = .22 * Math.min(1, g.d / 300 + .15); g.az -= dx * k; g.el += dy * k * .8; });
  const up = e => { ptrs.delete(e.pointerId); pinch = 0; if (e.type === 'pointerup' && p && !ptrs.size && Math.hypot(e.clientX - p.x, e.clientY - p.y) < 5 && performance.now() - p.t < 400) o.onTap?.(e.clientX, e.clientY); }; el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up); el.addEventListener('contextmenu', e => e.preventDefault());
  const pan = (dx, dy) => { const u = 2 * g.d * Math.tan(g.fov * Math.PI / 360) / el.clientHeight, a = g.az * Math.PI / 180; g.tx -= dx * u * Math.cos(a); g.tz += dx * u * Math.sin(a); g.ty += dy * u; };
  // each step starts from where the lens really is: the glass may hold it farther out than asked for, the lamp nearer
  const zoom = f => { const real = c.distanceTo(t); if (f < 1) g.d = Math.min(g.d, real); else if (real > s.d + .5) g.d = Math.max(g.d, real); g.d *= f; }; o.zoom = zoom;
  addEventListener('wheel', e => { e.preventDefault(); o.idle = 0; const lim = (v, m) => Math.max(-m, Math.min(m, v)); zoom(Math.exp(e.ctrlKey ? lim(e.deltaY * .008, .16) : lim(e.deltaY, 60) * .0016)); }, { passive: false }); // a trackpad pinch comes as ctrl + wheel with small steps
  let grip = 1; for (const n of ['gesturestart', 'gesturechange']) addEventListener(n, e => { e.preventDefault(); if (n === 'gesturechange' && !ptrs.size) zoom(grip / e.scale); grip = e.scale; }, { passive: false }); // the same in Safari
  o.go = v => { const w = { ...v }; if (w.az != null) { while (w.az - s.az > 180) w.az -= 360; while (w.az - s.az < -180) w.az += 360; } if (still.matches) return o.jump(w); Object.assign(g, w); soft = 1; };
  o.jump = v => { Object.assign(g, v); Object.assign(s, g); };
  o.update = dt => { g.el = Math.min(62, Math.max(1.2, g.el)); g.d = Math.min(1100, Math.max(48, g.d)); g.tx = Math.min(110, Math.max(-60, g.tx)); g.ty = Math.min(46, Math.max(-14, g.ty)); g.tz = Math.min(24, Math.max(-24, g.tz)); soft *= Math.exp(-dt * .5); const k = 1 - Math.exp(-dt * (soft > .15 ? 1.9 : 7)); for (const n in g) s[n] += (g[n] - s[n]) * k;
    place(s, t.set(s.tx, s.ty, s.tz), clearance(cam.near, s.fov, cam.aspect), c);
    cam.position.copy(c); cam.fov = s.fov; cam.up.set(0, 1, 0); cam.lookAt(t); cam.updateProjectionMatrix(); };
  o.update(1); return o;
}
