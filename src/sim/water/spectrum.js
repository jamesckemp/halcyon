// Linear wave relations and sea-state spectra (SI units).

export const G = 9.81, RHO = 1025, SIGMA = 0.074;

/** omega(k) for gravity-capillary waves on depth h */
export function omegaOfK(k, h, g = G, sigma = 0, rho = RHO) { return Math.sqrt((g * k + sigma * k * k * k / rho) * Math.tanh(k * h)); }

/** wavenumber of angular frequency om on depth h (gravity waves; Newton iteration) */
export function kOfOmega(om, h, g = G) {
  const k0 = om * om / g; let k = k0 / Math.sqrt(Math.tanh(k0 * h)); // Eckart's start
  for (let i = 0; i < 30; i++) {
    const t = Math.tanh(k * h), f = g * k * t - om * om, df = g * t + g * k * h * (1 - t * t), d = f / df; k -= d; if (Math.abs(d) < 1e-14 * k) break;
  }
  return k;
}

/** group velocity d omega / dk of gravity waves */
export function groupVelocity(k, h, g = G) { const kh = k * h, c = Math.sqrt(g * Math.tanh(kh) / k); return 0.5 * c * (1 + (kh > 300 ? 0 : 2 * kh / Math.sinh(2 * kh))); }

/** JONSWAP shape in omega (not normalised): omega^-5 exp(-5/4 (op/om)^4) gamma^r */
export function jonswap(om, op, gamma = 3.3) {
  if (om <= 0) return 0; const s = om <= op ? 0.07 : 0.09, r = Math.exp(-0.5 * ((om / op - 1) / s) ** 2);
  return Math.pow(om, -5) * Math.exp(-1.25 * Math.pow(op / om, 4)) * Math.pow(gamma, r);
}

/** Kitaigorodskii depth factor of the TMA spectrum (Bouws et al. 1985): tanh^2(kh) / (1 + 2kh/sinh 2kh) */
export function tmaFactor(om, h, g = G) { const k = kOfOmega(om, h, g), kh = k * h, t = Math.tanh(kh); return t * t / (1 + (kh > 300 ? 0 : 2 * kh / Math.sinh(2 * kh))); }

function lgamma(x) { // Lanczos
  const c = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
  let y = x, t = x + 5.5; t -= (x + 0.5) * Math.log(t); let s = 1.000000000190015; for (let j = 0; j < 6; j++) s += c[j] / ++y; return -t + Math.log(2.5066282746310005 * s / x);
}
/** cos-2s directional spreading, integral over theta = 1 (Longuet-Higgins et al. 1963; Mitsuyasu et al. 1975) */
export function cos2s(dTheta, s) {
  const c = Math.cos(0.5 * dTheta); if (c <= 0) return 0;
  return Math.exp(lgamma(s + 1) - lgamma(s + 0.5)) / (2 * Math.sqrt(Math.PI)) * Math.pow(c * c, s);
}

/** deterministic generator (mulberry32) */
export function rng(seed) { let a = (seed >>> 0) || 1; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

/**
 * finite-depth factor of the second-order (bound) harmonic of a narrow-banded wave: eta = a cos th + (k a^2 / 2) D+ cos 2th,
 * D+ = cosh kh (2 + cosh 2kh) / (2 sinh^3 kh) -> 1 in deep water. Narrow-band skewness = 3 k sigma D+ (Tayfun 1980).
 */
export function secondOrderFactor(kh) { if (kh > 20) return 1; const s = Math.sinh(kh); return Math.cosh(kh) * (2 + Math.cosh(2 * kh)) / (2 * s * s * s); }
