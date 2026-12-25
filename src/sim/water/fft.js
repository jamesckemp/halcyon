// Complex 2-D FFT kernel and the cosine/sine transforms built on it.
//
// Sizes: N = 2^a or 3*2^a in each direction (192 = 3*64, 96 = 3*32, 256, 128 ...).
// Kernel: in place, e^{+i...} sign, unnormalised, decimation in time on pre-permuted input, radix 4 (one radix-2 stage
// when a is odd, one radix-3 stage last when N has the factor 3). The x direction is transformed row by row; the z
// direction with the butterflies between whole rows, so that every inner loop runs over contiguous memory.
//
// Cosine basis (rigid walls): a field f on the cell-centred grid x_i = (i + 1/2) dx is
//     f_ij = sum_{m,n} a_mn cos(pi m (i+1/2)/Nx) cos(pi n (j+1/2)/Nz)
// and its x / z derivatives are sine series in that direction. Two real fields are packed into the real and imaginary
// part of ONE complex FFT of the same size (Makhoul's even/odd reordering in both directions), so a real 2-D DCT or
// DST costs half a complex FFT.
//
// Spectral arrays hold the retained band only: by default Mx = Nx/2, Mz = Nz/2 modes (index n*Mx + m), which is the
// "half rule": products of up to three band-limited fields are alias free on the Nx x Nz grid. Any Mx <= Nx is legal
// (pure synthesis on a coarse grid uses Mx = Nx).

const TAU = 2 * Math.PI;

function factor(n) {
  let three = 0, p = n;
  if (p % 3 === 0) { three = 1; p /= 3; }
  let a = 0; while (p > 1 && p % 2 === 0) { p /= 2; a++; }
  if (p !== 1 || n < 4) throw new Error(`FFT size ${n} must be 2^a or 3*2^a (>= 4)`);
  return { three, a, P: 1 << a };
}

/** storage position of logical input index n, so that the stage sequence leaves natural order */
function permutation(n) {
  const { three, a, P } = factor(n), perm = new Int32Array(n);
  const rev = q => { let r = 0; for (let b = 0; b < a; b++) { r = (r << 1) | (q & 1); q >>= 1; } return r; };
  if (three) for (let i = 0; i < n; i++) perm[i] = (i % 3) * P + rev((i / 3) | 0);
  else for (let i = 0; i < n; i++) perm[i] = rev(i);
  return perm;
}

/** per-stage twiddles: radix-4 stages store (w, w^2, w^3) for j < h, with w = e^{2 pi i j / 4h} */
function plan(n) {
  const { three, a, P } = factor(n), stages = [];
  let h = 1;
  if (a & 1) { stages.push({ r: 2, h: 1 }); h = 2; }
  for (; 4 * h <= P; h *= 4) {
    const tw = new Float64Array(6 * h);
    for (let j = 0; j < h; j++) for (let p = 1; p <= 3; p++) { const t = TAU * j * p / (4 * h); tw[6 * j + 2 * p - 2] = Math.cos(t); tw[6 * j + 2 * p - 1] = Math.sin(t); }
    stages.push({ r: 4, h, tw });
  }
  if (three) {
    const tw = new Float64Array(4 * P);
    for (let k = 0; k < P; k++) { const t = TAU * k / n; tw[4 * k] = Math.cos(t); tw[4 * k + 1] = Math.sin(t); tw[4 * k + 2] = Math.cos(2 * t); tw[4 * k + 3] = Math.sin(2 * t); }
    stages.push({ r: 3, h: P, tw });
  }
  return stages;
}

const S3 = Math.sqrt(3) / 2;

/** transform every row (length nx complex) of d in place */
function fftRows(d, nx, nz, stages) {
  const rowLen = 2 * nx;
  for (let j = 0; j < nz; j++) {
    const o = j * rowLen, end = o + rowLen;
    for (let s = 0; s < stages.length; s++) {
      const st = stages[s], h = st.h, h2 = 2 * h, tw = st.tw;
      if (st.r === 2) {
        for (let p = o; p < end; p += 4) { const ar = d[p], ai = d[p + 1], br = d[p + 2], bi = d[p + 3]; d[p] = ar + br; d[p + 1] = ai + bi; d[p + 2] = ar - br; d[p + 3] = ai - bi; }
      } else if (st.r === 4) {
        if (h === 1) {
          for (let p = o; p < end; p += 8) {
            const a0r = d[p], a0i = d[p + 1], b1r = d[p + 2], b1i = d[p + 3], b2r = d[p + 4], b2i = d[p + 5], b3r = d[p + 6], b3i = d[p + 7];
            const t0r = a0r + b1r, t0i = a0i + b1i, t1r = a0r - b1r, t1i = a0i - b1i, t2r = b2r + b3r, t2i = b2i + b3i, t3r = b2r - b3r, t3i = b2i - b3i;
            d[p] = t0r + t2r; d[p + 1] = t0i + t2i; d[p + 4] = t0r - t2r; d[p + 5] = t0i - t2i;
            d[p + 2] = t1r - t3i; d[p + 3] = t1i + t3r; d[p + 6] = t1r + t3i; d[p + 7] = t1i - t3r;
          }
        } else {
          const blk = 8 * h;
          for (let b = o; b < end; b += blk) {
            for (let j2 = 0, t = 0; j2 < h2; j2 += 2, t += 6) {
              const p0 = b + j2, p1 = p0 + h2, p2 = p1 + h2, p3 = p2 + h2;
              const w1r = tw[t], w1i = tw[t + 1], w2r = tw[t + 2], w2i = tw[t + 3], w3r = tw[t + 4], w3i = tw[t + 5];
              const a0r = d[p0], a0i = d[p0 + 1];
              let xr = d[p1], xi = d[p1 + 1]; const b1r = xr * w2r - xi * w2i, b1i = xr * w2i + xi * w2r;
              xr = d[p2]; xi = d[p2 + 1]; const b2r = xr * w1r - xi * w1i, b2i = xr * w1i + xi * w1r;
              xr = d[p3]; xi = d[p3 + 1]; const b3r = xr * w3r - xi * w3i, b3i = xr * w3i + xi * w3r;
              const t0r = a0r + b1r, t0i = a0i + b1i, t1r = a0r - b1r, t1i = a0i - b1i, t2r = b2r + b3r, t2i = b2i + b3i, t3r = b2r - b3r, t3i = b2i - b3i;
              d[p0] = t0r + t2r; d[p0 + 1] = t0i + t2i; d[p2] = t0r - t2r; d[p2 + 1] = t0i - t2i;
              d[p1] = t1r - t3i; d[p1 + 1] = t1i + t3r; d[p3] = t1r + t3i; d[p3 + 1] = t1i - t3r;
            }
          }
        }
      } else { // radix 3, last stage, thirds of length h
        for (let k2 = 0, t = 0; k2 < h2; k2 += 2, t += 4) {
          const p0 = o + k2, p1 = p0 + h2, p2 = p1 + h2;
          const ar = d[p0], ai = d[p0 + 1];
          let xr = d[p1], xi = d[p1 + 1]; const br = xr * tw[t] - xi * tw[t + 1], bi = xr * tw[t + 1] + xi * tw[t];
          xr = d[p2]; xi = d[p2 + 1]; const cr = xr * tw[t + 2] - xi * tw[t + 3], ci = xr * tw[t + 3] + xi * tw[t + 2];
          const sr = br + cr, si = bi + ci, dr = (br - cr) * S3, di = (bi - ci) * S3, mr = ar - 0.5 * sr, mi = ai - 0.5 * si;
          d[p0] = ar + sr; d[p0 + 1] = ai + si; d[p1] = mr - di; d[p1 + 1] = mi + dr; d[p2] = mr + di; d[p2 + 1] = mi - dr;
        }
      }
    }
  }
}

/** transform along z: butterflies between rows, inner loops along x */
function fftCols(d, nx, nz, stages) {
  const R = 2 * nx, total = R * nz;
  for (let s = 0; s < stages.length; s++) {
    const st = stages[s], h = st.h, tw = st.tw, hR = h * R;
    if (st.r === 2) {
      for (let b = 0; b < total; b += 2 * R) {
        for (let p = b, e = b + R; p < e; p++) { const a = d[p], c = d[p + R]; d[p] = a + c; d[p + R] = a - c; }
      }
    } else if (st.r === 4) {
      for (let b = 0; b < total; b += 4 * hR) {
        for (let j = 0, t = 0; j < h; j++, t += 6) {
          const w1r = tw[t], w1i = tw[t + 1], w2r = tw[t + 2], w2i = tw[t + 3], w3r = tw[t + 4], w3i = tw[t + 5];
          let p0 = b + j * R; const e = p0 + R;
          if (j === 0) {
            for (; p0 < e; p0 += 2) {
              const p1 = p0 + hR, p2 = p1 + hR, p3 = p2 + hR;
              const a0r = d[p0], a0i = d[p0 + 1], b1r = d[p1], b1i = d[p1 + 1], b2r = d[p2], b2i = d[p2 + 1], b3r = d[p3], b3i = d[p3 + 1];
              const t0r = a0r + b1r, t0i = a0i + b1i, t1r = a0r - b1r, t1i = a0i - b1i, t2r = b2r + b3r, t2i = b2i + b3i, t3r = b2r - b3r, t3i = b2i - b3i;
              d[p0] = t0r + t2r; d[p0 + 1] = t0i + t2i; d[p2] = t0r - t2r; d[p2 + 1] = t0i - t2i;
              d[p1] = t1r - t3i; d[p1 + 1] = t1i + t3r; d[p3] = t1r + t3i; d[p3 + 1] = t1i - t3r;
            }
          } else {
            for (; p0 < e; p0 += 2) {
              const p1 = p0 + hR, p2 = p1 + hR, p3 = p2 + hR;
              const a0r = d[p0], a0i = d[p0 + 1];
              let xr = d[p1], xi = d[p1 + 1]; const b1r = xr * w2r - xi * w2i, b1i = xr * w2i + xi * w2r;
              xr = d[p2]; xi = d[p2 + 1]; const b2r = xr * w1r - xi * w1i, b2i = xr * w1i + xi * w1r;
              xr = d[p3]; xi = d[p3 + 1]; const b3r = xr * w3r - xi * w3i, b3i = xr * w3i + xi * w3r;
              const t0r = a0r + b1r, t0i = a0i + b1i, t1r = a0r - b1r, t1i = a0i - b1i, t2r = b2r + b3r, t2i = b2i + b3i, t3r = b2r - b3r, t3i = b2i - b3i;
              d[p0] = t0r + t2r; d[p0 + 1] = t0i + t2i; d[p2] = t0r - t2r; d[p2 + 1] = t0i - t2i;
              d[p1] = t1r - t3i; d[p1 + 1] = t1i + t3r; d[p3] = t1r + t3i; d[p3 + 1] = t1i - t3r;
            }
          }
        }
      }
    } else {
      for (let k = 0, t = 0; k < h; k++, t += 4) {
        const w1r = tw[t], w1i = tw[t + 1], w2r = tw[t + 2], w2i = tw[t + 3];
        let p0 = k * R; const e = p0 + R;
        for (; p0 < e; p0 += 2) {
          const p1 = p0 + hR, p2 = p1 + hR;
          const ar = d[p0], ai = d[p0 + 1];
          let xr = d[p1], xi = d[p1 + 1]; const br = xr * w1r - xi * w1i, bi = xr * w1i + xi * w1r;
          xr = d[p2]; xi = d[p2 + 1]; const cr = xr * w2r - xi * w2i, ci = xr * w2i + xi * w2r;
          const sr = br + cr, si = bi + ci, dr = (br - cr) * S3, di = (bi - ci) * S3, mr = ar - 0.5 * sr, mi = ai - 0.5 * si;
          d[p0] = ar + sr; d[p0 + 1] = ai + si; d[p1] = mr - di; d[p1 + 1] = mi + dr; d[p2] = mr + di; d[p2 + 1] = mi - dr;
        }
      }
    }
  }
}

export const CC = 0, SC = 1, CS = 2; // cos-cos, sin(x)-cos(z), cos(x)-sin(z)

/**
 * Paired real cosine/sine transforms on an nx x nz cell-centred grid with Mx x Mz retained modes.
 * Physical arrays: Float64Array(nx*nz), index j*nx + i.  Spectral arrays: Float64Array(Mx*Mz), index n*Mx + m.
 */
export class Transforms {
  constructor(nx, nz, Mx = nx >> 1, Mz = nz >> 1) {
    if (nx & 1 || nz & 1) throw new Error('grid sizes must be even');
    if (Mx > nx || Mz > nz) throw new Error('at most N modes per direction');
    this.nx = nx; this.nz = nz; this.Mx = Mx; this.Mz = Mz;
    this.sx = plan(nx); this.sz = plan(nz);
    this.work = new Float64Array(2 * nx * nz);
    const px = permutation(nx), pz = permutation(nz);
    const mk = N => i => (i & 1) ? N - 1 - ((i - 1) >> 1) : i >> 1; // Makhoul reordering
    const rx = mk(nx), rz = mk(nz);
    // inverse: where DFT bin +-m goes; forward: where grid point i goes
    this.posX = new Int32Array(Mx); this.negX = new Int32Array(Mx); this.posZ = new Int32Array(Mz); this.negZ = new Int32Array(Mz);
    for (let m = 0; m < Mx; m++) { this.posX[m] = 2 * px[m]; this.negX[m] = 2 * px[(nx - m) % nx]; }
    for (let n = 0; n < Mz; n++) { this.posZ[n] = 2 * nx * pz[n]; this.negZ[n] = 2 * nx * pz[(nz - n) % nz]; }
    this.fwdX = new Int32Array(nx); this.fwdZ = new Int32Array(nz);
    for (let i = 0; i < nx; i++) this.fwdX[i] = 2 * px[rx(i)];
    for (let j = 0; j < nz; j++) this.fwdZ[j] = 2 * nx * pz[rz(j)];
    this.outZ = new Int32Array(nz); for (let j = 0; j < nz; j++) this.outZ[j] = 2 * nx * rz(j);
    // natural-order bins for the forward post-processing
    this.natPX = new Int32Array(Mx); this.natNX = new Int32Array(Mx); this.natPZ = new Int32Array(Mz); this.natNZ = new Int32Array(Mz);
    for (let m = 0; m < Mx; m++) { this.natPX[m] = 2 * m; this.natNX[m] = 2 * ((nx - m) % nx); }
    for (let n = 0; n < Mz; n++) { this.natPZ[n] = 2 * nx * n; this.natNZ[n] = 2 * nx * ((nz - n) % nz); }
    // half-sample phase factors t_m = e^{i pi m / 2N}
    const ph = (N, M) => { const a = new Float64Array(2 * M); for (let m = 0; m < M; m++) { a[2 * m] = Math.cos(Math.PI * m / (2 * N)); a[2 * m + 1] = Math.sin(Math.PI * m / (2 * N)); } return a; };
    this.tx = ph(nx, Mx); this.tz = ph(nz, Mz);
    // inverse coefficients alpha+ per mode: cos -> t/2, sin -> -i t/2 (m = 0: cos -> 1/2 written twice, sin -> 0)
    const al = (t, M) => { const c = new Float64Array(2 * M), s = new Float64Array(2 * M); for (let m = 0; m < M; m++) { c[2 * m] = 0.5 * t[2 * m]; c[2 * m + 1] = 0.5 * t[2 * m + 1]; if (m) { s[2 * m] = 0.5 * t[2 * m + 1]; s[2 * m + 1] = -0.5 * t[2 * m]; } } return [c, s]; };
    [this.acx, this.asx] = al(this.tx, Mx); [this.acz, this.asz] = al(this.tz, Mz);
    this.norm = new Float64Array(Mx * Mz);
    for (let n = 0; n < Mz; n++) for (let m = 0; m < Mx; m++) this.norm[n * Mx + m] = 0.25 * (m ? 2 : 1) * (n ? 2 : 1) / (nx * nz);
  }

  /**
   * Synthesis of two real fields from band spectra. type: CC, SC (sine in x) or CS (sine in z).
   * mulA/mulB: optional per-mode multiplier arrays (same indexing as the spectra).
   */
  inversePair(specA, mulA, typeA, outA, specB, mulB, typeB, outB) {
    const { nx, nz, Mx, Mz, work: w, posX, negX, posZ, negZ } = this;
    w.fill(0);
    const axA = typeA === SC ? this.asx : this.acx, azA = typeA === CS ? this.asz : this.acz;
    const axB = typeB === SC ? this.asx : this.acx, azB = typeB === CS ? this.asz : this.acz;
    for (let n = 0, q = 0; n < Mz; n++) {
      const bAr = azA[2 * n], bAi = azA[2 * n + 1], bBr = azB[2 * n], bBi = azB[2 * n + 1], zp = posZ[n], zn = negZ[n];
      for (let m = 0; m < Mx; m++, q++) {
        const a = mulA ? specA[q] * mulA[q] : specA[q], b = mulB ? specB[q] * mulB[q] : specB[q];
        if (a === 0 && b === 0) continue;
        const aAr = axA[2 * m], aAi = axA[2 * m + 1], aBr = axB[2 * m], aBi = axB[2 * m + 1];
        // P = alpha*beta, Q = conj(alpha)*beta for each field
        const x1 = aAr * bAr, x2 = aAi * bAi, x3 = aAr * bAi, x4 = aAi * bAr;
        const pAr = a * (x1 - x2), pAi = a * (x3 + x4), qAr = a * (x1 + x2), qAi = a * (x3 - x4);
        const y1 = aBr * bBr, y2 = aBi * bBi, y3 = aBr * bBi, y4 = aBi * bBr;
        const pBr = b * (y1 - y2), pBi = b * (y3 + y4), qBr = b * (y1 + y2), qBi = b * (y3 - y4);
        const xp = posX[m], xn = negX[m];
        let p = zp + xp; w[p] += pAr - pBi; w[p + 1] += pAi + pBr;        // D( m, n) = aP + i bP'
        p = zn + xn; w[p] += pAr + pBi; w[p + 1] += pBr - pAi;            // D(-m,-n) = conj
        p = zp + xn; w[p] += qAr - qBi; w[p + 1] += qAi + qBr;            // D(-m, n) = aQ + i bQ'
        p = zn + xp; w[p] += qAr + qBi; w[p + 1] += qBr - qAi;            // D( m,-n) = conj
      }
    }
    fftRows(w, nx, nz, this.sx); fftCols(w, nx, nz, this.sz);
    const half = nx >> 1, last = 2 * (nx - 1);
    const sxA = typeA === SC ? -1 : 1, sxB = typeB === SC ? -1 : 1;
    for (let j = 0; j < nz; j++) {
      const base = this.outZ[j], o = j * nx, odd = j & 1;
      const szA = (typeA === CS && odd) ? -1 : 1, szB = (typeB === CS && odd) ? -1 : 1;
      const eA = szA, oA = szA * sxA, eB = szB, oB = szB * sxB;
      for (let r = 0, p = base, pr = base + last, i = o; r < half; r++, p += 2, pr -= 2, i += 2) {
        outA[i] = eA * w[p]; outB[i] = eB * w[p + 1];
        outA[i + 1] = oA * w[pr]; outB[i + 1] = oB * w[pr + 1];
      }
    }
  }

  /** Analysis (cos-cos) of two real fields into band spectra; mask (0/1 per mode) optional. */
  forwardPair(inA, specA, inB, specB, mask) {
    const { nx, nz, Mx, Mz, work: w, fwdX, fwdZ, tx, tz, norm, natPX, natNX, natPZ, natNZ } = this;
    if (inB) for (let j = 0; j < nz; j++) { const zb = fwdZ[j], o = j * nx; for (let i = 0; i < nx; i++) { const p = zb + fwdX[i]; w[p] = inA[o + i]; w[p + 1] = inB[o + i]; } }
    else for (let j = 0; j < nz; j++) { const zb = fwdZ[j], o = j * nx; for (let i = 0; i < nx; i++) { const p = zb + fwdX[i]; w[p] = inA[o + i]; w[p + 1] = 0; } }
    fftRows(w, nx, nz, this.sx); fftCols(w, nx, nz, this.sz);
    for (let n = 0, q = 0; n < Mz; n++) {
      const sr = tz[2 * n], si = tz[2 * n + 1], zp = natPZ[n], zn = natNZ[n];
      for (let m = 0; m < Mx; m++, q++) {
        if (mask && mask[q] === 0) { specA[q] = 0; if (specB) specB[q] = 0; continue; }
        const tr = tx[2 * m], ti = tx[2 * m + 1];
        const pr = tr * sr - ti * si, pi = tr * si + ti * sr;   // P = t s
        const qr = tr * sr + ti * si, qi = tr * si - ti * sr;   // Q = conj(t) s
        const xp = natPX[m], xn = natNX[m];
        let p = zp + xp; const u1r = w[p], u1i = w[p + 1];      // U( m, n)
        p = zn + xn; const u2r = w[p], u2i = w[p + 1];          // U(-m,-n)
        p = zp + xn; const u3r = w[p], u3i = w[p + 1];          // U(-m, n)
        p = zn + xp; const u4r = w[p], u4i = w[p + 1];          // U( m,-n)
        // C = P U1 + conj(P) U2 + Q U3 + conj(Q) U4
        const cr = pr * (u1r + u2r) - pi * (u1i - u2i) + qr * (u3r + u4r) - qi * (u3i - u4i);
        const ci = pr * (u1i + u2i) + pi * (u1r - u2r) + qr * (u3i + u4i) + qi * (u3r - u4r);
        const s = norm[q]; specA[q] = s * cr; if (specB) specB[q] = s * ci;
      }
    }
  }
}

/** plain complex 2-D FFT (sign +, unnormalised, natural order in and out); used by tests and diagnostics */
export function fft2(data, nx, nz) {
  const px = permutation(nx), pz = permutation(nz), tmp = new Float64Array(data.length);
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { const s = 2 * (j * nx + i), d = 2 * (pz[j] * nx + px[i]); tmp[d] = data[s]; tmp[d + 1] = data[s + 1]; }
  fftRows(tmp, nx, nz, plan(nx)); fftCols(tmp, nx, nz, plan(nz)); data.set(tmp); return data;
}

/** 1-D complex FFT (sign +, unnormalised). Write the input with put(k, re, im) (any order), run(), read natural order. */
export class FFT1 {
  constructor(n) { this.n = n; this.stages = plan(n); const p = permutation(n); this.pos = new Int32Array(n); for (let i = 0; i < n; i++) this.pos[i] = 2 * p[i]; this.d = new Float64Array(2 * n); }
  clear() { this.d.fill(0); }
  run() { fftRows(this.d, this.n, 1, this.stages); return this.d; }
}
