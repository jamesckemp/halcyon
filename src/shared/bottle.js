// Single source of truth for the bottle. All lengths in "ship metres" (u).
// Real bottle: 1 u = 1.1111 mm (scale 1:900). Axis along +X (neck at +X), Y up,
// still water level at y = 0, bottle axis at y = AXIS_Y, z = 0.
export const UNIT_TO_METRES = 1 / 900;
export const B = {
  AXIS_Y: 14,
  // inner surface
  R: 36, X_BASE: -68, HEEL: 9, X_SH0: 58, X_SH1: 98, R_NECK: 9.5, X_LIP: 142,
  // outer surface
  RO: 37.8, XO_BASE: -69.8, HEELO: 10.8, RO_NECK: 12.4, LIP0: 128, LIP1: 142, RO_LIP: 15.2,
  // punt (kick-up) of the base: dome pushed into the bottle
  PUNT_R: 23, PUNT_H: 9,
  CORK_X0: 112, CORK_X1: 150,
  DESK_Y: -32,
};
// the heels are superellipses: a circular arc would meet the straight wall with a jump in curvature, and glass shows every such jump as a cut
export const HEEL_P = 2.6; const heel = a => (1 - a ** HEEL_P) ** (1 / HEEL_P);
const smoother = t => { t = Math.min(1, Math.max(0, t)); return t * t * t * (t * (t * 6 - 15) + 10); };
/** inner radius of the side wall for x >= X_BASE + HEEL */
export function rInner(x) {
  if (x < B.X_BASE + B.HEEL) {
    const a = (B.X_BASE + B.HEEL - x) / B.HEEL;
    return a >= 1 ? 0 : B.R - B.HEEL + B.HEEL * heel(a);
  }
  return B.R + (B.R_NECK - B.R) * smoother((x - B.X_SH0) / (B.X_SH1 - B.X_SH0));
}
export function rOuter(x) {
  if (x < B.XO_BASE + B.HEELO) {
    const a = (B.XO_BASE + B.HEELO - x) / B.HEELO;
    return a >= 1 ? 0 : B.RO - B.HEELO + B.HEELO * heel(a);
  }
  let r = B.RO + (B.RO_NECK - B.RO) * smoother((x - B.X_SH0) / (B.X_SH1 - B.X_SH0));
  const w = smoother((x - (B.LIP0 - 2)) / 2.5) * (1 - 0.18 * smoother((x - (B.LIP1 - 3)) / 3));
  return r + (B.RO_LIP - B.RO_NECK) * w;
}
/** half-width of the water plane at height y (0 if dry) */
export function halfWidth(x, y = 0) {
  const r = rInner(x), h = y - B.AXIS_Y, q = r * r - h * h;
  return q > 0 ? Math.sqrt(q) : 0;
}
/** glass floor height under (x, z); returns NaN outside */
export function floorY(x, z) {
  const r = rInner(x), q = r * r - z * z;
  return q > 0 ? B.AXIS_Y - Math.sqrt(q) : NaN;
}
/** signed distance to the outer skin with its neck cord, cork and wax, used by the camera: the profile as a chain of short lines in (x, radius) */
let chain; const profile = () => { // flat list: x, radius, step in x, step in radius, 1 / length squared
  const P = [[B.XO_BASE, 0]], E = B.CORK_X1 + 2; for (let i = 0; i <= 8; i++) { const x = B.XO_BASE + B.HEELO * (1 - Math.cos(Math.PI / 16 * i)); P.push([x, i ? rOuter(x) : B.RO - B.HEELO]); } for (let x = B.X_SH0; x < 100; x += 2) P.push([x, rOuter(x)]);
  P.push([100, 17], [122, 17]); for (let x = 122; x <= B.X_LIP; x++) P.push([x, rOuter(x)]); P.push([E, 14], [E, 0]); return new Float64Array(P.slice(1).flatMap(([x, r], i) => { const [a, b] = P[i], u = x - a, v = r - b; return u || v ? [a, b, u, v, 1 / (u * u + v * v)] : []; })); };
export function sdOuterJS(x, y, z) {
  const P = chain ||= profile(), r = Math.sqrt((y - B.AXIS_Y) ** 2 + z * z); let m = 1e9, inside = false;
  for (let i = 0; i < P.length; i += 5) { const u = P[i + 2], v = P[i + 3], p = x - P[i], q = r - P[i + 1], k = Math.min(1, Math.max(0, (p * u + q * v) * P[i + 4])), a = p - u * k, b = q - v * k, d = a * a + b * b; if (d < m) m = d; if (p >= 0 && p < u && q * u < v * p) inside = true; }
  return inside ? -Math.sqrt(m) : Math.sqrt(m);
}
