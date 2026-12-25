// Sun-shaded relief of the solver's surface (band-limited synthesis on a finer grid, no interpolation artefacts).
import { Transforms, CC, SC, CS } from '../fft.js';
import { writePNG } from './png.mjs';
import { halfWidth } from '../../../shared/bottle.js';

const cache = new Map();
/** render(water, file, {S: upsampling, exaggerate: slope multiplier or 'auto', panels: 1|2}) */
export function renderRelief(w, file, { S = 4, exaggerate = 1, both = true, outline = true, label = '' } = {}) {
  const nx = w.nx * S, nz = w.nz * S, key = nx + 'x' + nz + ':' + w.Mx;
  let c = cache.get(key); if (!c) { c = { T: new Transforms(nx, nz, w.Mx, w.Mz), e: new Float64Array(nx * nz), ex: new Float64Array(nx * nz), ez: new Float64Array(nx * nz), d: new Float64Array(nx * nz) }; cache.set(key, c); }
  c.T.inversePair(w.eH, null, CC, c.e, w.eH, null, CC, c.d); c.T.inversePair(w.eH, w.NKX, SC, c.ex, w.eH, w.NKZ, CS, c.ez);
  let rms = 0, cnt = 0, emax = 0; for (let i = 0; i < nx * nz; i++) { rms += c.ex[i] ** 2 + c.ez[i] ** 2; cnt++; emax = Math.max(emax, Math.abs(c.e[i])); } rms = Math.sqrt(rms / cnt);
  const ex = exaggerate === 'auto' ? Math.min(40, Math.max(1, 0.16 / Math.max(rms, 1e-6))) : exaggerate;
  const H = both ? 2 * nz : nz, img = new Uint8Array(nx * H * 3);
  const L = (() => { const v = [-0.62, 0.42, -0.60], l = Math.hypot(...v); return v.map(q => q / l); })(), Hh = (() => { const v = [L[0], L[1] + 1, L[2]], l = Math.hypot(...v); return v.map(q => q / l); })();
  const dxf = w.Lx / nx, dzf = w.Lz / nz, ic = 1 / w.o.brkCsat;
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const p = j * nx + i, x = w.x0 + (i + 0.5) * dxf, z = w.z0 + (j + 0.5) * dzf, inside = !outline || Math.abs(z) < halfWidth(x, 0);
    let r, g, b, r2, g2, b2;
    if (!inside) { r = g = b = 26; r2 = g2 = b2 = 26; } else {
      const sx = -c.ex[p] * ex, sz = -c.ez[p] * ex, il = 1 / Math.sqrt(sx * sx + 1 + sz * sz), n0 = sx * il, n1 = il, n2 = sz * il;
      const dif = Math.max(0, n0 * L[0] + n1 * L[1] + n2 * L[2]), sp = Math.pow(Math.max(0, n0 * Hh[0] + n1 * Hh[1] + n2 * Hh[2]), 90);
      const fres = 0.03 + 0.97 * Math.pow(1 - n1, 3); // towards the horizon the sky reflection takes over
      let cr = 14 + 120 * dif + 180 * fres + 260 * sp, cg = 34 + 150 * dif + 190 * fres + 260 * sp, cb = 48 + 150 * dif + 200 * fres + 250 * sp;
      // breaking (nearest solver cell, bilinear)
      let br = 0; if (w.brkActive) { const fx = Math.min(w.nx - 1.001, Math.max(0, (i + 0.5) / S - 0.5)), fz = Math.min(w.nz - 1.001, Math.max(0, (j + 0.5) / S - 0.5)), i0 = fx | 0, j0 = fz | 0, a = fx - i0, bb = fz - j0, q = j0 * w.nx + i0, f = k => w.breakingAt(k); br = (f(q) * (1 - a) + f(q + 1) * a) * (1 - bb) + (f(q + w.nx) * (1 - a) + f(q + w.nx + 1) * a) * bb; }
      const fo = Math.min(1, br * 1.6); cr = cr * (1 - fo) + 250 * fo; cg = cg * (1 - fo) + 250 * fo; cb = cb * (1 - fo) + 246 * fo;
      r = Math.min(255, cr); g = Math.min(255, cg); b = Math.min(255, cb);
      const v = Math.max(-1, Math.min(1, c.e[p] / Math.max(emax, 1e-9))); // elevation map, symmetric
      if (v >= 0) { r2 = 240 - 30 * v; g2 = 240 - 170 * v; b2 = 240 - 200 * v; } else { r2 = 240 + 210 * v; g2 = 240 + 140 * v; b2 = 240 + 40 * v; }
      if (fo > 0.15) { r2 = 20; g2 = 20; b2 = 20; }
    }
    let o = p * 3; img[o] = r; img[o + 1] = g; img[o + 2] = b;
    if (both) { o = (p + nx * nz) * 3; img[o] = r2; img[o + 1] = g2; img[o + 2] = b2; }
  }
  writePNG(file, nx, H, img);
  return { exaggeration: ex, rmsSlope: rms, etaMax: emax };
}
