// Everything here is synthesised: no samples. The sea's sound is heard "through glass" and opens up as you lean in.
export class Sound {
  constructor() { this.on = false; this.making = this.stock(); }
  /** the raw noise, made a little at a time while the page is idle, so that the first press of Sound does not stop the picture */
  *noise(name, sec) {
    const rate = 48000, n = sec * rate, b = this[name] = new AudioBuffer({ numberOfChannels: 2, length: n, sampleRate: rate }), f = rate / 2; for (let ch = 0; ch < 2; ch++) { const d = b.getChannelData(ch); let l = 0, p = 0, q = 0, r = 0;
      for (let i = 0; i < n;) { const e = Math.min(n, i + 8192); if (name === 'brown') for (; i < e; i++) d[i] = (l = (l + .02 * (Math.random() * 2 - 1)) / 1.02) * 3.5; else if (name === 'pink') for (; i < e; i++) { const w = Math.random() * 2 - 1; p = .99765 * p + w * .099; q = .963 * q + w * .2965; r = .57 * r + w * 1.0526; d[i] = (p + q + r + w * .1848) * .16; } else for (; i < e; i++) d[i] = Math.random() * 2 - 1; yield; }
      for (let i = 0; i < f; i++) { const k = i / f; d[i] = d[i] * k + d[n - f + i] * (1 - k); } yield; } }
  *stock() { yield* this.noise('brown', 9); yield* this.noise('pink', 8); yield* this.noise('white', 5); }
  /** called behind the loading screen: opening the audio device holds the page up for 150 ms or more the first time. It stays silent and asleep */
  prepare() { try { this.c = new AudioContext(); this.c.suspend(); } catch { this.c = null; } const later = window.requestIdleCallback || (f => setTimeout(f, 30)), go = () => { const t = performance.now(); let r; do r = this.making.next(); while (!r.done && performance.now() - t < 1); if (!r.done) later(go); }; later(go); }
  src(buf, trim = .5) { const s = this.c.createBufferSource(); s.buffer = buf; s.loop = true; s.loopEnd = buf.duration - trim; s.start(0, Math.random() * (buf.duration - 1)); return s; }
  bq(type, f, q = .7) { const b = this.c.createBiquadFilter(); b.type = type; b.frequency.value = f; b.Q.value = q; return b; }
  g(v = 0) { const g = this.c.createGain(); g.gain.value = v; return g; }
  start() {
    if (this.master) { this.c.resume(); this.on = true; this.master.gain.setTargetAtTime(.9, this.c.currentTime, .5); return; }
    // the crack of thunder is rounded off just under full scale instead of clipping
    const c = this.c ||= new AudioContext(); c.resume(); this.on = true; const m = this.master = this.g(0); const cmp = c.createDynamicsCompressor(); cmp.threshold.value = -8; const round = c.createWaveShaper(), half = this.g(.5); round.curve = Float32Array.from({ length: 4097 }, (_, i) => { const y = (i / 2048 - 1) * 2, a = Math.abs(y); return Math.sign(y) * (a < .7 ? a : .7 + .28 * Math.tanh((a - .7) / .28)); }); m.connect(cmp).connect(half).connect(round).connect(c.destination); m.gain.setTargetAtTime(.9, c.currentTime, 1.2);
    this.glass = this.bq('lowpass', 1500, .5); this.res = this.bq('peaking', 620, 1.6); this.res.gain.value = 5; this.wx = this.g(1); this.bed = this.g(1); this.bed.connect(this.glass); this.glass.connect(this.res).connect(this.wx).connect(m); // bed: wind and sea, which give way to thunder; wx: everything that stops when time is held
    while (!this.making.next().done); // whatever is not made yet
    const chain = (buf, ...n) => { const s = this.src(buf); let a = s; for (const x of n) { a.connect(x); a = x; } a.connect(this.bed); return n; };
    [this.windBP, this.windG] = chain(this.pink, this.bq('bandpass', 380, .8), this.g()); [this.howl, this.howlG] = chain(this.pink, this.bq('bandpass', 760, 16), this.g()); [this.howl2, this.howl2G] = chain(this.pink, this.bq('bandpass', 1130, 22), this.g());
    [this.seaLP, this.seaG] = chain(this.brown, this.bq('lowpass', 420, .4), this.g()); [this.washBP, this.washG] = chain(this.pink, this.bq('bandpass', 1500, .5), this.g()); [this.rainHP, this.rainG] = chain(this.white, this.bq('highpass', 2600, .4), this.g()); [, this.pourG] = chain(this.pink, this.bq('bandpass', 700, .5), this.g()); [, this.hushG] = chain(this.pink, this.bq('lowpass', 240, .3), this.g());
    // the study itself: a clock and a very quiet room tone, outside the glass
    const rs = this.src(this.brown), rf = this.bq('lowpass', 160), rg = this.g(.10); rs.connect(rf).connect(rg).connect(m); this.nextTick = c.currentTime + .5; this.tk = 0; this.nextDrop = 0; this.nextCreak = c.currentTime + 2; this.nextLap = 0;
  }
  stop() { this.on = false; if (this.c) { this.master.gain.setTargetAtTime(0, this.c.currentTime, .15); setTimeout(() => { if (!this.on) this.c.suspend(); }, 700); } }
  /** the page is hidden or shown again */
  sleep(h) { if (!this.on || !this.c) return; if (!h) { this.c.resume(); this.master.gain.setTargetAtTime(.9, this.c.currentTime, .3); return; } this.master.gain.setTargetAtTime(0, this.c.currentTime, .05); setTimeout(() => { if (document.hidden) this.c.suspend(); }, 200); }
  ping(f, t, a, d, out = this.master, type = 'sine') { const o = this.c.createOscillator(), g = this.g(0); o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(a, t + .0015); g.gain.exponentialRampToValueAtTime(1e-5, t + d); o.connect(g).connect(out); o.start(t); o.stop(t + d + .02); return o; }
  tap(k = 1) { if (!this.on) return; const t = this.c.currentTime; for (const [f, a, d] of [[2380, .10, .5], [4170, .05, .28], [6690, .03, .16], [870, .05, .09]]) this.ping(f * (.98 + Math.random() * .04), t, a * k, d); }
  thunder(delay = .7) {
    if (!this.on) return; const c = this.c, t = c.currentTime + delay; const s = c.createBufferSource(); s.buffer = this.brown; const f = this.bq('lowpass', 900, .4), g = this.g(0); f.frequency.setValueAtTime(1400, t); f.frequency.exponentialRampToValueAtTime(180, t + 6); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(3, t + .02); g.gain.exponentialRampToValueAtTime(1.1, t + .5); let a = t + .5; const b = this.bed.gain; b.cancelScheduledValues(t); b.setTargetAtTime(.55, t, .05); b.setTargetAtTime(1, t + 2.5, 1.8); for (let i = 0; i < 7; i++) { a += .2 + Math.random() * .5; g.gain.linearRampToValueAtTime((.9 + Math.random() * .7) * Math.exp(-i * .18), a); } g.gain.exponentialRampToValueAtTime(1e-4, a + 1.8); s.connect(f).connect(g).connect(this.res); s.start(t, Math.random()); s.stop(a + 2); }
  creak(k) { const c = this.c, t = c.currentTime + .02, d = .25 + Math.random() * .7; const o = c.createOscillator(), g = this.g(0), f = this.bq('bandpass', 420 + Math.random() * 500, 7), f2 = this.bq('bandpass', 1300, 3); o.type = 'sawtooth'; const b = 38 + Math.random() * 40; o.frequency.setValueAtTime(b, t); o.frequency.linearRampToValueAtTime(b * (.7 + Math.random() * .9), t + d); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.12 * k, t + d * .3); g.gain.linearRampToValueAtTime(0, t + d); o.connect(f).connect(g); o.connect(f2).connect(g); g.connect(this.glass); o.start(t); o.stop(t + d + .05); }
  update({ weather: W, wind, rollRate, Hs, dist, held }) {
    if (!this.on || !this.c) return; const c = this.c, t = c.currentTime, S = (p, v, k = .25) => p.setTargetAtTime(v, t, k); const sp = Math.hypot(...wind), n = Math.min(1, sp / 26);
    S(this.wx.gain, held ? 0 : 1, .3); const hushed = 1 - .45 * W.snow;
    const near = Math.min(1, Math.max(0, (420 - dist) / 330)); S(this.glass.frequency, 2200 + 7900 * near ** 1.6); S(this.res.gain, 6 * (1 - near)); const v = .55 + .6 * near;
    S(this.windBP.frequency, 260 + 620 * n); S(this.windG.gain, v * hushed * (.02 + 1.15 * n ** 1.25)); S(this.howl.frequency, 520 + 420 * n); S(this.howlG.gain, v * 1.5 * Math.max(0, n - .22) ** 1.5); S(this.howl2.frequency, 900 + 520 * n); S(this.howl2G.gain, v * 1.3 * Math.max(0, n - .4) ** 1.5);
    const sw = .5 + .5 * Math.sin(t * .83) * Math.sin(t * .31 + 1); S(this.seaG.gain, v * hushed * Math.min(.7, .08 + .17 * Hs) * (.65 + .5 * sw)); S(this.washG.gain, v * Math.min(.5, .004 + .075 * Hs) * (.35 + sw), .4); S(this.rainG.gain, v * W.rain * .13); S(this.pourG.gain, v * W.rain * .35); S(this.hushG.gain, v * W.snow * .06);
    if (t > this.nextTick) { this.tk ^= 1; const t0 = Math.max(t + .005, this.nextTick + .02); this.ping(this.tk ? 1900 : 1560, t0, .010, .035); this.ping(this.tk ? 480 : 420, t0, .012, .05); this.nextTick = Math.max(t, this.nextTick + 1); }
    if (held) return; // the study's clock goes on; the bottle is still
    if (W.rain > .05 && t > this.nextDrop) { this.ping(1800 + Math.random() * 4200, t + .01, .012 * W.rain * v, .03 + Math.random() * .03, this.glass); this.nextDrop = t + Math.random() * .09 / W.rain; }
    if (t > this.nextLap && Hs < 2) { const f = 260 + Math.random() * 380, o = this.ping(f, t + .01, .030 * v, .09 + Math.random() * .08, this.glass); o.frequency.exponentialRampToValueAtTime(f * (1.5 + Math.random()), t + .1); this.nextLap = t + .15 + Math.random() * 1.6 / (0.4 + Hs); }
    if (t > this.nextCreak) { const k = Math.min(1, .15 + Math.abs(rollRate) * 6); this.creak(k * v); this.nextCreak = t + (1.2 + Math.random() * 5) / (.4 + 2 * k); }
  }
}
