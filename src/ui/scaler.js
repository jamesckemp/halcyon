// Resolution scaler. Holds the display's own refresh rate (60, 120, 150 Hz...) by shedding pixels only when that is proven to help,
// and goes straight back to the last size that ran clean. feed() takes one frame interval in ms and returns a new scale, or 0 for no change.
export const STEPS = [1, .85, .72, .6];
const WAIT = 10000, TARGET = 1000 / 150;
export class Scaler {
  constructor(native = 99) { this.native = native; this.i = 0; this.good = 0; this.wait = WAIT; this.trial = null; this.bad = 0; this.quietUntil = 0; this.rest = 60000; this.changed = -1e9; this.clean = 0; this.ok = 0; this.climbed = null; this.clear(); }
  /** forget the current window: after a pause, a hidden tab or a change of size */
  clear() { this.win = []; this.t = 0; this.skip = 10; }
  /** the window changed, so an old verdict no longer holds; a change of weather only shortens the wait for another try */
  fresh(all = true) { if (all) { this.wait = WAIT; this.good = 0; this.rest = 60000; } else this.wait = Math.min(this.wait, 3 * WAIT); this.quietUntil = 0; this.bad = 0; }
  set(i, now) { this.i = i; this.changed = now; this.clean = now; this.bad = this.ok = 0; this.clear(); return STEPS[i]; }
  feed(ms, now) {
    if (this.skip > 0) { this.skip--; return 0; } this.win.push(ms = Math.min(ms, 100)); this.t += ms; if (this.win.length < 90 && (this.t < 1000 || this.win.length < 24)) return 0;
    const v = this.win.sort((a, b) => a - b), n = v.length, typ = v[n * .3 | 0], late = v.filter(x => x > typ * 1.45).length / n, mean = this.t / n; this.win = []; this.t = 0;
    this.native = Math.min(this.native, typ);
    const slow = typ > this.native * 1.45, miss = (late > .08 || slow) && mean > TARGET * 1.05; // a 240 Hz display is not a reason to go below full size at 150
    if (this.trial) { const T = this.trial, helped = T.slow ? typ < T.typ * .9 : mean < T.mean * .93 || !miss;
      if (miss && this.i < STEPS.length - 1 && (helped || this.i < 2)) return this.set(this.i + 1, now); // still short: a size smaller before judging
      this.trial = null; if (helped) { this.clean = now; return 0; }
      if (T.slow) this.native = T.typ; this.quietUntil = now + this.rest; this.rest *= 3; return this.set(T.i, now); } // half the pixels and no faster: a slower display, or a busy machine
    if (miss) { this.clean = now; if (++this.bad < 2 || now < this.quietUntil || this.i === STEPS.length - 1) return 0;
      if (this.climbed && now - this.climbed.at < 20000) { const c = this.climbed; this.climbed = null; this.good = c.from; this.wait = Math.min(300000, this.wait * 3); return this.set(c.from, now); } // that climb was one too many: wait longer before the next
      this.climbed = null; if (this.ok >= 12) { this.good = this.i; this.wait = WAIT; } else { this.good = this.i + 1; this.wait = Math.max(this.wait, 3 * WAIT); } this.trial = { typ, mean, slow, i: this.i }; return this.set(slow ? Math.max(2, this.i + 1) : this.i + 1, now); }
    this.bad = 0; this.ok++; if (late > .02) this.clean = Math.max(this.clean, now - this.wait * .5);
    if (this.i > 0 && now - this.clean > this.wait) { const to = this.good < this.i ? this.good : this.i - 1; this.climbed = { at: now, from: this.i }; this.good = to; return this.set(to, now); }
    return 0;
  }
}
/** the display's refresh interval, watched while nothing is being drawn */
export function watchRefresh() { const v = []; let on = true, last = 0; const f = t => { if (last && t > last) v.push(t - last); last = t; if (on) requestAnimationFrame(f); }; requestAnimationFrame(f); return () => { on = false; if (v.length < 12) return 99; v.sort((a, b) => a - b); return Math.max(3.5, v[v.length * .3 | 0]); }; }
