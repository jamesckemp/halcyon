// Hull geometry from hydro.json: panels for the pressure integration, hydrostatics, section data for strip theory.
// Body axes: x forward, y up, z starboard, origin at midship / design waterline / centreline.
import { G, RHO_W, clamp } from './math.js';
import { sectionCoefficients } from './section2d.js';

const NP = 15; // nodes per half section
function resample(half, n) {
  const p = half.map(a => [a[0], Math.max(0, a[1])]).sort((a, b) => a[0] - b[0]);
  if (p[0][1] > 1e-3) p.unshift([p[0][0], 0]);
  const s = [0]; for (let i = 1; i < p.length; i++) s.push(s[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  const L = s[s.length - 1], out = [];
  for (let k = 0, i = 0; k < n; k++) {
    const t = L * k / (n - 1); while (i < s.length - 2 && s[i + 1] < t) i++;
    const f = s[i + 1] > s[i] ? clamp((t - s[i]) / (s[i + 1] - s[i]), 0, 1) : 0;
    out.push([p[i][0] + f * (p[i + 1][0] - p[i][0]), p[i][1] + f * (p[i + 1][1] - p[i][1])]);
  }
  return out;
}
const beamAt = (half, y) => { // half breadth at height y
  if (y <= half[0][0]) return 0;
  for (let i = 1; i < half.length; i++) if (half[i][0] >= y) { const d = half[i][0] - half[i - 1][0]; return d < 1e-9 ? half[i][1] : half[i - 1][1] + (half[i][1] - half[i - 1][1]) * (y - half[i - 1][0]) / d; }
  return half[half.length - 1][1];
};

export class Hull {
  constructor(hydro) {
    const st = hydro.stations.filter(s => s.half && s.half.length > 1).slice().sort((a, b) => a.x - b.x);
    // re-station to about 1.5 m spacing if finer data is given
    let sel = st; const maxN = 43;
    if (st.length > maxN) { sel = []; for (let i = 0; i < maxN; i++) sel.push(st[Math.round(i * (st.length - 1) / (maxN - 1))]); }
    this.x = sel.map(s => s.x); this.ns = sel.length; this.np = NP;
    this.half = sel.map(s => resample(s.half, NP));
    this.keel = this.half.map(h => h[0][0]); this.deck = this.half.map(h => h[NP - 1][0]); this.deckHalf = this.half.map(h => h[NP - 1][1]);
    this.dx = this.x.map((x, i) => (this.x[Math.min(i + 1, this.ns - 1)] - this.x[Math.max(i - 1, 0)]) / 2);
    // vertices: per station np starboard, np port, 1 deck centre
    const stride = 2 * NP + 1; this.stride = stride; this.nv = this.ns * stride;
    const V = this.V = new Float64Array(this.nv * 3), tri = [];
    for (let i = 0; i < this.ns; i++) {
      const o = i * stride;
      for (let j = 0; j < NP; j++) for (let s = 0; s < 2; s++) { const k = (o + j + s * NP) * 3; V[k] = this.x[i]; V[k + 1] = this.half[i][j][0]; V[k + 2] = (s ? -1 : 1) * this.half[i][j][1]; }
      const k = (o + 2 * NP) * 3; V[k] = this.x[i]; V[k + 1] = this.deck[i]; V[k + 2] = 0;
    }
    const quad = (a, b, c, d) => { tri.push(a, b, c, a, c, d); };
    for (let i = 0; i < this.ns - 1; i++) {
      const o = i * stride, p = o + stride;
      for (let j = 0; j < NP - 1; j++) { quad(o + j, o + j + 1, p + j + 1, p + j); quad(o + NP + j, p + NP + j, p + NP + j + 1, o + NP + j + 1); }
      quad(o + NP - 1, o + 2 * NP, p + 2 * NP, p + NP - 1); quad(o + 2 * NP, o + 2 * NP - 1, p + 2 * NP - 1, p + 2 * NP);
    }
    for (const [i, f] of [[0, 1], [this.ns - 1, 0]]) { // end caps
      const o = i * stride, c = o + 2 * NP;
      for (let j = 0; j < NP - 1; j++) { const a = o + j, b = o + j + 1, a2 = o + NP + j, b2 = o + NP + j + 1; if (f) { tri.push(c, b, a, c, a2, b2); } else { tri.push(c, a, b, c, b2, a2); } }
    }
    // orient outward / drop degenerate triangles, keep area vectors
    const T = [], N = [];
    for (let k = 0; k < tri.length; k += 3) {
      const [a, b, c] = [tri[k] * 3, tri[k + 1] * 3, tri[k + 2] * 3];
      const ux = V[b] - V[a], uy = V[b + 1] - V[a + 1], uz = V[b + 2] - V[a + 2], wx = V[c] - V[a], wy = V[c + 1] - V[a + 1], wz = V[c + 2] - V[a + 2];
      const nx = (uy * wz - uz * wy) / 2, ny = (uz * wx - ux * wz) / 2, nz = (ux * wy - uy * wx) / 2;
      if (Math.hypot(nx, ny, nz) < 1e-7) continue; T.push(tri[k], tri[k + 1], tri[k + 2]); N.push(nx, ny, nz);
    }
    let vol = 0; for (let k = 0; k < T.length / 3; k++) { const a = T[3 * k] * 3; vol += (V[a] * N[3 * k] + V[a + 1] * N[3 * k + 1] + V[a + 2] * N[3 * k + 2]) / 3; }
    if (vol < 0) { for (let k = 0; k < N.length; k++) N[k] = -N[k]; vol = -vol; }
    this.enclosedVolume = vol; this.T = Int32Array.from(T); this.N = Float64Array.from(N); this.nt = T.length / 3;
    this.closure = [0, 1, 2].map(c => { let s = 0; for (let k = 0; k < this.nt; k++) s += this.N[3 * k + c]; return s; });
    this.P = new Float64Array(this.nv); this.H = new Float64Array(this.nv); this.F = new Float64Array(6);
    // beam-versus-height tables for the immersion dependence of the section coefficients
    this.nb = 24; this.beamTab = this.half.map(h => Float64Array.from({ length: this.nb }, (_, k) => 2 * beamAt(h, h[0][0] + (h[NP - 1][0] - h[0][0]) * k / (this.nb - 1))));
    Object.assign(this, this.hydrostatics(0));
  }
  beam(i, y) { const t = clamp((y - this.keel[i]) / (this.deck[i] - this.keel[i]), 0, 1) * (this.nb - 1), k = Math.min(this.nb - 2, t | 0); return this.beamTab[i][k] + (this.beamTab[i][k + 1] - this.beamTab[i][k]) * (t - k); }

  /** Integrates P over the wetted part (H>0) of all panels; H (head to the surface) and P are linear on a panel.
   *  Force and moment about the body origin, body axes. Exact for linear P. */
  integrate() {
    const { T, N, V, P, H, F, nt } = this; let fx = 0, fy = 0, fz = 0, mx = 0, my = 0, mz = 0, wet = 0;
    for (let k = 0; k < nt; k++) {
      let a = T[3 * k], b = T[3 * k + 1], c = T[3 * k + 2], ha = H[a], hb = H[b], hc = H[c];
      if (ha <= 0 && hb <= 0 && hc <= 0) continue;
      const nx = N[3 * k], ny = N[3 * k + 1], nz = N[3 * k + 2];
      let w = 0, sx = 0, sy = 0, sz = 0; // w = ∫P dA / A , s = ∫P r dA / A
      if (ha > 0 && hb > 0 && hc > 0) {
        const pa = P[a], pb = P[b], pc = P[c], sp = pa + pb + pc; a *= 3; b *= 3; c *= 3; w = sp / 3;
        sx = ((V[a] + V[b] + V[c]) * sp + pa * V[a] + pb * V[b] + pc * V[c]) / 12;
        sy = ((V[a + 1] + V[b + 1] + V[c + 1]) * sp + pa * V[a + 1] + pb * V[b + 1] + pc * V[c + 1]) / 12;
        sz = ((V[a + 2] + V[b + 2] + V[c + 2]) * sp + pa * V[a + 2] + pb * V[b + 2] + pc * V[c + 2]) / 12;
        wet += 1;
      } else {
        // rotate so that a is alone on its side
        const na = (ha > 0) + 0, nb = (hb > 0) + 0, nc = (hc > 0) + 0;
        if (nb !== na && nb !== nc) { let t = a; a = b; b = c; c = t; t = ha; ha = hb; hb = hc; hc = t; }
        else if (nc !== na && nc !== nb) { let t = a; a = c; c = b; b = t; t = ha; ha = hc; hc = hb; hb = t; }
        const t1 = ha / (ha - hb), t2 = ha / (ha - hc), pa = P[a], pb = P[b], pc = P[c]; a *= 3; b *= 3; c *= 3;
        const p1 = pa + t1 * (pb - pa), p2 = pa + t2 * (pc - pa), f = t1 * t2;
        const ax = V[a], ay = V[a + 1], az = V[a + 2];
        const x1 = ax + t1 * (V[b] - ax), y1 = ay + t1 * (V[b + 1] - ay), z1 = az + t1 * (V[b + 2] - az);
        const x2 = ax + t2 * (V[c] - ax), y2 = ay + t2 * (V[c + 1] - ay), z2 = az + t2 * (V[c + 2] - az);
        let sp = pa + p1 + p2;
        const tw = f * sp / 3, tx = f * ((ax + x1 + x2) * sp + pa * ax + p1 * x1 + p2 * x2) / 12, ty = f * ((ay + y1 + y2) * sp + pa * ay + p1 * y1 + p2 * y2) / 12, tz = f * ((az + z1 + z2) * sp + pa * az + p1 * z1 + p2 * z2) / 12;
        if (ha > 0) { w = tw; sx = tx; sy = ty; sz = tz; }
        else { // whole triangle minus the dry corner
          sp = pa + pb + pc; w = sp / 3 - tw;
          sx = ((ax + V[b] + V[c]) * sp + pa * ax + pb * V[b] + pc * V[c]) / 12 - tx;
          sy = ((ay + V[b + 1] + V[c + 1]) * sp + pa * ay + pb * V[b + 1] + pc * V[c + 1]) / 12 - ty;
          sz = ((az + V[b + 2] + V[c + 2]) * sp + pa * az + pb * V[b + 2] + pc * V[c + 2]) / 12 - tz;
        }
      }
      fx -= w * nx; fy -= w * ny; fz -= w * nz;
      mx -= sy * nz - sz * ny; my -= sz * nx - sx * nz; mz -= sx * ny - sy * nx;
    }
    F[0] = fx; F[1] = fy; F[2] = fz; F[3] = mx; F[4] = my; F[5] = mz; return F;
  }
  /** flat water hydrostatics at a sinkage (m, + = deeper) */
  hydrostatics(sink = 0) {
    const F = this.still(sink), V = F[1] / (RHO_W * G), xB = F[5] / F[1];
    let Awp = 0, Ixx = 0, Sx = 0, Iyy = 0, vm = 0;
    for (let i = 0; i < this.ns; i++) {
      const b = beamAt(this.half[i], sink), d = this.dx[i] * (i === 0 || i === this.ns - 1 ? 1 : 1);
      Awp += 2 * b * d; Ixx += 2 / 3 * b * b * b * d; Sx += 2 * b * d * this.x[i]; Iyy += 2 * b * d * this.x[i] ** 2;
      let a = 0, ay = 0; const n = 60; const k = this.keel[i]; if (k < sink) for (let q = 0; q < n; q++) { const y = k + (sink - k) * (q + 0.5) / n, bb = 2 * beamAt(this.half[i], y) * (sink - k) / n; a += bb; ay += bb * y; } vm += ay * d;
    }
    const xf = Sx / Awp, yB = vm / V, BM = Ixx / V, BML = (Iyy - Awp * xf * xf) / V;
    return { volume: V, LCB: xB, KBy: yB, BM, BML, Awp, LCF: xf };
  }
  still(sink) { for (let k = 0; k < this.nv; k++) { this.H[k] = sink - this.V[3 * k + 1]; this.P[k] = RHO_W * G * this.H[k]; } return this.integrate().slice(); }

  /** strip coefficients per station at circular frequencies; result.at(omega) interpolates */
  buildStrips(omegas = [0.7, 0.9, 1.1, 1.3, 1.5, 1.7]) {
    const n = this.ns, tabs = omegas.map(w => {
      const t = { aY: new Float64Array(n), bY: new Float64Array(n), aZ: new Float64Array(n), bZ: new Float64Array(n), aR: new Float64Array(n), bR: new Float64Array(n), aC: new Float64Array(n), bC: new Float64Array(n), eY: new Float64Array(n) };
      for (let i = 0; i < n; i++) {
        const h = this.half[i], d = -h[0][0]; if (d < 0.25) continue;
        const u = h.filter(p => p[0] < -1e-3); u.push([0, beamAt(h, 0)]); if (u[u.length - 1][1] < 0.08) continue;
        const c = sectionCoefficients(resample(u, 15), w), r = RHO_W;
        t.aY[i] = r * Math.max(0, c.YY.a); t.bY[i] = r * Math.max(0, c.YY.b); t.aZ[i] = r * Math.max(0, c.ZZ.a); t.bZ[i] = r * Math.max(0, c.ZZ.b);
        t.aR[i] = r * Math.max(0, c.RR.a); t.bR[i] = r * Math.max(0, c.RR.b); t.aC[i] = r * (c.ZR.a + c.RZ.a) / 2; t.bC[i] = r * (c.ZR.b + c.RZ.b) / 2; t.eY[i] = c.ampY;
      }
      return t;
    });
    this.strips = { omegas, tabs, at: w => {
      let k = 0; while (k < omegas.length - 2 && omegas[k + 1] < w) k++; const f = clamp((w - omegas[k]) / (omegas[k + 1] - omegas[k]), 0, 1), o = {};
      for (const m in tabs[0]) o[m] = tabs[k][m].map((v, i) => v + (tabs[k + 1][m][i] - v) * f); return o;
    } };
    return this.strips;
  }
}
