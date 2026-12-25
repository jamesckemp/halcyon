// Single source of truth for the bottle. All lengths in "ship metres" (u).
// Real bottle: 1 u = 1.1111 mm (scale 1:900). Axis along +X (neck at +X), Y up,
// still water level at y = 0, bottle axis at y = AXIS_Y, z = 0.
export const UNIT_TO_METRES = 1 / 900;
export const B = {
  AXIS_Y: 14,
  // inner surface
  R: 36, X_BASE: -68, HEEL: 9, X_SH0: 58, X_SH1: 98, R_NECK: 9.5, X_LIP: 142,
  // outer surface
  RO: 37.8, XO_BASE: -73, HEELO: 10.8, RO_NECK: 12.4, LIP0: 128, LIP1: 142, RO_LIP: 15.2,
  // punt (kick-up) of the base: dome pushed into the bottle
  PUNT_R: 23, PUNT_H: 9,
  CORK_X0: 112, CORK_X1: 150,
  DESK_Y: -32,
};
const smoother = t => { t = Math.min(1, Math.max(0, t)); return t * t * t * (t * (t * 6 - 15) + 10); };
/** inner radius of the side wall for x >= X_BASE + HEEL */
export function rInner(x) {
  if (x < B.X_BASE + B.HEEL) {
    const a = (B.X_BASE + B.HEEL - x) / B.HEEL;
    return a >= 1 ? 0 : B.R - B.HEEL + B.HEEL * Math.sqrt(1 - a * a);
  }
  return B.R + (B.R_NECK - B.R) * smoother((x - B.X_SH0) / (B.X_SH1 - B.X_SH0));
}
export function rOuter(x) {
  if (x < B.XO_BASE + B.HEELO) {
    const a = (B.XO_BASE + B.HEELO - x) / B.HEELO;
    return a >= 1 ? 0 : B.RO - B.HEELO + B.HEELO * Math.sqrt(1 - a * a);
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
/** signed distance (approx.) to the outer skin, used by the camera */
export function sdOuterJS(x, y, z) { const r = Math.hypot(y - B.AXIS_Y, z); if (x < B.XO_BASE) return Math.hypot(Math.max(0, r - B.RO), B.XO_BASE - x); if (x > B.X_LIP) return Math.hypot(Math.max(0, r - B.RO_LIP), x - B.X_LIP); return r - rOuter(x); }
