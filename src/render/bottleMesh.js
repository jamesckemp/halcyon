import * as THREE from 'three';
import { B, HEEL_P, rOuter } from '../shared/bottle.js';
/** outer skin, revolved about the bottle axis (X) */
export function bottleGeometry(seg = 384) {
  const pts = []; const punt = r => r < B.PUNT_R ? B.PUNT_H * (1 - (r / B.PUNT_R) ** 2) ** 3 : 0;
  for (let i = 0; i <= 28; i++) { const r = (B.RO - B.HEELO) * i / 28; pts.push([B.XO_BASE + punt(r), r]); }
  for (let i = 1; i <= 32; i++) { const a = Math.PI / 2 * i / 32; pts.push([B.XO_BASE + B.HEELO - B.HEELO * Math.max(0, Math.cos(a)) ** (2 / HEEL_P), B.RO - B.HEELO + B.HEELO * Math.sin(a) ** (2 / HEEL_P)]); }
  for (let i = 1; i <= 3; i++) { const x = B.XO_BASE + B.HEELO + (B.X_SH0 - B.XO_BASE - B.HEELO) * i / 3; pts.push([x, rOuter(x)]); }
  for (let i = 1; i <= 56; i++) { const x = B.X_SH0 + (B.X_SH1 - B.X_SH0) * i / 56; pts.push([x, rOuter(x)]); }
  for (let i = 1; i <= 88; i++) { const x = B.X_SH1 + (B.X_LIP - B.X_SH1) * i / 88; pts.push([x, rOuter(x)]); }
  const rl = rOuter(B.X_LIP); for (let i = 1; i <= 12; i++) pts.push([B.X_LIP + .0, rl + (B.R_NECK - rl) * i / 12]);
  const pos = new Float32Array(pts.length * (seg + 1) * 3), idx = []; let k = 0;
  for (const [x, r] of pts) for (let j = 0; j <= seg; j++) { const a = j / seg * Math.PI * 2; pos[k++] = x; pos[k++] = B.AXIS_Y + r * Math.cos(a); pos[k++] = r * Math.sin(a); }
  for (let i = 0; i < pts.length - 1; i++) for (let j = 0; j < seg; j++) { const a = i * (seg + 1) + j, b = a + seg + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setIndex(idx); g.computeBoundingSphere(); return g;
}
