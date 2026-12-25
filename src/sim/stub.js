import * as THREE from 'three';
/** analytic stand-in for the solver, dev only */
export class StubSim {
  constructor(nx = 192, nz = 96) { this.nx = nx; this.nz = nz; this.field = new Float32Array(this.nx * this.nz * 4); this.pos = new THREE.Vector3(-4, 0, 0); this.quat = new THREE.Quaternion(); this.w = []; }
  set(W) { this.w = []; let s = 7; const R = () => (s = (s * 16807) % 2147483647) / 2147483647; const n = 26; for (let i = 0; i < n; i++) { const l = W.lambdaP * (.18 + 1.1 * R()), k = 6.283 / l, a = (W.windDir + (R() - .5) * 90) * Math.PI / 180; this.w.push([k * Math.cos(a), k * Math.sin(a), Math.sqrt(9.81 * k * Math.tanh(k * 16)), R() * 6.28, W.Hs / 4 * Math.sqrt(2 / n) * Math.min(1, l / W.lambdaP) ** 1.2 * 1.5]); } }
  h(x, z, t) { let e = 0; for (const [a, b, w, p, A] of this.w) e += A * Math.cos(a * x + b * z - w * t + p); return e; }
  step(t) { const f = this.field; for (let j = 0, i = 0; j < this.nz; j++) for (let q = 0; q < this.nx; q++, i += 4) { const x = -68 + (q + .5) * 156 / this.nx, z = -33.2 + (j + .5) * 66.4 / this.nz; let e = 0, u = 0, v = 0; for (const [a, b, w, p, A] of this.w) { const c = A * Math.cos(a * x + b * z - w * t + p), k = Math.hypot(a, b); e += c; u += c * w * a / k; v += c * w * b / k; } f[i] = e; f[i + 1] = u; f[i + 2] = v; f[i + 3] = Math.max(0, e * .0); } }
}
