// How one weather turns into another. Foul weather: the sun goes first, then cloud gathers, and only then does rain or snow
// start. Clearing: the rain stops, the cloud thins, and the sun comes back last. Light is blended in log space, as the eye sees it.
const EPS = .004;
const logMix = (a, b, k) => Math.exp(Math.log(a + EPS) + (Math.log(b + EPS) - Math.log(a + EPS)) * k) - EPS;
const FALLS = ['rain', 'snow', 'lightning'], SKY = ['cloud', 'cloudDark', 'fog', 'spray'];
export class Turn {
  constructor(W) { this.W = W; this.to = null; this.foul = false; }
  /** W: the weather on show, changed in place. T: the preset being turned to. */
  step(T, dt) {
    const W = this.W, K = t => 1 - Math.exp(-dt / t); if (T !== this.to) { this.to = T; this.foul = T.cloud + T.fog > W.cloud + W.fog + .02; }
    const foul = this.foul, overcast = !foul || T.cloud < .05 || W.cloud >= .65 * T.cloud;
    for (const n in T) { if (typeof T[n] !== 'number') continue; const k = FALLS.includes(n) ? (T[n] > W[n] ? (overcast ? K(4) : 0) : K(1.5)) : SKY.includes(n) ? K(foul ? 3 : 4) : K(3.5); W[n] += (T[n] - W[n]) * k; }
    for (const c in T.light) { const k = c === 'sun' ? K(foul ? 1.2 : 7) : K(foul ? 3 : 4); for (let i = 0; i < 3; i++) W.light[c][i] = logMix(W.light[c][i], T.light[c][i], k); }
    W.label = T.label;
  }
}
