// The numerical wave tank: wall-zone wavemaker / absorber in a plain rectangular tank.
import test from 'node:test';
import assert from 'node:assert/strict';
import { HOSTank, SeaDriver } from '../src/sim/water/index.js';

class Tank extends HOSTank { _forcing(t) { this.sea.source(t); } }
/** rectangular test tank (156 m x 33.2 m, 16 m deep) with wall zones on the given walls, driven by one component */
function tank(walls) { const w = new Tank({ nx: 192, nz: 48, x0: 0, x1: 156, z0: 0, z1: 33.2, depth: 16, layers: [], breaking: false }); w.sea = new SeaDriver(w, { seed: 5, reflect: 0, walls }); return w; }
function single(sea, lam, a) {
  let c = 0, bd = 1e9; const k0 = 2 * Math.PI / lam; for (let q = 0; q < sea.Nc; q++) { const d = Math.abs(Math.log(sea.k[q] / k0)) + 3 * Math.abs(sea.th[q]); if (d < bd) { bd = d; c = q; } }
  sea.cur.Hs = 1; sea.tgt.Hs = 1; sea._amplitudes(); sea.amp.fill(0); sea.zr.fill(0); sea.zi.fill(0); sea.zr[c] = a; sea.act[0] = c; sea.nAct = 1; sea.fresh = true; return c;
}
/** amplitudes of the forward (+x) and backward (-x) travelling parts of component c, by projection over x = xa..xb */
function project(w, c, xa, xb, acc) {
  const sea = w.sea; for (let j = 0; j < w.nz; j += 4) for (let i = 0; i < w.nx; i++) { const x = w.x0 + (i + 0.5) * w.dx; if (x < xa || x > xb) continue; const z = w.z0 + (j + 0.5) * w.dz, e = w.eta[j * w.nx + i], p1 = sea.ckx[c] * x + sea.ckz[c] * z - sea.om[c] * w.t, p2 = -sea.ckx[c] * x + sea.ckz[c] * z - sea.om[c] * w.t; acc[0] += e * Math.cos(p1); acc[1] += e * Math.sin(p1); acc[2] += e * Math.cos(p2); acc[3] += e * Math.sin(p2); acc[4]++; }
}

test('wall zones: one wall makes the commanded wave, the opposite wall absorbs it; other waves are partly reflected', () => {
  const a = 0.02, rows = [];
  const amps = (w, c, tEnd) => { const T = 2 * Math.PI / w.sea.om[c], acc = [0, 0, 0, 0, 0]; while (w.t < tEnd) { w.step(); if (w.t > tEnd - 3 * T) project(w, c, 30, 126, acc); } return [2 * Math.hypot(acc[0], acc[1]) / acc[4] / a, 2 * Math.hypot(acc[2], acc[3]) / acc[4] / a]; };
  for (const lam of [20, 48]) {
    // started from the commanded travelling wave (standing in the two zones): it has to stay exactly that
    const w = tank([{ axis: 'x', hi: false }, { axis: 'x', hi: true }]), c = single(w.sea, lam, a), e = new Float64Array(w.n), p = new Float64Array(w.n);
    w.sea.targetState(0, e, p); w.setState(e, p); const lvl = w.meanLevel(), [fwd, back] = amps(w, c, 100);
    assert.ok(Math.abs(fwd - 1) < 0.03, `lambda ${lam}: amplitude ${fwd} of the commanded one`); assert.ok(back < 0.08, `lambda ${lam}: reflected amplitude ${back}`);
    assert.ok(Math.abs(w.meanLevel() - lvl) < 1e-15, 'the wavemaker adds no water');
    rows.push(`lambda ${(2 * Math.PI / w.sea.k[c]).toFixed(1)} m: forward ${fwd.toFixed(3)}, backward ${back.toFixed(3)}`);
  }
  // from rest the far wall also has to take the start-up transient, which it reflects in part (see below); it decays
  const w0 = tank([{ axis: 'x', hi: false }, { axis: 'x', hi: true }]), c0 = single(w0.sea, 30, a), [f0, b0] = amps(w0, c0, 150);
  assert.ok(Math.abs(f0 - 1) < 0.2 && b0 < 0.3, `from rest: forward ${f0}, backward ${b0}`);
  rows.push(`from rest, lambda 30 m, after 150 s: forward ${f0.toFixed(3)}, backward ${b0.toFixed(3)}`);
  // a wave packet that is not commanded meets a zone wall: partial reflection (energy before / after)
  const w = tank([{ axis: 'x', hi: true }]), lam = 20, k = 2 * Math.PI / lam, om = Math.sqrt(9.81 * k * Math.tanh(k * 16)), cg = 0.5 * om / k * (1 + 2 * k * 16 / Math.sinh(2 * k * 16));
  w.sea.cur.Hs = 0; w.sea.tgt.Hs = 0; w.sea._amplitudes();
  w.setState((x) => a * Math.exp(-(((x - 70) / 25) ** 2)) * Math.cos(k * x), (x) => a * Math.exp(-(((x - 70) / 25) ** 2)) * 9.81 / om * Math.sin(k * x));
  const E0 = w.energy(); while (w.t < (2 * 86 + 40) / cg) w.step(); const R = Math.sqrt(w.energy() / E0);
  assert.ok(R > 0.15 && R < 0.65, `reflection coefficient of a free wave ${R}`);
  console.log(`  wall zones after 100 s (amplitude / commanded): ${rows.join('; ')}; free 20 m packet reflected with amplitude ratio ${R.toFixed(2)}`);
});
