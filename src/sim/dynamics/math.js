// Small allocation-free helpers. Vectors are plain arrays / typed arrays, quaternions are [x,y,z,w].
export const G = 9.80665, RHO_W = 1025, RHO_A = 1.225;
export const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
export const lerp = (a, b, t) => a + (b - a) * t;
export const smooth = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
export const smoother = t => { t = clamp(t, 0, 1); return t * t * t * (t * (t * 6 - 15) + 10); };

/** mulberry32: deterministic uniform generator */
export function rng(seed) {
  let a = (seed >>> 0) || 1;
  return () => {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** rotation matrix (row-major 3x3, body -> world) from quaternion */
export function quatToMat(q, m) {
  const x = q[0], y = q[1], z = q[2], w = q[3];
  m[0] = 1 - 2 * (y * y + z * z); m[1] = 2 * (x * y - z * w); m[2] = 2 * (x * z + y * w);
  m[3] = 2 * (x * y + z * w); m[4] = 1 - 2 * (x * x + z * z); m[5] = 2 * (y * z - x * w);
  m[6] = 2 * (x * z - y * w); m[7] = 2 * (y * z + x * w); m[8] = 1 - 2 * (x * x + y * y);
  return m;
}
export function quatNormalize(q) {
  const n = 1 / Math.hypot(q[0], q[1], q[2], q[3]);
  q[0] *= n; q[1] *= n; q[2] *= n; q[3] *= n; return q;
}
/** q <- q * exp(w dt / 2), w = angular velocity in BODY axes */
export function quatIntegrateBody(q, wx, wy, wz, dt) {
  const a = Math.hypot(wx, wy, wz) * dt * 0.5;
  const s = a < 1e-9 ? dt * 0.5 : Math.sin(a) / a * dt * 0.5, c = Math.cos(a);
  const bx = wx * s, by = wy * s, bz = wz * s, x = q[0], y = q[1], z = q[2], w = q[3];
  q[0] = w * bx + x * c + y * bz - z * by;
  q[1] = w * by - x * bz + y * c + z * bx;
  q[2] = w * bz + x * by - y * bx + z * c;
  q[3] = w * c - x * bx - y * by - z * bz;
  return quatNormalize(q);
}
/** yaw (about Y), pitch (about Z, + = bow up), roll (about X, + = starboard side down) : R = Ry Rz Rx */
export function quatFromEuler(yaw, pitch, roll, q = [0, 0, 0, 1]) {
  const cy = Math.cos(yaw / 2), sy = Math.sin(yaw / 2), cz = Math.cos(pitch / 2), sz = Math.sin(pitch / 2);
  const cx = Math.cos(roll / 2), sx = Math.sin(roll / 2);
  // qy*qz
  const ax = sy * sz, ay = sy * cz, az = cy * sz, aw = cy * cz;
  q[0] = aw * sx + ax * cx; q[1] = ay * cx + az * sx; q[2] = az * cx - ay * sx; q[3] = aw * cx - ax * sx;
  return q;
}
export function eulerFromMat(m) {
  return { yaw: Math.atan2(-m[6], m[0]), pitch: Math.asin(clamp(m[3], -1, 1)), roll: Math.atan2(-m[5], m[4]) };
}
export function slerp(a, b, t, out = [0, 0, 0, 1]) {
  let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], s = 1;
  if (d < 0) { d = -d; s = -1; }
  let u = 1 - t, v = t;
  if (d < 0.9995) { const th = Math.acos(d), si = 1 / Math.sin(th); u = Math.sin(u * th) * si; v = Math.sin(v * th) * si; }
  for (let i = 0; i < 4; i++) out[i] = a[i] * u + b[i] * s * v;
  return quatNormalize(out);
}
/** in-place dense solve A x = b, A row-major n*n (partial pivoting). Destroys A, result in b. */
export function solveDense(A, b, n) {
  for (let k = 0; k < n; k++) {
    let p = k, mx = Math.abs(A[k * n + k]);
    for (let i = k + 1; i < n; i++) { const v = Math.abs(A[i * n + k]); if (v > mx) { mx = v; p = i; } }
    if (p !== k) {
      for (let j = k; j < n; j++) { const t = A[k * n + j]; A[k * n + j] = A[p * n + j]; A[p * n + j] = t; }
      const t = b[k]; b[k] = b[p]; b[p] = t;
    }
    const d = 1 / A[k * n + k];
    for (let i = k + 1; i < n; i++) {
      const f = A[i * n + k] * d; if (f === 0) continue;
      for (let j = k + 1; j < n; j++) A[i * n + j] -= f * A[k * n + j];
      b[i] -= f * b[k];
    }
  }
  for (let i = n - 1; i >= 0; i--) {
    let s = b[i]; for (let j = i + 1; j < n; j++) s -= A[i * n + j] * b[j];
    b[i] = s / A[i * n + i];
  }
  return b;
}
