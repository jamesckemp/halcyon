// Canvas as an XPBD cloth on a structured nu x nv grid (row j = 0 at the head, column i = 0 first corner of the head).
// Stretch along weft (rows) and warp (columns) is solved chain by chain with a direct tridiagonal solve of the XPBD
// system (cf. Deul et al. 2018 for rods), so a whole cloth of canvas is inextensible in one pass; shear and bending are
// ordinary compliant XPBD constraints. Everything is in ship-local coordinates; the ship's motion enters as inertial forces.
import { RHO_A } from './math.js';
const cE = new Float64Array(64), cD = new Float64Array(64), nxE = new Float64Array(64), nyE = new Float64Array(64), nzE = new Float64Array(64), lam = new Float64Array(64);

export class Cloth {
  /** rest: Float64Array(nu*nv*3) reference surface; slack: {weft(u,v), warp(u,v)} extra length factors */
  constructor({ nu, nv, rest, slackU = () => 0, slackV = () => 0, sigma = 0.9, added = 2, EA = [3.2e5, 4.2e5], GA = 1.2e4, D = 2, ropeU = 6, ropeV = 6, ropeFoot = ropeU, compress = 40 }) {
    this.nu = nu; this.nv = nv; const n = this.n = nu * nv; this.x = Float64Array.from(rest); this.p = Float64Array.from(rest); this.v = new Float64Array(3 * n); this.f = new Float64Array(3 * n);
    this.rest = Float64Array.from(rest); this.wind = new Float64Array(3 * n); this.pn = new Float64Array(n).fill(1); this.w = new Float64Array(n); this.m = new Float64Array(n); this.area = new Float64Array(n); this.pin = new Uint8Array(n);
    this.sigma = sigma; this.added = added; this.D = D; this.D0 = D; this.EA = EA; this.compress = compress; this.Fsum = new Float64Array(6);
    const d = (a, b) => Math.hypot(rest[3 * a] - rest[3 * b], rest[3 * a + 1] - rest[3 * b + 1], rest[3 * a + 2] - rest[3 * b + 2]);
    this.LU = new Float64Array(n); this.LV = new Float64Array(n); this.aU = new Float64Array(n); this.aV = new Float64Array(n);
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const k = j * nu + i, u = i / (nu - 1), v = j / (nv - 1);
      if (i < nu - 1) this.LU[k] = Math.max(1e-3, d(k, k + 1) * (1 + slackU((i + 0.5) / (nu - 1), v))); if (j < nv - 1) this.LV[k] = Math.max(1e-3, d(k, k + nu) * (1 + slackV(u, (j + 0.5) / (nv - 1)))); }
    // cells: area, shear diagonals from the local metric (angle of the flat cut, slackened sides)
    const nc = (nu - 1) * (nv - 1); this.D1 = new Float64Array(nc); this.D2 = new Float64Array(nc); this.aS = new Float64Array(nc); this.restArea = 0;
    for (let j = 0, c = 0; j < nv - 1; j++) for (let i = 0; i < nu - 1; i++, c++) {
      const k = j * nu + i, a0 = this.LU[k], a1 = this.LU[k + nu], b0 = this.LV[k], b1 = this.LV[k + 1], fl = d(k, k + 1), gl = d(k, k + nu), e1 = d(k, k + nu + 1), e2 = d(k + 1, k + nu);
      const cs = fl > 1e-4 && gl > 1e-4 ? (e1 * e1 - e2 * e2) / (2 * (fl + d(k + nu, k + nu + 1)) * 0.5 * (gl + d(k + 1, k + nu + 1))) : 0, a = (a0 + a1) / 2, b = (b0 + b1) / 2, ca = Math.max(-0.9, Math.min(0.9, cs * 1));
      // diagonals of the flat patch, lengthened by the slack of the sides they span
      const fa = a / Math.max(1e-6, (fl + d(k + nu, k + nu + 1)) / 2), fb = b / Math.max(1e-6, (gl + d(k + 1, k + nu + 1)) / 2), fm = Math.sqrt((fa * fa * a * a + fb * fb * b * b) / (a * a + b * b)); this.D1[c] = e1 * fm; this.D2[c] = e2 * fm;
      const A = a * b * Math.sqrt(1 - ca * ca); this.restArea += A; for (const q of [k, k + 1, k + nu, k + nu + 1]) this.area[q] += A / 4;
      this.aS[c] = (this.D1[c] * this.D1[c]) / Math.max(1e-6, GA * Math.max(A, 1e-4)); // 1/k of a diagonal
    }
    const wmin = 0.02; for (let k = 0; k < n; k++) { if (this.area[k] < wmin) this.area[k] = wmin; }
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const k = j * nu + i, hv = j ? (j < nv - 1 ? (this.LV[k] + this.LV[k - nu]) / 2 : this.LV[k - nu] / 2) : this.LV[k] / 2, hu = i ? (i < nu - 1 ? (this.LU[k] + this.LU[k - 1]) / 2 : this.LU[k - 1] / 2) : this.LU[k] / 2;
      this.aU[k] = this.LU[k] / (EA[0] * Math.max(hv, 0.05) * (j === 0 ? ropeU : j === nv - 1 ? ropeFoot : 1)); this.aV[k] = this.LV[k] / (EA[1] * Math.max(hu, 0.05) * (i === 0 || i === nu - 1 ? ropeV : 1)); }
    this.bU = new Float64Array(n); this.bV = new Float64Array(n); this.setBending(D); this.setMass(sigma, added);
    this.lines = []; this.caps = []; this.pre = 1; this.drag = 0.02; this.visc = 0.25; this.gather = null; this.buildChains();
  }
  setBending(D) { this.D = D; const { nu, nv } = this; for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const k = j * nu + i; if (i > 0 && i < nu - 1) { const h = (this.LU[k] + this.LU[k - 1]) / 2; this.bU[k] = h ** 4 / (D * Math.max(1e-3, this.area[k])); } if (j > 0 && j < nv - 1) { const h = (this.LV[k] + this.LV[k - nu]) / 2; this.bV[k] = h ** 4 / (D * Math.max(1e-3, this.area[k])); } } }
  setMass(sigma, added) { this.sigma = sigma; this.added = added; for (let k = 0; k < this.n; k++) { this.m[k] = this.area[k] * (sigma + added); this.w[k] = this.pin[k] ? 0 : 1 / this.m[k]; } }
  setPin(k, on) { this.pin[k] = on ? 1 : 0; this.w[k] = on ? 0 : 1 / this.m[k]; }

  /** direct XPBD solve of one chain of edges. c: {v: vertex indices, L: rest lengths, a: compliances, rope: per edge, line object or null} */
  chain(c, dt2) {
    const x = this.x, w = this.w, cf = this.compress, V = c.v, Le = c.L, al = c.a, n = V.length, i2 = 1 / dt2; let k = V[0], ax = x[3 * k], ay = x[3 * k + 1], az = x[3 * k + 2], wa = w[k], pd = 0, pl = 0;
    for (let e = 0; e < n - 1; e++) { // forward elimination
      const b = V[e + 1], bx = x[3 * b], by = x[3 * b + 1], bz = x[3 * b + 2], wb = w[b]; let dx = bx - ax, dy = by - ay, dz = bz - az; const l = Math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-12, il = 1 / l; dx *= il; dy *= il; dz *= il;
      let L = Le[e], C = l - L, ad; if (L < 0) { const r = c.rope[e]; C = r.on ? l - r.L : -1; ad = C > 0 ? r.al / dt2 : 1e9; if (C < 0) C = 0; } else { if (C < -0.12 * L) C = -0.12 * L; ad = al[e] * i2; if (C < 0) { const t = C < -0.006 * L ? 1 : -C / (0.006 * L); ad += t * (ad * cf + 0.6 * (wa + wb)); } }
      let diag = wa + wb + ad + 1e-9, rhs = -C;
      if (e) { const off = -wa * (dx * nxE[e - 1] + dy * nyE[e - 1] + dz * nzE[e - 1]), m = off / pd; cE[e - 1] = off; diag -= m * off; rhs -= m * pl; }
      cD[e] = diag; lam[e] = rhs; pd = diag; pl = rhs; nxE[e] = dx; nyE[e] = dy; nzE[e] = dz; ax = bx; ay = by; az = bz; wa = wb;
    }
    let nl = 0, px = 0, py = 0, pz = 0; // back substitution and update
    for (let e = n - 2; e >= 0; e--) {
      const b = V[e + 1], l = (lam[e] - (e < n - 2 ? cE[e] * nl : 0)) / cD[e], gx = nxE[e] * l, gy = nyE[e] * l, gz = nzE[e] * l, wb = w[b]; x[3 * b] += wb * (gx - px); x[3 * b + 1] += wb * (gy - py); x[3 * b + 2] += wb * (gz - pz); px = gx; py = gy; pz = gz; nl = l;
    }
    k = V[0]; const wb = w[k]; x[3 * k] -= wb * px; x[3 * k + 1] -= wb * py; x[3 * k + 2] -= wb * pz;
  }
  /** (re)build the chains; ropes holding a corner become the last link of the chains that end there */
  buildChains() {
    const { nu, nv, n } = this, ropes = this.lines.filter(r => r.kind === 'sheet'); this.ghosts = ropes.length; const N = n + ropes.length;
    const grow = (a, m) => { const b = new Float64Array(m); b.set(a.subarray(0, Math.min(a.length, m))); return b; }; this.x = grow(this.x, 3 * N); this.p = grow(this.p, 3 * N); this.w = grow(this.w, N);
    ropes.forEach((r, i) => { this.x.set(r.P, 3 * (n + i)); this.p.set(r.P, 3 * (n + i)); this.w[n + i] = 0; r.ghost = n + i; r.inChain = true; });
    const mk = (idx, L, a) => { const v = [...idx], l = [], al = [], rope = []; for (let e = 0; e < idx.length - 1; e++) { l.push(L[idx[e]]); al.push(a[idx[e]]); rope.push(null); }
      const e0 = ropes.find(r => r.k === v[0]), e1 = ropes.find(r => r.k === v[v.length - 1]); if (e0) { v.unshift(e0.ghost); l.unshift(-1); al.unshift(0); rope.unshift(e0); } if (e1) { v.push(e1.ghost); l.push(-1); al.push(0); rope.push(e1); } return { v: Int32Array.from(v), L: Float64Array.from(l), a: Float64Array.from(al), rope }; };
    this.rows = []; this.cols = []; for (let j = 0; j < nv; j++) this.rows.push(mk(Array.from({ length: nu }, (_, i) => j * nu + i), this.LU, this.aU)); for (let i = 0; i < nu; i++) this.cols.push(mk(Array.from({ length: nv }, (_, j) => j * nu + i), this.LV, this.aV));
    this.hot = this.hotChains ? this.hotChains(this) : [];
  }
  /** aerodynamic load: normal pressure from the wind relative to the moving canvas, plus a little skin friction */
  aero(collect) {
    const { nu, nv, x, v, f, wind, pn } = this; f.fill(0); const S = this.Fsum; if (collect) S.fill(0); const q = 0.5 * RHO_A * this.pre, cd = this.drag;
    for (let j = 0; j < nv - 1; j++) for (let i = 0; i < nu - 1; i++) {
      const a = j * nu + i, b = a + 1, c = a + nu, d = c + 1, A = 3 * a, B = 3 * b, C = 3 * c, D = 3 * d;
      const ux = x[D] - x[A], uy = x[D + 1] - x[A + 1], uz = x[D + 2] - x[A + 2], wx = x[C] - x[B], wy = x[C + 1] - x[B + 1], wz = x[C + 2] - x[B + 2];
      const nx = 0.5 * (uy * wz - uz * wy), ny = 0.5 * (uz * wx - ux * wz), nz = 0.5 * (ux * wy - uy * wx), ar = Math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9;
      const rx = 0.25 * (wind[A] + wind[B] + wind[C] + wind[D] - v[A] - v[B] - v[C] - v[D]), ry = 0.25 * (wind[A + 1] + wind[B + 1] + wind[C + 1] + wind[D + 1] - v[A + 1] - v[B + 1] - v[C + 1] - v[D + 1]), rz = 0.25 * (wind[A + 2] + wind[B + 2] + wind[C + 2] + wind[D + 2] - v[A + 2] - v[B + 2] - v[C + 2] - v[D + 2]);
      const sp = Math.sqrt(rx * rx + ry * ry + rz * rz) + 1e-9, vn = (rx * nx + ry * ny + rz * nz) / ar, s = vn / sp;
      const pr = q * sp * (vn * 3 / (1 + 1.35 * (s < 0 ? -s : s))) + q * sp * sp * 0.25 * (pn[a] + pn[b] + pn[c] + pn[d]) , t = q * sp * cd * ar;
      const fx = (pr * nx + t * rx) * 0.25, fy = (pr * ny + t * ry) * 0.25, fz = (pr * nz + t * rz) * 0.25;
      f[A] += fx; f[A + 1] += fy; f[A + 2] += fz; f[B] += fx; f[B + 1] += fy; f[B + 2] += fz; f[C] += fx; f[C + 1] += fy; f[C + 2] += fz; f[D] += fx; f[D + 1] += fy; f[D + 2] += fz;
      if (collect) { const cx = 0.25 * (x[A] + x[B] + x[C] + x[D]), cy = 0.25 * (x[A + 1] + x[B + 1] + x[C + 1] + x[D + 1]), cz = 0.25 * (x[A + 2] + x[B + 2] + x[C + 2] + x[D + 2]); S[0] += 4 * fx; S[1] += 4 * fy; S[2] += 4 * fz; S[3] += 4 * (cy * fz - cz * fy); S[4] += 4 * (cz * fx - cx * fz); S[5] += 4 * (cx * fy - cy * fx); }
    }
  }
  /** fr: {g:[gravity in body axes], a:[frame acceleration at origin], W: 3x3 matrix so that a_frame(r) = a + W r, om:[p,q,r]} */
  substep(dt, fr, collect, iters = 1) { // the caller alternates this.flip and ends every frame on the same sweep order
    const { nu, nv, x, p, v, f, w, n } = this, dt2 = dt * dt; this.aero(collect);
    const gs = this.sigma / (this.sigma + this.added), g0 = fr.g[0] * gs - fr.a[0], g1 = fr.g[1] * gs - fr.a[1], g2 = fr.g[2] * gs - fr.a[2], W = fr.W, o = fr.om, dm = Math.max(0, 1 - this.visc * dt);
    for (let k = 0, q = 0; k < n; k++, q += 3) {
      const wk = w[k], X = x[q], Y = x[q + 1], Z = x[q + 2]; p[q] = X; p[q + 1] = Y; p[q + 2] = Z; if (wk === 0) { v[q] = v[q + 1] = v[q + 2] = 0; continue; }
      let vx = v[q] * dm, vy = v[q + 1] * dm, vz = v[q + 2] * dm;
      const ax = g0 - W[0] * X - W[1] * Y - W[2] * Z - 2 * (o[1] * vz - o[2] * vy), ay = g1 - W[3] * X - W[4] * Y - W[5] * Z - 2 * (o[2] * vx - o[0] * vz), az = g2 - W[6] * X - W[7] * Y - W[8] * Z - 2 * (o[0] * vy - o[1] * vx);
      vx += dt * (f[q] * wk + ax); vy += dt * (f[q + 1] * wk + ay); vz += dt * (f[q + 2] * wk + az); x[q] = X + dt * vx; x[q + 1] = Y + dt * vy; x[q + 2] = Z + dt * vz;
    }
    for (let it = 0; it < iters; it++) {
      this.bending(1 / dt2); this.shear(1 / dt2);
      if (this.gather) this.gather(dt);
      this.solveLines(dt2);
      if (this.caps.length) this.collide();
      if (this.flip) { for (const c of this.rows) this.chain(c, dt2); for (const c of this.cols) this.chain(c, dt2); } else { for (const c of this.cols) this.chain(c, dt2); for (const c of this.rows) this.chain(c, dt2); }
      for (const c of this.hot) this.chain(c, dt2);
      this.solveLines(dt2);
    }
    const id = 1 / dt; for (let q = 0; q < 3 * n; q++) v[q] = (x[q] - p[q]) * id;
  }
  /** internal friction of the canvas: relaxes velocity differences between neighbouring threads (momentum-neutral to first order) */
  friction(beta) {
    const { nu, nv, v, w } = this, b = beta / 4, t = this.p, vm = 45; for (let q = 0, m = 3 * this.n; q < m; q++) { const a = v[q]; t[q] = v[q] = a > vm ? vm : a < -vm ? -vm : a; }
    for (let j = 0; j < nv; j++) { const u = j ? -3 * nu : 0, d = j < nv - 1 ? 3 * nu : 0; for (let i = 0; i < nu; i++) { const k = j * nu + i; if (w[k] === 0) continue; const q = 3 * k, l = i ? -3 : 0, r = i < nu - 1 ? 3 : 0; for (let a = q; a < q + 3; a++) v[a] += b * (t[a + l] + t[a + r] + t[a + u] + t[a + d] - 4 * t[a]); } }
  }
  /** compliant second differences along weft and warp */
  bending(i2) {
    const { nu, nv, x, w, bU, bV } = this;
    for (let dir = 0; dir < 2; dir++) {
      const st = dir ? nu : 1, B = dir ? bV : bU, j0 = dir, j1 = nv - dir, i0 = 1 - dir, i1 = nu - 1 + dir, t = 3 * st;
      for (let j = j0; j < j1; j++) for (let k = j * nu + i0, e = j * nu + i1; k < e; k++) {
        const wa = w[k - st], wb = w[k], wc = w[k + st], b = 3 * k, a = b - t, c = b + t, s = -1 / (wa + 4 * wb + wc + B[k] * i2), lx = (x[a] - 2 * x[b] + x[c]) * s, ly = (x[a + 1] - 2 * x[b + 1] + x[c + 1]) * s, lz = (x[a + 2] - 2 * x[b + 2] + x[c + 2]) * s, w2 = 2 * wb;
        x[a] += wa * lx; x[a + 1] += wa * ly; x[a + 2] += wa * lz; x[b] -= w2 * lx; x[b + 1] -= w2 * ly; x[b + 2] -= w2 * lz; x[c] += wc * lx; x[c + 1] += wc * ly; x[c + 2] += wc * lz;
      }
    }
  }
  /** cell diagonals: soft in racking, stiffening as the weave locks, softer still in compression */
  shear(i2) {
    const { nu, nv, x, w, D1, D2, aS } = this;
    for (let j = 0, c = 0; j < nv - 1; j++) for (let i = 0; i < nu - 1; i++, c++) {
      const k = j * nu + i, al = aS[c] * i2;
      for (let d = 0; d < 2; d++) {
        const ka = d ? k + 1 : k, kb = d ? k + nu : k + nu + 1, L = d ? D2[c] : D1[c], wa = w[ka], wb = w[kb], a = 3 * ka, b = 3 * kb, dx = x[b] - x[a], dy = x[b + 1] - x[a + 1], dz = x[b + 2] - x[a + 2], l = Math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-12;
        let C = l - L; if (C < -0.12 * L) C = -0.12 * L; const e = C / L, s = -C / ((wa + wb + al * (e < 0 ? 1 + 3 * (e < -0.006 ? 1 : e * -166.7) : e > 0.02 ? 0.06 : 1 - 47 * e) + 1e-9) * l), sa = wa * s, sb = wb * s;
        x[a] -= sa * dx; x[a + 1] -= sa * dy; x[a + 2] -= sa * dz; x[b] += sb * dx; x[b + 1] += sb * dy; x[b + 2] += sb * dz;
      }
    }
  }
  /** lines: rope from vertex k to a fixed point P, never longer than L */
  solveLines(dt2) {
    const x = this.x, w = this.w; for (const r of this.lines) { if (!r.on || r.inChain) continue; const q = 3 * r.k, dx = x[q] - r.P[0], dy = x[q + 1] - r.P[1], dz = x[q + 2] - r.P[2], l = Math.sqrt(dx * dx + dy * dy + dz * dz); if (l <= r.L) { r.T = 0; continue; } const wk = w[r.k], s = (l - r.L) / l * wk / (wk + r.al / dt2); x[q] -= s * dx; x[q + 1] -= s * dy; x[q + 2] -= s * dz; }
  }
  /** masts, yards, stays, tops: the canvas is kept on one side (c.side) of a capsule, over a width that no gap between vertices can straddle */
  collide() {
    const x = this.x, w = this.w, n = this.n;
    for (const c of this.caps) {
      if (c.off) continue;
      const [ax, ay, az] = c.a, bx = c.b[0] - ax, by = c.b[1] - ay, bz = c.b[2] - az, bb = 1 / (bx * bx + by * by + bz * bz), S = c.side, r = c.r + 0.1, W = 0.6, W2 = (W + r) * (W + r);
      for (let k = 0; k < n; k++) {
        if (w[k] === 0) continue; const q = 3 * k, dx = x[q] - ax, dy = x[q + 1] - ay, dz = x[q + 2] - az; let t = (dx * bx + dy * by + dz * bz) * bb; if (t < 0 || t > 1) continue;
        const ex = dx - t * bx, ey = dy - t * by, ez = dz - t * bz, s = ex * S[0] + ey * S[1] + ez * S[2]; if (s >= r) continue; const l2 = ex * ex + ey * ey + ez * ez - s * s; if (l2 > W2) continue; const l = Math.sqrt(l2 > 0 ? l2 : 0), need = l > W ? r - 2 * (l - W) : r; if (s < need && s > -2.5) { const p = need - s; x[q] += S[0] * p; x[q + 1] += S[1] * p; x[q + 2] += S[2] * p; }
      }
    }
  }
  /** strains over all edges: {max, p99, mean} (tension side) and current area */
  strain() {
    const { nu, nv, x } = this, s = []; let mx = 0, where = ''; const l = (a, b) => Math.hypot(x[3 * a] - x[3 * b], x[3 * a + 1] - x[3 * b + 1], x[3 * a + 2] - x[3 * b + 2]); let ar = 0;
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const k = j * nu + i; if (i < nu - 1 && this.LU[k] > 0.05) { const e = l(k, k + 1) / this.LU[k] - 1; s.push(e); if (e > mx) { mx = e; where = `weft ${i},${j}`; } } if (j < nv - 1) { const e = l(k, k + nu) / this.LV[k] - 1; s.push(e); if (e > mx) { mx = e; where = `warp ${i},${j}`; } }
      if (i < nu - 1 && j < nv - 1) { const A = 3 * k, D = 3 * (k + nu + 1), B = 3 * (k + 1), C = 3 * (k + nu), ux = x[D] - x[A], uy = x[D + 1] - x[A + 1], uz = x[D + 2] - x[A + 2], wx = x[C] - x[B], wy = x[C + 1] - x[B + 1], wz = x[C + 2] - x[B + 2]; ar += 0.5 * Math.hypot(uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx); } }
    s.sort((a, b) => a - b); return { max: s[s.length - 1], p99: s[Math.floor(s.length * 0.99)], mean: s.reduce((a, b) => a + b, 0) / s.length, area: ar, restArea: this.restArea, where };
  }
}
