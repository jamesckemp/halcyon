// interleaved A/B ablation (min of medians), robust to clock drift: node tools/ablate.mjs weather WxH [q] [cam]
import { chromium } from 'playwright-core';
const [w = 'storm', s = '2560x1440', q = 'high', cam = ''] = process.argv.slice(2); const [W, Hh] = s.split('x').map(Number);
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--disable-frame-rate-limit', '--disable-gpu-vsync'] }); const p = await b.newPage({ viewport: { width: W, height: Hh } });
await p.goto(`${process.env.URL_BASE || 'http://127.0.0.1:5178'}/?shot&dpr=1&w=${w}&q=${q}`); await p.waitForFunction(() => window.H?.ready, null, { timeout: 60000 });
const r = await p.evaluate(async cam => { if (cam) H.ctl.jump(JSON.parse(cam)); await H.advance(1); const E = H.E, g = E.r.getContext(), px = new Uint8Array(4), f = H.sim.sample(0, 0); H.sim.sample = () => f; H.sim.advance = async () => {};
  const one = async () => { const t = performance.now(); await H.advance(0); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, px); return (performance.now() - t) / 8; };
  const N = () => {}; const st = (o, k) => { o[k] ||= N; const s = o[k]; return [() => { o[k] = N; }, () => { o[k] = s; }]; }; const vis = o => { let v; return [() => { v = o.visible; o.visible = false; }, () => { o.visible = v; }]; };
  const X = { photons: st(E, 'photons'), shadows: st(E, 'shadow'), waterMaps: st(E.water, 'update'), upload: st(E.water, 'setFields'), dof: st(E.post, 'dofRoom'), volume: st(H.fx, 'draw'), bottle: vis(E.bottle), waterMesh: vis(E.waterMesh), rain: vis(H.fx.rain), refl: st(E.post, 'none'), bloom: st(E.post.down, 'render'), cascades: st(E.water.c1, 'update'), desk: vis(E.room), allRender: st(E, 'render') };
  for (let i = 0; i < 25; i++) await one(); const med = a => a.sort((x, y) => x - y)[a.length >> 1]; const base = [], R = {}; for (const k in X) R[k] = []; const rainOn = H.fx.update;
  for (let c = 0; c < 5; c++) { for (let i = 0; i < 2; i++) base.push(await one()); for (const k in X) { X[k][0](); await one(); R[k].push(await one()); X[k][1](); await one(); base.push(await one()); } }
  const B = med(base), out = { base: +B.toFixed(2) }; for (const k in R) out[k] = +(B - med(R[k])).toFixed(2); return out; }, cam);
console.log(w, s, q, JSON.stringify(r)); await b.close();
