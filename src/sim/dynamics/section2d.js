// Two-dimensional radiation problem of a ship section in deep water: added mass and wave damping in
// sway, heave and roll by a source distribution on the section contour (Frank close-fit method),
// with the exact free-surface Green function
//   G = ln r - ln r1 - 2 PV∫ e^{kY} cos kX /(k-nu) dk + 2 pi i e^{nu Y} cos nu X ,   time factor e^{i w t}.
// The principal-value integral is -Re[e^{-w} Ei(w)], w = -nu (Y + iX), evaluated from the power series of Ei.
import { G as GRAV } from './math.js';
const GAMMA = 0.5772156649015329;

// J(z) = PV∫_0^inf e^{kz}/(k-nu) dk , z = Y+iX, Y<0.  returns [Re, Im] of  e^{-w}(gamma + ln w + S(w)) = -J
const out = new Float64Array(2);
function minusJ(wr, wi) {
  let sr = GAMMA + 0.5 * Math.log(wr * wr + wi * wi), si = Math.atan2(wi, wr);
  let tr = 1, ti = 0;
  for (let n = 1; n < 80; n++) {
    const a = (tr * wr - ti * wi) / n, b = (tr * wi + ti * wr) / n;
    tr = a; ti = b; sr += a / n; si += b / n;
    if (a * a + b * b < 1e-26) break;
  }
  const e = Math.exp(-wr), c = Math.cos(wi), s = -Math.sin(wi); // e^{-w}
  out[0] = e * (c * sr - s * si); out[1] = e * (c * si + s * sr);
}

/** half: [[y,z]...] keel -> waterline (y<=0, z>=0). returns {ZZ,YY,RR,ZR} each {a,b} per unit length (rho=1).
 *  Roll moment is about the origin (waterline, centreline). amp: far-field wave amplitude per unit heave/sway motion */
export function sectionCoefficients(half, omega) {
  const nu = omega * omega / GRAV, N = half.length - 1;
  const xc = [], yc = [], nx = [], ny = [], ln = [], P = half.map(p => [p[1], Math.min(p[0], 0)]);
  for (let i = 0; i < N; i++) {
    const [x0, y0] = P[i], [x1, y1] = P[i + 1], l = Math.hypot(x1 - x0, y1 - y0) || 1e-9;
    ln.push(l); xc.push((x0 + x1) / 2); yc.push((y0 + y1) / 2);
    nx.push((y1 - y0) / l); ny.push(-(x1 - x0) / l); // outward (to the water) for keel->waterline on the +z side
  }
  // influence: potential and normal velocity at i from panel j on side sg (+1 real panel, -1 mirror panel)
  const g5 = [-0.7745966692414834, 0, 0.7745966692414834], w5 = [5 / 18, 8 / 18, 5 / 18];
  const infl = (i, j, sg, r) => {
    const X = xc[i], Y = yc[i]; let pr = 0, pi = 0, ur = 0, vr = 0, ui = 0, vi = 0;
    const ax = sg * P[j][0], ay = P[j][1], bx = sg * P[j + 1][0], by = P[j + 1][1], L = ln[j];
    // analytic integrals of ln r and its gradient, for the panel and for its image above the surface.
    for (let im = 0; im < 2; im++) {
      const y0 = im ? -ay : ay, y1 = im ? -by : by;
      const tx = (bx - ax) / L, ty = (y1 - y0) / L, dx = X - ax, dy = Y - y0;
      const s = dx * tx + dy * ty, n = -dx * ty + dy * tx; // local coordinates
      const s1 = s - L, r0 = s * s + n * n + 1e-18, r1 = s1 * s1 + n * n + 1e-18;
      const self = !im && sg > 0 && i === j;
      const th = self ? Math.PI : Math.atan2(n * L, n * n + s * s1); // angle subtended
      const us = 0.5 * Math.log(r0 / r1), un = self ? Math.PI : th;
      pr += 0.5 * (s * Math.log(r0) - s1 * Math.log(r1)) - L + n * (self ? 0 : th);
      // for the self term the outward side of the panel is chosen
      let nn = 1; if (self) nn = (-ty * nx[i] + tx * ny[i]) >= 0 ? 1 : -1;
      ur += us * tx - un * nn * ty; vr += us * ty + un * nn * tx;
    }
    // regular remainder: H - ( + 2 ln r1 ) , i.e. total = ln r + ln r1 + [ -2ReJ - 2 ln r1 ] + 2 pi i e cos
    for (let q = 0; q < 3; q++) {
      const t = 0.5 + 0.5 * g5[q], sx = ax + (bx - ax) * t, sy = ay + (by - ay) * t, wq = w5[q] * L;
      const Xr = X - sx, Yr = Math.min(Y + sy, -1e-6), r2 = Xr * Xr + Yr * Yr;
      minusJ(-nu * Yr, -nu * Xr); const jr = -out[0], ji = -out[1];
      pr += wq * (-2 * jr - Math.log(r2));
      // J' = -1/z + nu J ;  -1/z = -(Yr - iXr)/r2 ; dH/dY = -2Re J', dH/dX = 2 Im J' ; subtract grad(2 ln r1)=2(X,Y)/r2
      const dr = -Yr / r2 + nu * jr, di = Xr / r2 + nu * ji;
      vr += wq * (-2 * dr - 2 * Yr / r2); ur += wq * (2 * di - 2 * Xr / r2);
      const e = 2 * Math.PI * Math.exp(nu * Yr) * wq, c = Math.cos(nu * Xr), s = Math.sin(nu * Xr);
      pi += e * c; vi += e * nu * c; ui -= e * nu * s;
    }
    r[0] = pr; r[1] = pi; r[2] = ur * nx[i] + vr * ny[i]; r[3] = ui * nx[i] + vi * ny[i];
  };
  const res = {}, a = [0, 0, 0, 0], b = [0, 0, 0, 0];
  const Phi = [new Float64Array(N * N * 2), new Float64Array(N * N * 2)], Vel = [new Float64Array(N * N * 2), new Float64Array(N * N * 2)];
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
    infl(i, j, 1, a); infl(i, j, -1, b); const k = (i * N + j) * 2;
    for (let s = 0; s < 2; s++) { const f = s ? -1 : 1; Phi[s][k] = a[0] + f * b[0]; Phi[s][k + 1] = a[1] + f * b[1]; Vel[s][k] = a[2] + f * b[2]; Vel[s][k + 1] = a[3] + f * b[3]; }
  }
  const modes = { Y: { s: 0, n: i => ny[i] }, Z: { s: 1, n: i => nx[i] }, R: { s: 1, n: i => yc[i] * nx[i] - xc[i] * ny[i] } };
  const pot = {};
  for (const m in modes) {
    const { s, n } = modes[m], M = new Float64Array(4 * N * N), rhs = new Float64Array(2 * N);
    for (let i = 0; i < N; i++) { rhs[i] = n(i); for (let j = 0; j < N; j++) { const k = (i * N + j) * 2, r = Vel[s][k], q = Vel[s][k + 1]; M[i * 2 * N + j] = r; M[i * 2 * N + j + N] = -q; M[(i + N) * 2 * N + j] = q; M[(i + N) * 2 * N + j + N] = r; } }
    solve(M, rhs, 2 * N);
    const pr = new Float64Array(N), pi = new Float64Array(N);
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) { const k = (i * N + j) * 2; pr[i] += Phi[s][k] * rhs[j] - Phi[s][k + 1] * rhs[j + N]; pi[i] += Phi[s][k] * rhs[j + N] + Phi[s][k + 1] * rhs[j]; }
    // far field: 2 pi i e^{-i nu |X|} * integral sigma e^{nu Y} cos/sin
    let hr = 0, hi = 0;
    for (let j = 0; j < N; j++) { const e = Math.exp(nu * yc[j]) * ln[j] * 2 * (s ? Math.sin(nu * xc[j]) : Math.cos(nu * xc[j])); hr += rhs[j] * e; hi += rhs[j + N] * e; }
    pot[m] = { pr, pi, H: Math.hypot(hr, hi) * 2 * Math.PI };
  }
  const integ = (m, k) => { let ar = 0, br = 0; const n = modes[k].n; for (let i = 0; i < N; i++) { ar += pot[m].pr[i] * n(i) * ln[i]; br += pot[m].pi[i] * n(i) * ln[i]; } return { a: -2 * ar, b: 2 * omega * br }; };
  res.YY = integ('Y', 'Y'); res.ZZ = integ('Z', 'Z'); res.RR = integ('R', 'R'); res.ZR = integ('Z', 'R'); res.RZ = integ('R', 'Z');
  // wave amplitude / motion amplitude = w * |phi_far| / g * w
  res.ampY = omega * omega * pot.Y.H / GRAV; res.ampZ = omega * omega * pot.Z.H / GRAV; res.ampR = omega * omega * pot.R.H / GRAV;
  return res;
}
function solve(A, b, n) {
  for (let k = 0; k < n; k++) {
    let p = k, mx = Math.abs(A[k * n + k]);
    for (let i = k + 1; i < n; i++) { const v = Math.abs(A[i * n + k]); if (v > mx) { mx = v; p = i; } }
    if (p !== k) { for (let j = k; j < n; j++) { const t = A[k * n + j]; A[k * n + j] = A[p * n + j]; A[p * n + j] = t; } const t = b[k]; b[k] = b[p]; b[p] = t; }
    const d = 1 / A[k * n + k];
    for (let i = k + 1; i < n; i++) { const f = A[i * n + k] * d; if (f === 0) continue; for (let j = k + 1; j < n; j++) A[i * n + j] -= f * A[k * n + j]; b[i] -= f * b[k]; }
  }
  for (let i = n - 1; i >= 0; i--) { let s = b[i]; for (let j = i + 1; j < n; j++) s -= A[i * n + j] * b[j]; b[i] = s / A[i * n + i]; }
}
