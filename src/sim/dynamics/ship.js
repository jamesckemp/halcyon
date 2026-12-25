// Six-degree-of-freedom ship in waves. SI units, full scale.
// State: position of the body origin (midship, design waterline, centreline) in the world, attitude quaternion,
// and the velocity nu = [u,v,w,p,q,r] in body axes at that origin.
//   (M_rb + A(t)) nudot = F_pressure(nonlinear FK + hydrostatic) + gravity + strip diffraction/radiation (relative motion)
//                       + slamming + viscous + mooring + wind , semi-implicit in A and in the linear damping.
import { G, RHO_W, RHO_A, clamp, quatToMat, quatIntegrateBody, quatFromEuler, eulerFromMat, solveDense } from './math.js';
import { Hull } from './hull.js';
import { rInner, B as BOTTLE } from '../../shared/bottle.js';

export const SHIP = {
  GM: 1.0,              // m, metacentric height wanted (sets KG)
  kxx: 0.385, kyy: 0.25, kzz: 0.25, // radii of gyration / beam, / LWL, / LWL (about the centre of gravity)
  home: [-4, 0, 0],
  mooringT: [42, 38, 46], // s, natural periods surge, sway, yaw
  mooringZeta: 0.16,
  stiffen: 3.5,         // m, offset at which the mooring stiffness has doubled
  windageX: 170, windageZ: 215, windageY: 14.5, // Cd*A of hull topsides, spars and rigging (m2) and its centre
};
const LV = [0, -1.6, -3.6, -6.4]; // depths at which the wave pressure is sampled

export class Ship {
  constructor(hydro, opts = {}) {
    const W = hydro.windage, sg = hydro.suggested, meas = {}; // measured values of the modelled ship replace the defaults
    if (sg?.GM) meas.GM = sg.GM; if (sg?.radiusOfGyration) { const k = sg.radiusOfGyration; meas.kxx = k.roll / hydro.B; meas.kyy = k.pitch / hydro.LWL; meas.kzz = k.yaw / hydro.LWL; }
    if (W?.topHamper) { const H = W.topHamper, hz = W.lateralAreaHull, tz = 0.8 * H.lateralArea, hx = 0.7 * W.frontalAreaHull, tx = 0.8 * H.frontalArea; Object.assign(meas, { windageZ: hz + tz, windageX: hx + tx, windageY: (hz * W.lateralCentroidHull[1] + tz * H.centroidY) / (hz + tz), windageYx: (hx * W.lateralCentroidHull[1] + tx * H.centroidY) / (hx + tx) }); } // Cd 1 for hull, 1.1 for ropes and spars less mutual shelter
    this.o = { ...SHIP, ...meas, ...opts };
    const h = this.hull = new Hull(hydro), n = h.ns;
    this.V0 = h.volume; this.m = RHO_W * h.volume;
    this.yG = h.KBy + h.BM - this.o.GM; this.xG = h.LCB;
    const LWL = hydro.LWL || 56, B = hydro.B || 10.6; this.LWL = LWL; this.B = B; this.T = hydro.T || 5.4;
    const m = this.m, c = [this.xG, this.yG, 0], Ix = m * (this.o.kxx * B) ** 2, Iy = m * (this.o.kzz * LWL) ** 2, Iz = m * (this.o.kyy * LWL) ** 2;
    this.I = [Ix + m * c[1] ** 2, Iy + m * c[0] ** 2, Iz + m * (c[0] ** 2 + c[1] ** 2)]; this.Ixy = -m * c[0] * c[1]; // about origin
    const M = this.Mrb = new Float64Array(36), S = (i, j, v) => { M[i * 6 + j] += v; if (i !== j) M[j * 6 + i] += v; };
    S(0, 0, m); S(1, 1, m); S(2, 2, m); S(3, 3, this.I[0]); S(4, 4, this.I[1]); S(5, 5, this.I[2]); S(3, 4, this.Ixy);
    S(0, 5, -m * c[1]); S(1, 5, m * c[0]); S(2, 3, m * c[1]); S(2, 4, -m * c[0]); // v = vO + w x c
    h.buildStrips(this.o.omegas); this.setWaveFrequency(1.3);
    // immersion-scaled section constants
    this.b0 = Float64Array.from({ length: n }, (_, i) => h.beam(i, 0)); this.d0 = Float64Array.from({ length: n }, (_, i) => Math.max(0, -h.keel[i]));
    this.sect = Array.from({ length: n }, () => ({ aY: 0, eta: 0, imm: 0, uw: [0, 0, 0], ua: [0, 0, 0], wrel: 0, slam: 0, free: 0 }));
    this.uPrev = new Float64Array(n * 3); this.havePrev = false; this.etaS = new Float64Array(n * 2); this.pd = new Float64Array(n * 2 * LV.length);
    this.pos = this.o.home.slice(); this.q = [0, 0, 0, 1]; this.R = quatToMat(this.q, new Float64Array(9)); this.nu = new Float64Array(6); this.nudot = new Float64Array(6);
    this.t = 0; this.A = new Float64Array(36); this.rhs = new Float64Array(6); this.F = new Float64Array(6); this.wind = { x: 0, z: 0, speed: 0 };
    this.ext = new Float64Array(6); // body-axes force and moment about the origin from the rig (N, N m)
    this.acc = [0, 0]; // acceleration of the bottle, m/s2; ship, sea and canvas feel its opposite
    this.damp = 1; this.waveOn = true;
    this.kM = [1.05 * m * (2 * Math.PI / this.o.mooringT[0]) ** 2, 1.9 * m * (2 * Math.PI / this.o.mooringT[1]) ** 2, 1.8 * this.I[1] * (2 * Math.PI / this.o.mooringT[2]) ** 2];
    this.cM = [2 * this.o.mooringZeta * Math.sqrt(this.kM[0] * 1.05 * m), 2 * this.o.mooringZeta * Math.sqrt(this.kM[1] * 1.9 * m), 2 * this.o.mooringZeta * Math.sqrt(this.kM[2] * 1.8 * this.I[1])];
    this.clear = [ // rig points for the glass clearance, body axes; replaced by real ones through setClearancePoints
      [0, 42, 0], [16, 40, 0], [-18, 36, 0], [47, 9, 0], [-37, 7, 0], [28, 4, 0], [-30, 4, 0]];
    this.F0 = new Float64Array(6); this.waterF = null; this.reactions = Array.from({ length: n }, () => ({ fy: 0, fz: 0 }));
    this.settle();
  }
  setWaveFrequency(w) { this.omega = w; this.c = this.hull.strips.at(clamp(w, 0.7, 1.7)); this.cR = this.hull.strips.at(0.8); }
  setClearancePoints(p) { this.clear = p; }
  /** exact static float (sinkage and trim are zero by construction, residual absorbed as ballast trim) */
  settle() { const F = this.hull.still(0); this.ballast = [this.m * G - F[1], this.m * G * this.xG - F[5]]; }

  step(dt, water) {
    const h = this.hull, n = h.ns, R = this.R, nu = this.nu, V = h.V, NP = h.np, st = h.stride, A = this.A, F = this.rhs, pos = this.pos;
    quatToMat(this.q, R); const rg = RHO_W * G;
    // --- sample the sea along the hull, two points across the beam
    for (let i = 0; i < n; i++) {
      const hb = Math.max(0.5, 0.36 * Math.max(this.b0[i], h.deckHalf[i]));
      for (let s = 0; s < 2; s++) {
        const lz = s ? -hb : hb, lx = h.x[i], X = pos[0] + R[0] * lx + R[2] * lz, Z = pos[2] + R[6] * lx + R[8] * lz, e = this.waveOn ? water.elevation(X, Z) : 0; this.etaS[2 * i + s] = e;
        const o = (2 * i + s) * 4; if (this.waveOn) for (let k = 0; k < 4; k++) this.pd[o + k] = (k ? water.pressure(X, LV[k], Z) : rg * e) - rg * e; else this.pd.fill(0, o, o + 4);
      }
    }
    // --- panel vertices: head below the local surface and total pressure (Wheeler-stretched)
    for (let i = 0; i < n; i++) {
      const e0 = this.etaS[2 * i], e1 = this.etaS[2 * i + 1], hb = Math.max(0.5, 0.36 * Math.max(this.b0[i], h.deckHalf[i])), em = (e0 + e1) / 2, es = (e0 - e1) / (2 * hb), o = i * st, p0 = 8 * i;
      for (let j = 0; j < st; j++) {
        const k = (o + j) * 3, x = V[k], y = V[k + 1], z = V[k + 2], yw = pos[1] + R[3] * x + R[4] * y + R[5] * z, f = clamp(z / hb, -1.6, 1.6), H = em + es * f * hb - yw; h.H[o + j] = H;
        if (H <= -1.5) { h.P[o + j] = rg * H; continue; }
        const d = H > 0 ? H : 0, w1 = 0.5 + 0.5 * f; let lv = 0; while (lv < 2 && -LV[lv + 1] < d) lv++; const t = Math.min(1.3, (d + LV[lv]) / (LV[lv] - LV[lv + 1]));
        const a = this.pd[p0 + lv] * w1 + this.pd[p0 + 4 + lv] * (1 - w1), b = this.pd[p0 + lv + 1] * w1 + this.pd[p0 + 5 + lv] * (1 - w1);
        h.P[o + j] = rg * H + a + (b - a) * t;
      }
    }
    F.set(h.integrate()); this.F0.set(F);
    // --- gravity, ballast, bottle acceleration
    const mg = this.m * G, gx = -R[3] * mg - (R[0] * this.acc[0] + R[6] * this.acc[1]) * this.m, gy = -R[4] * mg - (R[1] * this.acc[0] + R[7] * this.acc[1]) * this.m, gz = -R[5] * mg - (R[2] * this.acc[0] + R[8] * this.acc[1]) * this.m;
    F[0] += gx; F[1] += gy + this.ballast[0]; F[2] += gz; F[3] += this.yG * gz; F[4] += -this.xG * gz; F[5] += this.xG * gy - this.yG * gx + this.ballast[1];
    // --- rigid-body velocity terms
    { const [u, v, w, p, q, r] = nu, m = this.m, cx = this.xG, cy = this.yG, I = this.I;
      const wcz = p * cy - q * cx, wcx = -r * cy, wcy = r * cx; // w x c
      const ax = q * (w + wcz) - r * (v + wcy), ay = r * (u + wcx) - p * (w + wcz), az = p * (v + wcy) - q * (u + wcx);
      F[0] -= m * ax; F[1] -= m * ay; F[2] -= m * az;
      const vx = q * w - r * v, vy = r * u - p * w, vz = p * v - q * u; F[3] -= m * cy * vz; F[4] += m * cx * vz; F[5] -= m * (cx * vy - cy * vx);
      const Lx = I[0] * p + this.Ixy * q, Ly = this.Ixy * p + I[1] * q, Lz = I[2] * r; F[3] -= q * Lz - r * Ly; F[4] -= r * Lx - p * Lz; F[5] -= p * Ly - q * Lx; }
    // --- strips
    A.set(this.Mrb); const uw = [0, 0, 0], C = this.c, CR = this.cR, first = !this.havePrev; let wetDeck = 0, slamMax = 0;
    for (let i = 0; i < n; i++) {
      const S = this.sect[i], x = h.x[i], dx = h.dx[i], em = (this.etaS[2 * i] + this.etaS[2 * i + 1]) / 2, yo = pos[1] + R[3] * x;
      const lev = clamp((em - yo) / Math.max(0.3, R[4]), h.keel[i], h.deck[i]), b = h.beam(i, lev), d = Math.max(0, lev - h.keel[i]);
      S.eta = em; S.imm = d; S.free = yo + h.deck[i] * R[4] - Math.max(this.etaS[2 * i] - R[5] * -1 * 0, this.etaS[2 * i + 1]);
      // water motion at the effective depth of the section, turned into body axes
      const ye = Math.min(0, em) - 0.45 * d;
      if (this.waveOn && d > 0) { const X = pos[0] + R[0] * x + R[1] * -0.45 * d, Z = pos[2] + R[6] * x + R[7] * -0.45 * d; const o = water.velocity(X, ye, Z, uw); if (o && o !== uw) { uw[0] = o[0]; uw[1] = o[1]; uw[2] = o[2]; } } else { uw[0] = uw[1] = uw[2] = 0; }
      const ux = R[0] * uw[0] + R[3] * uw[1] + R[6] * uw[2], uy = R[1] * uw[0] + R[4] * uw[1] + R[7] * uw[2], uz = R[2] * uw[0] + R[5] * uw[1] + R[8] * uw[2], o3 = 3 * i;
      const fl = Math.min(1, dt / 0.03); // light smoothing of the finite-difference acceleration
      const ay = first ? 0 : (uy - this.uPrev[o3 + 1]) / dt, az = first ? 0 : (uz - this.uPrev[o3 + 2]) / dt; S.ua[1] += (clamp(ay, -9, 9) - S.ua[1]) * fl; S.ua[2] += (clamp(az, -9, 9) - S.ua[2]) * fl;
      this.uPrev[o3] = ux; this.uPrev[o3 + 1] = uy; this.uPrev[o3 + 2] = uz; S.uw[0] = ux; S.uw[1] = uy; S.uw[2] = uz;
      // coefficients follow the instantaneous immersed section
      const b0 = this.b0[i], d0 = this.d0[i], sb = b0 > 0.4 && C.aY[i] > 0 ? clamp((b / b0) ** 2, 0, 3) : 0, sd = d0 > 0.3 && C.aZ[i] > 0 ? clamp((d / d0) ** 2, 0, 2.5) : 0;
      const aY = sb ? C.aY[i] * sb : RHO_W * Math.PI / 8 * 0.7 * b * b, bY = (sb ? C.bY[i] * sb : 0) * this.damp, aZ = sd ? C.aZ[i] * sd : RHO_W * 0.5 * d * d, bZ = (sd ? C.bZ[i] * sd : 0) * this.damp;
      const aR = CR.aR[i] * sd, bR = CR.bR[i] * sd * this.damp, aC = C.aC[i] * sd, bC = C.bC[i] * sd * this.damp * Math.min(1, Math.sqrt(CR.bR[i] / Math.max(1, C.bR[i]))); // keeps the sway-roll damping matrix positive although roll uses its own frequency
      const vy = nu[1] + nu[5] * x, vz = nu[2] - nu[4] * x, p = nu[3], ry = vy - uy, rz = vz - uz;
      const aDot = first ? 0 : (aY - S.aY) / dt; S.aY = aY; const slam = aDot > 0 && ry < 0 ? -Math.min(aDot, 12 * aY + 4e3) * ry * dx : 0; S.slam = slam; S.wrel = ry; if (slam > slamMax) slamMax = slam;
      // viscous cross-flow drag at mid draught (hull, keel, deadwood and rudder)
      const yk = lev - 0.55 * d, rv = rz + p * yk, dz = -0.5 * RHO_W * 1.15 * d * rv * Math.abs(rv) * dx, dy = -0.5 * RHO_W * 0.7 * b * ry * Math.abs(ry) * dx;
      const fy = (aY * S.ua[1] - bY * ry) * dx + slam + dy, fz = (aZ * S.ua[2] - bZ * rz - bC * p) * dx + dz, mx = (aC * S.ua[2] - bC * rz - bR * p) * dx + yk * dz;
      F[1] += fy; F[2] += fz; F[3] += mx; F[4] -= x * fz; F[5] += x * fy;
      // implicit part: A + dt * B
      const AY = (aY + dt * bY) * dx, AZ = (aZ + dt * bZ) * dx, AR = (aR + dt * bR) * dx, AC = (aC + dt * bC) * dx;
      A[7] += AY; A[11] += AY * x; A[31] += AY * x; A[35] += AY * x * x;
      A[14] += AZ; A[16] -= AZ * x; A[26] -= AZ * x; A[28] += AZ * x * x; A[15] += AC; A[20] += AC; A[21] += AR; A[22] -= AC * x; A[27] -= AC * x;
      // reaction handed to the water (per station): what the hull does to the sea beyond the undisturbed wave
      this.reactions[i].fy = -(fy - dy); this.reactions[i].fz = -(fz - dz); if (S.free < 0) wetDeck += dx;
      this.reactions[i].ay = aY; this.reactions[i].az = aZ;
    }
    this.havePrev = true; this.wetDeck = wetDeck / this.LWL; this.slamMax = slamMax;
    A[0] += 0.04 * this.m; // surge added mass
    // --- surge resistance (friction + form), roll: linear + quadratic eddy/keel damping
    let ux = 0, wq = 0; for (let i = 0; i < n; i++) { const w = this.sect[i].imm * h.dx[i]; ux += this.sect[i].uw[0] * w; wq += w; } ux /= Math.max(1, wq);
    const ru = nu[0] - ux, S = 780; F[0] -= 0.5 * RHO_W * S * 0.009 * ru * Math.abs(ru) + 0.02 * this.m * 0.3 * nu[0];
    const p = nu[3], wn = 0.76, Ir = this.I[0] * 1.15, bl = 2 * 0.022 * wn * Ir, bq = 0.10 * Ir; F[3] -= bl * p + bq * p * Math.abs(p); A[21] += dt * (bl + 2 * bq * Math.abs(p));
    // --- mooring (world axes, at the waterline amidships), stiffening with offset
    { const dx = pos[0] - this.o.home[0], dz = pos[2] - this.o.home[2], r2 = (dx * dx + dz * dz) / this.o.stiffen ** 2, yaw = Math.atan2(-R[6], R[0]), k = this.kM, c = this.cM;
      const vx = R[0] * nu[0] + R[1] * nu[1] + R[2] * nu[2], vz = R[6] * nu[0] + R[7] * nu[1] + R[8] * nu[2];
      const fx = -k[0] * dx * (1 + r2) - c[0] * vx * (1 + Math.sqrt(r2)), fz = -k[1] * dz * (1 + r2) - c[1] * vz * (1 + Math.sqrt(r2)), my = -k[2] * yaw * (1 + (yaw / 0.12) ** 2) - c[2] * nu[4]; this.moor = [fx, fz, my];
      F[0] += R[0] * fx + R[6] * fz; F[1] += R[1] * fx + R[7] * fz; F[2] += R[2] * fx + R[8] * fz; F[4] += my; }
    // --- wind on hull, spars and rigging
    { const yW = this.o.windageY, yX = this.o.windageYx ?? yW, wx = R[0] * this.wind.x + R[6] * this.wind.z - (nu[0] - nu[5] * yX), wz = R[2] * this.wind.x + R[8] * this.wind.z - (nu[2] + nu[3] * yW), sp = Math.hypot(wx, wz), q = 0.5 * RHO_A * sp;
      const fx = q * wx * this.o.windageX, fz = q * wz * this.o.windageZ; F[0] += fx; F[2] += fz; F[3] += yW * fz; F[5] -= yX * fx; }
    for (let i = 0; i < 6; i++) F[i] += this.ext[i];
    // --- glass: last-resort fender, 1.2 m before contact
    this.clearance = 1e9;
    for (let i = 0; i < this.clear.length; i++) {
      const c = this.clear[i], X = pos[0] + R[0] * c[0] + R[1] * c[1] + R[2] * c[2], Y = pos[1] + R[3] * c[0] + R[4] * c[1] + R[5] * c[2] - BOTTLE.AXIS_Y, Z = pos[2] + R[6] * c[0] + R[7] * c[1] + R[8] * c[2], r = Math.hypot(Y, Z), g = Math.min(rInner(X) - r, X - (BOTTLE.X_BASE + BOTTLE.PUNT_H));
      if (g < this.clearance) { this.clearance = g; this.clearPoint = i; }
      if (g < 1.2) { const f = 4e5 * (1.2 - g), fy = -f * Y / r, fz = -f * Z / r, bx = R[3] * fy + R[6] * fz, by = R[4] * fy + R[7] * fz, bz = R[5] * fy + R[8] * fz; F[0] += bx; F[1] += by; F[2] += bz; F[3] += c[1] * bz - c[2] * by; F[4] += c[2] * bx - c[0] * bz; F[5] += c[0] * by - c[1] * bx; }
    }
    this.F.set(F);
    solveDense(A, F, 6);
    for (let i = 0; i < 6; i++) { this.nudot[i] = F[i]; nu[i] += F[i] * dt; }
    // --- kinematics
    const vx = nu[0], vy = nu[1], vz = nu[2]; for (let a = 0; a < 3; a++) pos[a] += (R[3 * a] * vx + R[3 * a + 1] * vy + R[3 * a + 2] * vz) * dt;
    quatIntegrateBody(this.q, nu[3], nu[4], nu[5], dt); quatToMat(this.q, R); this.t += dt;
  }
  euler() { return eulerFromMat(this.R); }
  setPose({ pos, yaw = 0, pitch = 0, roll = 0 }) { if (pos) this.pos = pos.slice(); quatFromEuler(yaw, pitch, roll, this.q); quatToMat(this.q, this.R); }
  velWorld(o = [0, 0, 0]) { const R = this.R, n = this.nu; for (let a = 0; a < 3; a++) o[a] = R[3 * a] * n[0] + R[3 * a + 1] * n[1] + R[3 * a + 2] * n[2]; return o; }
  angVelWorld(o = [0, 0, 0]) { const R = this.R, n = this.nu; for (let a = 0; a < 3; a++) o[a] = R[3 * a] * n[3] + R[3 * a + 1] * n[4] + R[3 * a + 2] * n[5]; return o; }
  kineticEnergy() { let e = 0; for (let i = 0; i < 6; i++) for (let j = 0; j < 6; j++) e += 0.5 * this.nu[i] * this.Mrb[6 * i + j] * this.nu[j]; return e; }
}
