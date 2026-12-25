// Real-loader check: three.js GLTFLoader + MeshoptDecoder in headless Chromium (playwright-core), renders a still.
//   node blender/ship/check/check_three.mjs [out.png] [camx,camy,camz,tx,ty,tz,fov]
import { chromium } from 'playwright-core';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const out = process.argv[2] || path.join(root, 'shots/ship/three_check.png');
const cam = (process.argv[3] || '70,22,95,2,14,0,30').split(',').map(Number);
const mime = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.html': 'text/html', '.glb': 'model/gltf-binary', '.json': 'application/json', '.wasm': 'application/wasm' };
const page_html = `<!doctype html><html><body style="margin:0;background:#789"><canvas id="c" width="1500" height="940"></canvas>
<script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
const cam = ${JSON.stringify(cam)};
try {
  const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById('c'), antialias: true, preserveDrawingBuffer: true });
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x8fa3b5);
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
  const sun = new THREE.DirectionalLight(0xfff2e0, 3.0); sun.position.set(-0.62, 0.5, 0.6); scene.add(sun);
  const camera = new THREE.PerspectiveCamera(cam[6], 1500 / 940, 0.5, 2000); camera.position.set(cam[0], cam[1], cam[2]); camera.lookAt(cam[3], cam[4], cam[5]);
  const t0 = performance.now();
  const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync('/public/assets/ship/ship.glb');
  const t1 = performance.now();
  scene.add(gltf.scene);
  let tris = 0, meshes = 0; const mats = new Set(); const names = []; const bad = [];
  gltf.scene.traverse(o => { if (o.isMesh) { meshes++; tris += o.geometry.index.count / 3; mats.add(o.material.name);
      if (!o.geometry.attributes.uv1) bad.push(o.name + ': no uv1'); if (!o.material.aoMap) bad.push(o.material.name + ': no aoMap');
      if (o.material.aoMap && o.material.aoMap.channel !== 1) bad.push(o.material.name + ': aoMap channel ' + o.material.aoMap.channel); }
    if (o.name.startsWith('furled_')) names.push(o.name); });
  const ropes = await (await fetch('/public/assets/ship/ropes.json')).json();
  const col = { tarred: 0x0b0a09, manila: 0x8a7450, wire: 0x2a2a2c };
  for (const k of Object.keys(col)) { const pts = []; for (const r of ropes.ropes) if (r.color === k) for (let i = 0; i + 1 < r.points.length; i++) pts.push(...r.points[i], ...r.points[i + 1]);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)); scene.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: col[k] }))); }
  const box = new THREE.Box3().setFromObject(gltf.scene);
  renderer.render(scene, camera);
  window.__result = { ok: true, loadMs: Math.round(t1 - t0), meshes, tris, materials: [...mats].sort(), furled: names.length, bad,
    box: [box.min.toArray().map(v => +v.toFixed(2)), box.max.toArray().map(v => +v.toFixed(2))], calls: renderer.info.render.calls, textures: renderer.info.memory.textures };
} catch (e) { window.__result = { ok: false, error: String(e && e.stack || e) }; }
</script></body></html>`;
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  if (u === '/' || u === '/check.html') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end(page_html); }
  const f = path.join(root, u);
  if (!f.startsWith(path.resolve(root) + path.sep) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end('nf'); }
  res.writeHead(200, { 'content-type': mime[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = server.address().port;
// any locally installed Chromium will do (playwright's bundled revision may not be downloaded)
import os from 'node:os';
const cache = path.join(os.homedir(), 'Library/Caches/ms-playwright');
const cands = (fs.existsSync(cache) ? fs.readdirSync(cache).filter(d => d.startsWith('chromium-')).sort().reverse() : [])
  .map(d => path.join(cache, d, 'chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'))
  .concat([process.env.CHROME_PATH || '', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']).filter(f => f && fs.existsSync(f));
const browser = await chromium.launch({ executablePath: cands[0], headless: true, args: ['--use-angle=metal', '--ignore-gpu-blocklist', '--enable-gpu'] });
const page = await browser.newPage({ viewport: { width: 1500, height: 940 } });
const logs = []; page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') logs.push(m.type() + ': ' + m.text()); }); page.on('pageerror', e => logs.push('pageerror: ' + e.message));
await page.goto(`http://127.0.0.1:${port}/check.html`);
await page.waitForFunction('window.__result', null, { timeout: 120000 });
const result = await page.evaluate('window.__result');
await page.waitForTimeout(300);
await page.locator('#c').screenshot({ path: out });
console.log(JSON.stringify(result, null, 1)); if (logs.length) console.log('console:\n' + logs.slice(0, 20).join('\n'));
await browser.close(); server.close();
process.exit(result.ok && !result.bad.length ? 0 : 1);
