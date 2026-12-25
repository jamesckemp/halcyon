// The line under the title, kept like a ship's log: the steady wind by name, the sea and the roll, written up now and then and
// changed only when the change is real, not at every gust.
const FORCE = ['Calm', 'Light air', 'Light breeze', 'Gentle breeze', 'Moderate breeze', 'Fresh breeze', 'Strong breeze', 'Near gale', 'Gale', 'Strong gale', 'Storm', 'Violent storm', 'Hurricane'];
const edge = b => .836 * (b + .5) ** 1.5; // wind speed at the top of Beaufort band b, m/s
const drift = (was, v, slack) => was === null || Math.abs(v - was) > slack ? v : was;
export class Log {
  constructor(write) { this.write = write; this.force = null; this.wind = null; this.roll = null; this.hs = null; this.rolls = null; this.seas = null; this.t = 1e9; this.text = ''; }
  /** mean: the steady wind if known; speed: the gusting one, averaged here when it is not */
  step(dt, { mean, speed, Hs, roll }) {
    const near = (a, v, tau) => (a === null ? v : a + (v - a) * (1 - Math.exp(-dt / tau))); this.wind = Number.isFinite(mean) ? mean : near(this.wind, speed, 8); this.roll = near(this.roll, roll, 8); this.hs = near(this.hs, Hs, 3);
    const w = this.wind, gap = b => Math.min(.4, edge(b) * .25); if (this.force === null) { this.force = 0; while (this.force < 12 && w > edge(this.force)) this.force++; }
    while (this.force < 12 && w > edge(this.force) + gap(this.force)) this.force++; while (this.force > 0 && w < edge(this.force - 1) - gap(this.force - 1)) this.force--;
    if ((this.t += dt) < 4) return; this.seas = drift(this.seas, this.hs, this.hs < 1 ? .08 : .2); this.rolls = drift(this.rolls, this.roll, .8);
    const s = `${FORCE[this.force]}, seas ${this.seas < .15 ? 'smooth' : this.seas.toFixed(1) + ' m'}${this.rolls > .9 ? `, rolling ${this.rolls.toFixed(0)}°` : ''}`; if (s !== this.text) { this.text = s; this.t = 0; this.write(s); }
  }
}
