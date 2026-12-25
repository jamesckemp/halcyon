// The sail plan: every sail and flag of sails.json as a Cloth, with its spars, sheets, clewlines, buntlines, brails and
// downhauls, the state machine that sets and takes in canvas, sheltering between sails, turbulence, and the total load
// handed to the ship. Ship-local coordinates throughout.
import { Cloth } from './cloth.js';
import { G, RHO_A, clamp, lerp, rng, smooth } from './math.js';
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a, b, s = 1) => [a[0] + s * b[0], a[1] + s * b[1], a[2] + s * b[2]], len = a => Math.hypot(a[0], a[1], a[2]), mix = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
/** point on a polyline at parameter 0..1 of its length */
function along(poly, t) { if (poly.length === 2) return mix(poly[0], poly[1], t); let L = 0; const s = [0]; for (let i = 1; i < poly.length; i++) s.push(L += len(sub(poly[i], poly[i - 1]))); const q = clamp(t, 0, 1) * L; let i = 1; while (i < poly.length - 1 && s[i] < q) i++; return mix(poly[i - 1], poly[i], (q - s[i - 1]) / Math.max(1e-6, s[i] - s[i - 1])); }

export const CANVAS = {
  furlTime: 8, // s, from fully set to stowed
  // D, N m: bare No. 1 canvas is 2; the doubled seams every 0.6 m and a mesh of 0.9 m ask for more, or a slack sail pleats from thread to thread of the mesh
  square: { weft: 0.065, warp: 0.04, foot: 0.7, taut: 0.6, sigma: 0.95, D: 20 }, light: { weft: 0.047, warp: 0.02, foot: 0.7, taut: 0.6, sigma: 0.95, D: 20 }, // light: topgallants and royals
  lowerTopsail: { weft: 0.044, warp: 0.08, foot: 0.3, taut: 0.7, sigma: 0.95, D: 20 }, fore: { weft: 0.008, warp: 0.006, sigma: 0.75, D: 1.6 },
  added: 2.0, // kg/m2, added mass of air moving with a cloth disturbance of about 6 m wavelength (2 rho / k)
};

export class SailSim {
  constructor(def, r) {
    this.id = def.id; this.def = def; this.type = def.type; this.group = def.group; this.mast = def.mast; this.r = r;
    this.f = 1; this.target = 1; this.delay = 0; this.furled = false; this.phase = r() * 100; this.sh = new Float64Array(9).fill(1); this.w9 = new Float64Array(27); this.partial = 1;
    const sq = this.type === 'square', nu = this.nu = def.nu, nv = this.nv = def.nv, rest = new Float64Array(nu * nv * 3), K = def.K; // K: normalised geometry
    this.K = K; const P = (u, v) => sq ? this.squarePoint(u, v) : this.type === 'gaff' ? this.gaffPoint(u, v) : this.triPoint(u, v);
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const p = P(i / (nu - 1), j / (nv - 1)); rest.set(p, 3 * (j * nu + i)); }
    const tight = sq ? 0 : Math.min(0.012, 0.09 / Math.max(1, len(sub(K.clewP, K.top || K.head[K.head.length - 1])))); const yd = def.yard || def.id, m = !sq ? CANVAS.fore : /lower_topsail/.test(yd) ? CANVAS.lowerTopsail : /topgallant|royal/.test(yd) ? CANVAS.light : CANVAS.square, bump = x => 4 * x * (1 - x);
    const su = sq ? (u, v) => m.weft * (0.12 + 0.88 * smooth(v / 0.4)) * lerp(1, m.foot, smooth((v - m.taut) / (1 - m.taut))) : this.type === 'gaff' ? (u, v) => m.weft * (0.35 + 0.65 * smooth(v / 0.3)) * (v > 0.97 ? 0.6 : 1) : (u, v) => m.weft * (v > 0.97 ? 0.5 : 1) * (0.4 + 0.6 * smooth((1 - v) / 0.12)) + 0;
    const sv = sq ? (u, v) => m.warp * Math.pow(bump(u), 0.6) : (u, v) => m.warp * bump(u) - tight * Math.pow(u, 6); // leech rope of a fore-and-aft sail hauled taut by the sheet
    this.m = m; this.cloth = new Cloth({ nu, nv, rest, slackU: su, slackV: sv, sigma: m.sigma, added: CANVAS.added, EA: sq ? [3.2e5, 4.2e5] : [6.4e5, 8.4e5], D: m.D, ropeFoot: sq ? 30 : 6 });
    this.scale = Math.sqrt(this.cloth.restArea); { const c = this.cloth, k = (nv - 2) * nu + 1; this.fine = clamp(0.62 / Math.min(c.LV[k], c.LU[k] * 1.2), 1, 1.45); if (!sq) this.fine = Math.max(this.fine, 1.2); } // finer mesh, smaller steps
    this.attach(); this.applyStage(); this.edge = new Float64Array(nu * nv); this.uv = [];
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const u = i / (nu - 1), v = j / (nv - 1), e = sq ? Math.pow(Math.abs(2 * u - 1), 6) * smooth(v * 3) + 0.5 * Math.pow(v, 8) : Math.pow(u, 7) * bump(clamp(v * 0.9 + 0.05, 0, 1)) + 0.35 * Math.pow(v, 9) * bump(u); this.edge[j * nu + i] = e; }
  }
  squarePoint(u, v) { const K = this.K, h = along(K.head, u), f = mix(K.clew[0], K.clew[1], u); return mix(h, f, v * (1 - K.roach * 4 * u * (1 - u))); }
  triPoint(u, v) { // rows run luff -> leech, head (small headboard) at v = 0
    const K = this.K, l = mix(K.top, K.tack, v), e = mix(add(K.top, K.footDir, 0.3), K.clewP, v), p = mix(l, e, u); return add(p, K.down, K.roach * 4 * u * (1 - u) * v * v * K.footLen); }
  gaffPoint(u, v) { const K = this.K, h = along(K.head, u), f = mix(K.tack, K.clewP, u); return add(mix(h, f, v), K.down, K.roach * 4 * u * (1 - u) * v * v * K.footLen); }

  attach() {
    const c = this.cloth, K = this.K, { nu, nv } = this, lines = []; const vx = (i, j) => j * nu + i, at = (i, j) => { const k = 3 * vx(i, j); return [c.rest[k], c.rest[k + 1], c.rest[k + 2]]; };
    const line = (i, j, P, o) => { const L0 = len(sub(at(i, j), P)); const r = { k: vx(i, j), P: P.slice(), L0, L: L0, al: 2e-6, on: true, T: 0, ...o }; lines.push(r); return r; };
    if (this.type === 'square') {
      for (let i = 0; i < nu; i++) c.setPin(vx(i, 0), 1);
      this.H = (len(sub(K.clew[0], K.head[0])) + len(sub(K.clew[1], K.head[K.head.length - 1]))) / 2;
      const yard = u => add(along(K.head, u), K.fwd, 0.12);
      K.clew.forEach((p, s) => { const i = s ? nu - 1 : 0; line(i, nv - 1, K.anchor[s], { kind: 'sheet', L0: Math.max(0.12, len(sub(p, K.anchor[s]))) }); if (K.anchor2) line(i, nv - 1, K.anchor2[s], { kind: 'sheet', L0: Math.max(0.12, len(sub(p, K.anchor2[s]))) });
        line(i, nv - 1, yard(s ? 0.74 : 0.26), { kind: 'clewline', end: 0.45 }); for (const v of [0.4, 0.7]) line(i, Math.round(v * (nv - 1)), yard(s ? 0.87 : 0.13), { kind: 'leechline', end: 0.4, v }); });
      const nb = K.width > 14 ? 5 : 4; for (let b = 0; b < nb; b++) { const u = 0.14 + 0.72 * b / (nb - 1), i = Math.round(u * (nu - 1)); for (const v of [1, 0.75, 0.5, 0.25]) line(i, Math.round(v * (nv - 1)), yard(i / (nu - 1)), { kind: 'buntline', end: 0.38, v }); }
      this.furlAxis = K.furl || [K.head[0], K.head[K.head.length - 1]]; this.axes = [this.furlAxis];
    } else if (this.type === 'gaff') {
      this.H = len(sub(K.head[0], K.tack)); for (let i = 0; i < nu; i++) c.setPin(vx(i, 0), 1); for (let j = 0; j < nv; j++) c.setPin(vx(0, j), 1);
      line(nu - 1, nv - 1, K.anchor[0], { kind: 'sheet', L0: Math.max(0.12, len(sub(K.clewP, K.anchor[0]))) });
      this.standing = !!K.furlMast;
      if (this.standing) for (const v of [0.25, 0.5, 0.75, 1]) for (const u of [1, 0.75, 0.5, 0.25]) { line(Math.round(u * (nu - 1)), Math.round(v * (nv - 1)), this.brailPoint(u, v), { kind: 'brail', end: 0.35, v: u }); }
      else for (const v of [0.25, 0.5, 0.75, 1]) { const j = Math.round(v * (nv - 1)); for (const u of [1, 0.75, 0.5, 0.25]) line(Math.round(u * (nu - 1)), j, at(0, Math.round(v * 0.85 * (nv - 1))), { kind: 'brail', end: 0.35, v: u }); }
      this.furlAxis = K.furlMast ? K.furl : K.furl || [K.head[0], K.tack]; this.axes = K.furlMast ? [K.furl, K.furlMast] : [this.furlAxis];
    } else {
      this.H = len(sub(K.top, K.tack)); for (let j = 0; j < nv; j++) c.setPin(vx(0, j), 1); for (let i = 1; i < nu; i++) c.setPin(vx(i, 0), 1); // luff on its hanks, head cringle on the halyard
      line(nu - 1, nv - 1, K.anchor[0], { kind: 'sheet', L0: Math.max(0.15, len(sub(K.clewP, K.anchor[0]))) });
      this.furlAxis = K.furl || [K.tack, mix(K.tack, K.clewP, 0.75)]; this.axes = [this.furlAxis]; const fd = K.furl && sub(K.furl[1], K.furl[0]), lu = sub(K.top, K.tack); this.stackTo = fd && dot(fd, lu) > 0.9 * len(fd) * len(lu) ? clamp(len(fd) / this.H, 0.035, 1) : 0.035; // part of the stay the furled sail lies on
      line(nu - 1, nv - 1, mix(this.furlAxis[0], this.furlAxis[1], 0.9), { kind: 'haul', end: 0.3 });
    }
    c.lines = lines; c.hotChains = c => { const R = c.rows, C = c.cols, m = nv - 1, n = nu - 1; return this.type === 'square' ? [R[m - 1], C[1], C[n - 1], C[0], C[n], R[m]] : [C[n - 1], R[m - 1], C[n], R[m]]; }; c.buildChains(); // the corners carry the load: sweep the chains around them once more
    const s = this; c.gather = dt => s.gather(dt);
  }
  /** where a point of a sail with standing gaff ends up when brailed: under the gaff or against the mast, whichever is nearer */
  brailPoint(u, v) { const K = this.K; return v * this.H < u * K.footLen * 1.1 ? along(K.head, u * (1 - 0.45 * v)) : mix(K.head[0], K.tack, v * (1 - 0.4 * u)); }
  /** set the running rigging for the current fraction f (1 set .. 0 stowed) */
  applyStage() {
    const g = 1 - this.f, c = this.cloth, { nu, nv, K } = this;
    for (const r of c.lines) {
      if (r.kind === 'sheet') { r.on = g < 0.5; r.L = r.L0 + 2.2 * this.H * smooth(g / 0.5); }
      else { const a = r.kind === 'buntline' ? smooth((g - 0.05) / 0.62) : r.kind === 'brail' ? smooth(g / 0.72) : smooth(g / 0.6), full = (r.kind === 'buntline' || r.kind === 'leechline' ? this.H * 1.12 : r.L0 * 1.12 + 0.5); r.on = g > 0.001; r.L = Math.max(r.end, r.kind === 'brail' ? r.L0 * 1.15 * (1 - a) : full * (1 - a)); }
    }
    for (const q of c.caps) if (q.soft) q.off = g > 0.4; // canvas being gathered up goes over the yard
    this.gr = g > 0.5 ? lerp(this.H * 0.75, 0.42, smooth((g - 0.5) / 0.42)) : 0;
    if (this.type !== 'square' && this.type !== 'gaff') { // hanks slide down the stay as the halyard is let go
      const q = 1 - (1 - this.stackTo) * smooth((g - 0.06) / 0.62); for (let j = 0; j < nv; j++) { const v = j / (nv - 1), p = mix(K.tack, K.top, (1 - v) * q), k = 3 * j * nu; c.x[k] = p[0]; c.x[k + 1] = p[1]; c.x[k + 2] = p[2]; }
      for (let i = 1; i < nu; i++) for (let a = 0; a < 3; a++) c.x[3 * i + a] = c.x[a] + K.footDir[a] * 0.3 * i / (nu - 1); }
    else if (this.type === 'gaff' && !this.standing) { const q = 1 - 0.955 * smooth((g - 0.12) / 0.6); for (let i = 0; i < nu; i++) { const p = along(K.head, i / (nu - 1) * q), k = 3 * i; c.x[k] = p[0]; c.x[k + 1] = p[1]; c.x[k + 2] = p[2]; } }
    this.spill = this.type === 'square' ? 1 - 0.75 * smooth(g / 0.5) : 1 - 0.6 * smooth(g / 0.5); // canvas in bights carries little load
  }
  gather(dt) { // pull everything within a shrinking radius of the nearest spar or stay
    if (!this.gr) return; const c = this.cloth, x = c.x, R = this.gr, k1 = Math.min(1, dt * 14), A = this.axes;
    for (let k = 0; k < c.n; k++) { if (c.w[k] === 0) continue; const q = 3 * k; let l = 1e9, bx = 0, by = 0, bz = 0;
      for (let m = 0; m < A.length; m++) { const a = A[m][0], b = A[m][1], dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2], ex = x[q] - a[0], ey = x[q + 1] - a[1], ez = x[q + 2] - a[2]; let t = (ex * dx + ey * dy + ez * dz) / (dx * dx + dy * dy + dz * dz); t = t < 0 ? 0 : t > 1 ? 1 : t; const rx = ex - t * dx, ry = ey - t * dy, rz = ez - t * dz, d = Math.sqrt(rx * rx + ry * ry + rz * rz); if (d < l) { l = d; bx = rx; by = ry; bz = rz; } }
      if (l > R) { const s = (l - R) / l * k1; x[q] -= s * bx; x[q + 1] -= s * by; x[q + 2] -= s * bz; } }
  }
  /** collapse at once into the stowed bundle (for instant weather changes) */
  stow() { const c = this.cloth, [a, b] = this.furlAxis; this.f = this.target = 0; this.furled = true; this.applyStage(); for (let j = 0; j < this.nv; j++) for (let i = 0; i < this.nu; i++) { const k = j * this.nu + i; if (c.w[k] === 0) continue; const u = i / (this.nu - 1), th = j * 1.9, rr = 0.12 + 0.2 * j / this.nv, v = j / (this.nv - 1), p = this.standing ? this.brailPoint(u, v) : mix(a, b, this.type === 'square' ? u : 0.15 + 0.7 * v); c.x[3 * k] = p[0] + rr * Math.cos(th); c.x[3 * k + 1] = p[1] + rr * Math.sin(th); c.x[3 * k + 2] = p[2] + (this.type === 'square' ? 0 : 0.2 * Math.cos(th * 0.7)); } c.v.fill(0); c.p.set(c.x); }
  /** draught of the belly / chord at a relative height, position of deepest point */
  camber(vh = 0.55) { const { nu, cloth: c } = this, j = Math.round(vh * (this.nv - 1)) * nu, x = c.x, a = [x[3 * j], x[3 * j + 1], x[3 * j + 2]], e = 3 * (j + nu - 1), b = [x[e], x[e + 1], x[e + 2]], d = sub(b, a), L = len(d); let m = 0, at = 0; for (let i = 1; i < nu - 1; i++) { const q = 3 * (j + i), r = [x[q] - a[0], x[q + 1] - a[1], x[q + 2] - a[2]], t = dot(r, d) / (L * L), h = Math.hypot(r[0] - t * d[0], r[1] - t * d[1], r[2] - t * d[2]); if (h > m) { m = h; at = t; } } return { depth: m / L, at, chord: L }; }
}

export class Flag {
  constructor(def, r) {
    this.id = def.id; this.def = def; this.type = 'flag'; const nu = this.nu = def.nu || 21, nv = this.nv = def.nv || 9; const [a, b] = def.hoist, h = len(sub(a, b)); this.H = h; this.fly = def.fly;
    const rest = new Float64Array(nu * nv * 3), taper = /pennant|pendant/.test(def.type || '') && !/house/.test(def.type || '') ? 0.75 : 0; for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const u = i / (nu - 1), v = j / (nv - 1), p = mix(a, b, 0.5 + (v - 0.5) * (1 - taper * u)); rest.set([p[0] + u * def.fly * 0.88, p[1], p[2] + u * def.fly * 0.47], 3 * (j * nu + i)); }
    this.cloth = new Cloth({ nu, nv, rest, sigma: 0.17, added: 0.45, EA: [6e4, 6e4], GA: 1.5e3, D: 0.02, ropeU: 1, ropeV: 1, compress: 60 }); for (let j = 0; j < nv; j++) this.cloth.setPin(j * nu, 1);
    this.cloth.drag = 0.11; this.cloth.visc = 0.5; this.f = 1; this.furled = false; this.phase = r() * 50; this.th = 0; this.w9 = new Float64Array(27); this.sh = new Float64Array(9).fill(1);
  }
}

/** A jib narrower than a fifth of its luff is a ribbon no sailmaker would cut: give it a width of 0.27 of the luff, a nearly level foot
 *  and a clew to leeward. Its sheet then points at the luff about a third up, as it should. Leaves properly cut jibs alone. */
function recutJib(K) {
  const l = sub(K.top, K.tack), L = len(l), c = -l[0] / L, s = l[1] / L, e = sub(K.clewP, K.tack), width = Math.abs(e[0] * s + e[1] * c); if (width > 0.2 * L || c <= 0 || s < 0.3) return false;
  const f = 0.27 * L / (s - 0.045 * c); K.clewP = [K.tack[0] - f, K.tack[1] + 0.045 * f, K.tack[2] + Math.sign(K.clewP[2] || 1) * 0.30 * f]; return true;
}
/** bring a sails.json entry to one convention */
export function normaliseSail(d) {
  const named = d.corners && !Array.isArray(d.corners), list = v => !v ? [] : Array.isArray(v) ? (Array.isArray(v[0]) ? v : [v]) : Object.values(v);
  const o = { ...d }, C = list(d.corners).map(p => p.slice()), hl = (d.headLine || []).map(p => p.slice()), an = list(d.clewAnchors || d.clewAnchor); const t = String(d.type || 'square');
  o.type = /sq/.test(t) ? 'square' : /gaff|spank|driver/.test(t) || C.length === 4 && !/jib|stay/.test(t) && d.group === 'spanker' ? 'gaff' : /stay/.test(t) ? 'staysail' : 'jib'; const K = o.K = { roach: d.roach ?? 0.06 };
  const near = (p, L) => L.reduce((m, q) => len(sub(p, q)) < len(sub(p, m)) ? q : m, L[0]);
  if (o.type === 'square') {
    const ys = C.slice().sort((a, b) => b[1] - a[1]), top = ys.slice(0, 2).sort((a, b) => a[2] - b[2]), bot = ys.slice(2).sort((a, b) => a[2] - b[2]); K.head = hl.length > 1 ? (hl[0][2] <= hl[hl.length - 1][2] ? hl : hl.reverse()) : top; K.clew = bot; K.anchor = an.length ? bot.map(p => near(p, an)) : bot.map(p => p.slice()); K.width = len(sub(K.head[0], K.head[K.head.length - 1]));
    const wd = sub(K.head[K.head.length - 1], K.head[0]), dn = sub(mix(bot[0], bot[1], 0.5), mix(top[0], top[1], 0.5)); let n = cross(dn, wd); const l = len(n); n = n.map(v => v / l); if (n[0] < 0) n = n.map(v => -v); K.fwd = n; if (named) K.roach = (d.roach || 0) / Math.max(0.5, len(dn)); // file: metres; here: fraction of the hoist
  } else {
    const down = [0, -1, 0]; K.down = down;
    if (o.type === 'gaff') { // throat, peak, clew, tack
      const x = C.slice().sort((a, b) => b[0] - a[0]), lu = x.slice(0, 2).sort((a, b) => b[1] - a[1]), le = x.slice(2).sort((a, b) => b[1] - a[1]); K.head = hl.length > 1 ? (len(sub(hl[0], lu[0])) < len(sub(hl[hl.length - 1], lu[0])) ? hl : hl.reverse()) : [lu[0], le[0]]; K.tack = lu[1]; K.clewP = le[1];
    } else if (named) { K.top = d.corners.head.slice(); K.tack = d.corners.tack.slice(); K.clewP = d.corners.clew.slice(); } else { const s = C.slice().sort((a, b) => b[1] - a[1]); K.top = s[0]; const lo = s.slice(1).sort((a, b) => b[0] - a[0]); K.tack = lo[0]; K.clewP = lo[lo.length - 1]; }
    if (o.type !== 'gaff' && d.group === 'headsails' && recutJib(K)) { o.recut = true; o.cloths = Math.round(len(sub(K.clewP, K.tack)) / 0.61); an.length = 0; } const fd = sub(K.clewP, K.tack); K.footLen = len(fd); K.footDir = fd.map(v => v / K.footLen); if (named) K.roach = -(d.roach || 0) / K.footLen; K.anchor = [an.length ? near(K.clewP, an) : K.clewP.slice()];
  }
  if (Array.isArray(d.furlTo) && Array.isArray(d.furlTo[0])) { K.furl = [d.furlTo[0], d.furlTo[d.furlTo.length - 1]];
    if (o.type === 'gaff' && len(sub(K.furl[0], K.head[0])) < 0.3 && len(sub(K.furl[1], K.head[K.head.length - 1])) < 0.3) K.furlMast = [K.head[0].slice(), K.tack.slice()]; // stows along its own gaff: the gaff stands
  } else if (d.furlTo?.a) { K.furl = [d.furlTo.a, d.furlTo.b]; if (o.type === 'gaff' && d.furlTo.mast_a) K.furlMast = [d.furlTo.mast_b, d.furlTo.mast_a]; } // standing gaff: brailed up to gaff and mast
  const Q = o.type === 'square' ? [K.head[0], K.head[K.head.length - 1], K.clew[1], K.clew[0]] : o.type === 'gaff' ? [K.head[0], K.head[K.head.length - 1], K.clewP, K.tack] : [K.top, K.top, K.clewP, K.tack];
  let n = cross(sub(Q[2], Q[0]), sub(Q[3], Q[1])); const l = len(n); K.n = n.map(v => v / l); K.quad = Q; K.c = mix(mix(Q[0], Q[1], 0.5), mix(Q[2], Q[3], 0.5), 0.5); K.area = l / 2;
  // mesh of about 0.85 x 0.65 m whatever the file proposes: the smallest sails do not need the grid of a course
  const W = o.type === 'square' ? (K.width + len(sub(K.clew[1], K.clew[0]))) / 2 : o.type === 'gaff' ? (len(sub(K.head[K.head.length - 1], K.head[0])) + K.footLen) / 2 : K.footLen * 0.85, H = o.type === 'square' ? len(sub(mix(Q[0], Q[1], 0.5), mix(Q[2], Q[3], 0.5))) : len(sub(Q[0], K.tack));
  o.nu = clamp(Math.round(W / 0.85) + 1, o.type === 'square' ? 15 : 11, 22); o.nv = clamp(Math.round(H / (o.type === 'square' ? 0.6 : 1.0)) + 1, 12, 20); return o;
}

/** the ensign flies along the lee side of the spanker: remember for every vertex the nearest bit of canvas (point, normal, in reach) */
function lookOut(f, s) {
  const N = f.near, x = f.cloth.x, X = s.cloth.x, { nu, nv } = s, J = Math.ceil(nv * 0.7), h = mix(f.def.hoist[0], f.def.hoist[1], 0.5), sg = Math.sign(dot(sub(h, s.K.c), s.K.n)), on = s.f > 0.5;
  for (let k = 0; k < f.cloth.n; k++) { const q = 3 * k, o = 7 * k; N[o + 6] = 0; if (!on) continue; let b = 1.2, m = -1; for (let i = 0; i < J * nu; i++) { const c = 3 * i, dx = x[q] - X[c], dy = x[q + 1] - X[c + 1], dz = x[q + 2] - X[c + 2], d = dx * dx + dy * dy + dz * dz; if (d < b) { b = d; m = i; } } if (m < 0) continue;
    const i = m % nu, j = (m - i) / nu, a = 3 * (m - (i ? 1 : 0)), c = 3 * (m + (i < nu - 1 ? 1 : 0)), d = 3 * (m - (j ? nu : 0)), e = 3 * (m + (j < nv - 1 ? nu : 0)), ux = X[c] - X[a], uy = X[c + 1] - X[a + 1], uz = X[c + 2] - X[a + 2], vx = X[e] - X[d], vy = X[e + 1] - X[d + 1], vz = X[e + 2] - X[d + 2]; let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = (nx * s.K.n[0] + ny * s.K.n[1] + nz * s.K.n[2] < 0 ? -sg : sg) / (Math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9);
    N[o] = X[3 * m]; N[o + 1] = X[3 * m + 1]; N[o + 2] = X[3 * m + 2]; N[o + 3] = nx * l; N[o + 4] = ny * l; N[o + 5] = nz * l; N[o + 6] = 1; }
}
function clearOf(f) { const N = f.near, { x, w, n } = f.cloth; for (let k = 0; k < n; k++) { const o = 7 * k, q = 3 * k; if (!N[o + 6] || w[k] === 0) continue; const s = 0.15 - ((x[q] - N[o]) * N[o + 3] + (x[q + 1] - N[o + 1]) * N[o + 4] + (x[q + 2] - N[o + 2]) * N[o + 5]); if (s > 0) { x[q] += s * N[o + 3]; x[q + 1] += s * N[o + 4]; x[q + 2] += s * N[o + 5]; } } }

export class Rig {
  constructor(json, { seed = 1, substeps = 5, masts = null } = {}) {
    const r = rng(seed * 31 + 5); this.r = r; this.sub = substeps; this.defs = json.sails.map(normaliseSail); this.sails = this.defs.map(d => new SailSim(d, r)); this.flags = (json.flags || []).map(d => new Flag(d, r)); this.all = [...this.sails, ...this.flags];
    let off = 0; this.table = this.all.map(s => { const e = { id: s.id, type: s.type, group: s.group || 'flag', mast: s.mast || null, offset: off, nu: s.nu, nv: s.nv, set: 1, furled: false, cloths: s.def.cloths ?? null, recut: !!s.def.recut }; off += s.nu * s.nv * 3; return e; }); this.length = off;
    this.load = new Float64Array(6); this.t = 0; this.wet = 0; this.frost = 0; this.wetT = 0; this.frostT = 0; this.fr = { g: [0, -G, 0], a: [0, 0, 0], W: new Float64Array(9), om: [0, 0, 0] }; this.tick = 0; this.masts = masts || json.masts || null; this.yards = json.yards || null; this.setupContacts(); this.tmp = [0, 0, 0]; const sp = this.sails.find(s => s.type === 'gaff'), en = this.flags.find(f => /ensign/.test(f.id)); if (sp && en) { this.ensign = en; this.driver = sp; en.near = new Float64Array(en.cloth.n * 7); en.cloth.gather = () => clearOf(en); }
  }
  /** square sails lie against their mast when aback or slatting. Mast axes come from the file, else from the yards they carry */
  setupContacts() {
    for (const s of this.sails) { if (s.type !== 'square') continue; // in light air the canvas hangs against its own yard; stays and tops it can touch come with the sail
      const y = this.yards?.[s.def.yard], C = s.cloth.caps; if (y) C.push({ a: add(y.centre, y.dir, -y.length / 2), b: add(y.centre, y.dir, y.length / 2), r: y.dia / 2 - 0.05, side: s.K.fwd, soft: true });
      for (const q of s.def.contacts || []) C.push({ a: q.a, b: q.b, r: q.r - 0.1, side: q.side, soft: true }); }
    if (this.yards && !this.masts) { // the front of the mast lies just behind the yard that is slung there: capsule from yard to yard
      const R = 0.3, front = y => add(y.centre, y.fwd, -(y.dia / 2 + 0.1) - R), lower = { course: null, lower_topsail: 'course', upper_topsail: 'lower_topsail', topgallant: 'upper_topsail', royal: 'topgallant' };
      for (const s of this.sails) { const y = s.type === 'square' && this.yards[s.def.yard]; if (!y) continue; const low = this.yards[s.mast + '_' + lower[s.def.yard.slice(s.mast.length + 1)]], b = front(y); b[1] += 0.3; const a = low ? front(low) : [b[0] + 0.03 * (b[1] - 2), 2, b[2]]; s.cloth.caps.push({ a, b, r: R, side: s.K.fwd }); }
      this.masts = {}; return;
    }
    if (!this.masts) { this.masts = {}; const by = {}; for (const q of this.sails) if (q.type === 'square') (by[q.mast] ||= []).push(q);
      for (const m in by) { const P = by[m].map(q => add(mix(q.K.head[0], q.K.head[q.K.head.length - 1], 0.5), [1, 0, 0], -0.75)), n = P.length; let sy = 0, sx = 0, yy = 0, xy = 0; for (const p of P) { sy += p[1]; sx += p[0]; yy += p[1] * p[1]; xy += p[0] * p[1]; } const d = n * yy - sy * sy, k = n > 1 && d > 1e-6 ? (n * xy - sx * sy) / d : 0, c = (sx - k * sy) / n, y1 = Math.max(...P.map(p => p[1])) + 2; this.masts[m] = { a: [c + 2 * k, 2, 0], b: [c + y1 * k, y1, 0], r: 0.32, fitted: true }; } }
    for (const s of this.sails) { const M = s.type === 'square' && this.masts[s.mast]; if (!M) continue; // never wider than the gap the yard leaves in front of the mast (upper yards hang close to thin poles)
      const h = mix(s.K.head[0], s.K.head[s.K.head.length - 1], 0.5), d = sub(M.b, M.a), t = clamp(dot(sub(h, M.a), d) / dot(d, d), 0, 1), gap = dot(sub(h, add(M.a, d, t)), s.K.fwd); s.cloth.caps.push({ a: M.a, b: M.b, r: clamp(gap - 0.12, 0.02, (M.r || 0.32) + 0.06), side: s.K.fwd }); }
  }
  /** per-sail fractions from the group fractions of a weather preset: a partly set group keeps its lowest / innermost sails */
  plan(groups) {
    const out = {}, by = {}; for (const s of this.sails) (by[s.group + '|' + (s.type === 'square' ? s.mast : '')] ||= []).push(s);
    for (const key in by) { const g = key.split('|')[0], F = groups[g] ?? 1, L = by[key]; if (L[0].type === 'square') L.sort((a, b) => a.K.c[1] - b.K.c[1]); else L.sort((a, b) => a.K.tack[0] - b.K.tack[0]); const n = L.length; L.forEach((s, i) => { const q = clamp(F * n - i, 0, 1); out[s.id] = n > 1 ? (q >= 0.5 ? 1 : 0) : F; }); }
    return out;
  }
  setWeather(p, instant = false) {
    const pl = this.plan(p.sails); const order = { fore: 0, main: 0.5, mizzen: 1 }; this.wetT = p.rain > 0 ? clamp(p.rain * 1.3, 0, 1) : 0; this.frostT = p.snow || 0; if (instant) { this.wet = this.wetT; this.frost = this.frostT; }
    for (const s of this.sails) { const t = pl[s.id]; if (t !== s.target) { const taking = t < s.target; s.delay = instant ? 0 : (order[s.mast] ?? 0.3) * 1.2 + (taking ? (45 - s.K.c[1]) : s.K.c[1]) * 0.05 + this.r() * 0.6; } s.target = t; if (instant) { if (t === 0) s.stow(); else { s.f = t; s.furled = false; s.cloth.x.set(s.cloth.rest); s.cloth.v.fill(0); s.applyStage(); } } }
    this.applyCanvas();
  }
  applyCanvas() { for (const s of this.sails) { const m = s.m; s.cloth.setMass(m.sigma * (1 + 0.45 * this.wet + 0.35 * this.frost), CANVAS.added); s.cloth.setBending(s.type === 'square' ? m.D * (1 + 0.3 * this.wet + 1.5 * this.frost) : m.D * (1 + 1.2 * this.wet + 14 * this.frost)); s.cloth.visc = 0.25 + 0.5 * this.wet + 0.3 * this.frost; } this.cw = this.wet; this.cf = this.frost; for (const f of this.flags) f.cloth.setMass(0.17 * (1 + 0.9 * this.wet + 0.3 * this.frost), 0.45); }
  shelter(s) { // velocity ratio behind the sails standing upwind on the other masts, 3 x 3 points
    const d = this.wdir, own = s.mast; for (let q = 0; q < 9; q++) { const u = (q % 3) / 2, v = Math.floor(q / 3) / 2, Q = s.K ? s.K.quad : [s.def.hoist[0], s.def.hoist[0], s.def.hoist[1], s.def.hoist[1]], P = mix(mix(Q[0], Q[1], u), mix(Q[3], Q[2], u), v); let f = 1;
      for (const o of this.sails) { if (o === s || o.mast === own && o.type === s.type || o.f < 0.15) continue; const K = o.K, dn = dot(d, K.n); if (Math.abs(dn) < 0.12) continue; const t = dot(sub(P, K.c), K.n) / dn; if (t < 1.5 || t > 70) continue; const h = add(P, d, -t), T = K.quad, yt = (T[0][1] + T[1][1]) / 2, yb = (T[2][1] + T[3][1]) / 2, b = (yt - h[1]) / Math.max(0.5, yt - yb); const L = mix(T[0], T[3], clamp(b, 0, 1)), R = mix(T[1], T[2], clamp(b, 0, 1)), e = sub(R, L), el = Math.max(1, len(e)), a = dot(sub(h, L), e) / (el * el); const sp = 1.2 + 0.07 * t, ma = Math.min(a, 1 - a) * el, mb = Math.min(b, 1 - b) * Math.max(0.5, yt - yb), cov = smooth(0.5 + ma / (2 * sp)) * smooth(0.5 + mb / (2 * sp)); f *= 1 - 0.36 * Math.exp(-t / 40) * cov * o.f; }
      const g = Math.max(0.5, f); s.sh[q] += (g - s.sh[q]) * (this.t < 0.2 ? 1 : 0.5); } }

  /** ship: {pos,R,nu,nudot}; wind: Wind. Advances the canvas by dt, fills load (body axes, about the origin) */
  step(dt, ship, wind) {
    this.t += dt; this.tick++; const { R, nu, nudot, pos } = ship, fr = this.fr; const [u, v, w, p, q, r] = nu, k = 1 - Math.exp(-dt / 0.05);
    fr.g[0] = -R[3] * G; fr.g[1] = -R[4] * G; fr.g[2] = -R[5] * G; if (ship.acc) for (let a = 0; a < 3; a++) fr.g[a] -= R[a] * ship.acc[0] + R[6 + a] * ship.acc[1];
    const a = [nudot[0] + q * w - r * v, nudot[1] + r * u - p * w, nudot[2] + p * v - q * u]; for (let i = 0; i < 3; i++) fr.a[i] += (a[i] - fr.a[i]) * k; fr.om[0] = p; fr.om[1] = q; fr.om[2] = r;
    this.al ||= [0, 0, 0]; for (let i = 0; i < 3; i++) this.al[i] += (nudot[3 + i] - this.al[i]) * k; const [ax, ay, az] = this.al, W = fr.W; W[0] = -(q * q + r * r); W[1] = p * q - az; W[2] = p * r + ay; W[3] = p * q + az; W[4] = -(p * p + r * r); W[5] = q * r - ax; W[6] = p * r - ay; W[7] = q * r + ax; W[8] = -(p * p + q * q);
    const c = Math.cos(wind.dir), s0 = Math.sin(wind.dir); this.wdir = [R[0] * c + R[6] * s0, R[1] * c + R[7] * s0, R[2] * c + R[8] * s0];
    const wr = this.wetT > this.wet ? 1 / 12 : 1 / 45; this.wet += clamp(this.wetT - this.wet, -dt * wr, dt * wr); this.frost += clamp(this.frostT - this.frost, -dt / 40, dt / 25); if (Math.abs(this.wet - this.cw) > 0.05 || Math.abs(this.frost - this.cf) > 0.05) this.applyCanvas();
    this.load.fill(0); const U = wind.U, ns0 = this.subFor(U);
    for (let si = 0; si < this.all.length; si++) {
      const s = this.all[si], isFlag = s.type === 'flag', cl = s.cloth;
      if (!isFlag) { if (s.f !== s.target) { if (s.delay > 0) s.delay -= dt; else { s.f += clamp(s.target - s.f, -dt / CANVAS.furlTime, dt / CANVAS.furlTime); s.applyStage(); } } s.furled = s.f <= 0; if (s.furled) { this.table[si].set = 0; this.table[si].furled = true; continue; } }
      if ((si + this.tick) % 10 === 0 || this.tick < 2) this.shelter(s);
      this.localWind(s, ship, wind); if (isFlag || (si + this.tick) & 1) this.turbulence(s, U, isFlag ? dt : 2 * dt, isFlag); cl.pre = isFlag ? 1 : s.spill;
      if (s === this.ensign) lookOut(s, this.driver); const ns = Math.round(ns0 * (s.fine || 1)), h = dt / ns; for (let i = 0; i < ns; i++) { cl.flip = (ns - i) & 1; cl.substep(h, fr, i === ns - 1); cl.friction(isFlag ? 0.12 : 0.55); }
      const F = cl.Fsum; for (let i = 0; i < 6; i++) this.load[i] += F[i]; const T = this.table[si]; T.set = s.f; T.furled = false;
    }
    return this.load;
  }
  subFor(U) { return Math.round(clamp(this.sub * (0.45 + U / 17), 3, 14)); } // stiffer load, smaller steps
  localWind(s, ship, wind) { // apparent wind on the canvas: 3 x 3 samples in the gust field, minus the ship's motion there, interpolated
    const { R, nu, pos } = ship, Q = s.K ? s.K.quad : [s.def.hoist[0], s.def.hoist[0], s.def.hoist[1], s.def.hoist[1]], w9 = s.w9, o = this.tmp;
    for (let q = 0; q < 9; q++) { const u = (q % 3) / 2, v = Math.floor(q / 3) / 2, P = mix(mix(Q[0], Q[1], u), mix(Q[3], Q[2], u), v), [x, y, z] = P; wind.sample(pos[0] + R[0] * x + R[1] * y + R[2] * z, pos[1] + R[3] * x + R[4] * y + R[5] * z, pos[2] + R[6] * x + R[7] * y + R[8] * z, o); const f = s.sh[q];
      w9[3 * q] = f * (R[0] * o[0] + R[3] * o[1] + R[6] * o[2]) - (nu[0] + nu[4] * z - nu[5] * y); w9[3 * q + 1] = f * (R[1] * o[0] + R[4] * o[1] + R[7] * o[2]) - (nu[1] + nu[5] * x - nu[3] * z); w9[3 * q + 2] = f * (R[2] * o[0] + R[5] * o[1] + R[8] * o[2]) - (nu[2] + nu[3] * y - nu[4] * x); }
    const W = s.cloth.wind, { nu: n, nv: m } = s; for (let j = 0; j < m; j++) { let v = 2 * j / (m - 1); const a = v >= 1 ? 1 : 0; v -= a; for (let i = 0; i < n; i++) { let u = 2 * i / (n - 1); const b = u >= 1 ? 1 : 0; u -= b; const q = 3 * (3 * a + b), k = 3 * (j * n + i); for (let c = 0; c < 3; c++) W[k + c] = (w9[q + c] * (1 - u) + w9[q + 3 + c] * u) * (1 - v) + (w9[q + 9 + c] * (1 - u) + w9[q + 12 + c] * u) * v; } }
  }
  turbulence(s, U, dt, flag) { // pressure fluctuations: large eddies over the belly, faster shiver convected to the leeches
    const { nu, nv, cloth: c } = s, pn = c.pn, w = s.w9, V = Math.hypot(w[12], w[13], w[14]);
    if (flag) { const om = 2 * Math.PI * 0.42 * V / s.fly; s.phase += om * dt; const amp = 0.55 * smooth(V / 5), kx = 2 * Math.PI * 1.15; for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const u = i / (nu - 1), y = j / (nv - 1), m = 0.35 + 0.65 * u; pn[j * nu + i] = amp * m * (Math.sin(kx * u - s.phase + 0.9 * y) + 0.45 * Math.sin(1.9 * kx * u - 1.73 * s.phase + 2.1 - 1.4 * y)); } return; }
    s.phase += V / s.scale * dt; const a = s.phase, slack = 1 - s.f, A = 0.15 + 0.25 * slack, B = 0.5 + 0.3 * slack, e = s.edge; const p1 = a * 1.1 + s.H, p2 = a * 1.9 + 2 * s.H, p3 = a * 9.5, p4 = a * 14.3 + s.H, m1 = 0.55 + 0.45 * Math.sin(a * 0.53 + s.H * 3);
    for (let j = 0, k = 0; j < nv; j++) { const v = j / (nv - 1), s1 = Math.sin(2.6 * v - p1), s2 = Math.sin(4.4 * v + p2), l1 = p3 - 9 * v, l2 = p4 + 6 * v; for (let i = 0; i < nu; i++, k++) { const u = i / (nu - 1); let n = A * (s1 * Math.cos(3.1 * u + 0.7 * p1) + 0.6 * s2 * Math.sin(5.2 * u - p2 * 0.8)); const ek = e[k]; if (ek > 0.02) n += B * m1 * ek * (Math.sin(l1 + 5 * u) + 0.6 * Math.sin(l2 - 4 * u)); pn[k] = n; } }
  }
  writeVertices(out) { let o = 0; for (const s of this.all) { const x = s.cloth.x; const m = 3 * s.nu * s.nv; for (let i = 0; i < m; i++) out[o + i] = x[i]; o += m; } return out; }
}
