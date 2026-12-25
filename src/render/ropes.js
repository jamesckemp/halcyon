import * as THREE from 'three';
const COL = { tarred: [.035, .028, .022], manila: [.36, .27, .165], wire: [.10, .10, .10] };
export function ropesGeometry(json, cornerIndex) {
  const P = [], N = [], D = [], C = [], Y = [], I = []; let v = 0;
  for (const r of json.ropes) {
    const pts = r.points; if (pts.length < 2) continue; let s = 0; const L = [0]; for (let i = 1; i < pts.length; i++) L.push(s += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1], pts[i][2] - pts[i - 1][2]));
    const c = COL[r.color] || COL.tarred, j = .85 + .3 * Math.abs(Math.sin(v * 12.9898) * 43758.5453 % 1), dyn = r.dynamicEnd ? cornerIndex(r.dynamicEnd) : -1;
    for (let i = 0; i < pts.length; i++) { const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)], p = pts[i]; const l = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) || 1; const n = [p[0] + (b[0] - a[0]) / l, p[1] + (b[1] - a[1]) / l, p[2] + (b[2] - a[2]) / l];
      for (const sd of [-1, 1]) { P.push(...p); N.push(...n); D.push(sd, r.radius, L[i], s ? L[i] / s : 0); C.push(c[0] * j, c[1] * j, c[2] * j, 1); Y.push(dyn); }
      if (i) I.push(v - 2, v - 1, v, v - 1, v + 1, v); v += 2; }
  }
  const g = new THREE.BufferGeometry(); const A = (n, a, k) => g.setAttribute(n, new THREE.BufferAttribute(new Float32Array(a), k));
  A('position', P, 3); A('aNext', N, 3); A('aData', D, 4); A('aCol', C, 4); A('aDyn', Y, 1); g.setIndex(I); return g;
}
