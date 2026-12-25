// Time saved by textual shader edits, for hunting cost: node tools/edits.mjs weather view 'mat~from~to' ...   mat: water|glass
import { chromium } from 'playwright-core';
const [w, view, ...ed] = process.argv.slice(2);
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--disable-frame-rate-limit', '--disable-gpu-vsync'] }), p = await b.newPage({ viewport: { width: 2560, height: 1440 } });
await p.goto(`${process.env.URL_BASE || 'http://127.0.0.1:5178'}/?shot&dpr=1&w=${w}`); await p.waitForFunction(() => window.H?.ready, null, { timeout: 90000 });
console.log(w, view, await p.evaluate(async ([view, ed]) => { await H.advance(1); const E = H.E, g = E.r.getContext(), px = new Uint8Array(4); const sync = () => g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, px); H.ctl.jump(H.VIEWS[view]);
  const run = n => { const t = performance.now(); for (let i = 0; i < n; i++) { H.frame(1 / 150); if (i % 4 === 3) sync(); } sync(); return (performance.now() - t) / n; }; const med = a => a.sort((x, y) => x - y)[a.length >> 1];
  const T = ed.map(e => { const [m, f, t] = e.split('~'); const mesh = m === 'water' ? E.waterMesh : E.bottle, o = mesh.material, c = o.clone(); c.uniforms = o.uniforms; const s = o.fragmentShader; if (!s.includes(f)) return null; c.fragmentShader = s.split(f).join(t); return { e, mesh, o, c, r: [] }; }); run(30); const B = [];
  for (const x of T) if (x) { x.mesh.material = x.c; run(4); x.mesh.material = x.o; } for (let k = 0; k < 4; k++) for (const x of T) if (x) { run(4); B.push(run(20)); x.mesh.material = x.c; run(4); x.r.push(run(20)); x.mesh.material = x.o; }
  const base = med(B); return `base ${base.toFixed(2)}\n` + T.map((x, i) => x ? `${(base - med(x.r)).toFixed(2)}  ${x.e.slice(0, 90)}` : 'NOT FOUND ' + ed[i].slice(0, 80)).join('\n'); }, [view, ed])); await b.close();
