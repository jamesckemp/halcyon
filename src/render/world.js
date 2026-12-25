// Loads the baked room and the ship and hands them to the engine.
import * as THREE from 'three';
import { gltf, has, rawTex } from './assets.js';
import { ropesGeometry } from './ropes.js';

export async function loadWorld(E, load) {
  const base = 'assets/'; const w = { ship: null, room: null }; let done = 0; const tick = m => { done++; load(m, .06 + .86 * done / 6); };
  const jobs = [loadRoom(E, base + 'room/', tick), loadShip(E, base + 'ship/', tick)]; load('Laying the desk', .06); [w.room, w.ship] = await Promise.all(jobs); return w;
}
const col = c => [c.r, c.g, c.b];
function convert(m, fn, extra = {}) {
  const a = 8; const o = { base: col(m.color || new THREE.Color(1, 1, 1)), rough: m.roughness ?? .6, metal: m.metalness ?? 0, map: srgb(m.map, a), normalMap: rawTex(m.normalMap, a), orm: rawTex(m.roughnessMap || m.metalnessMap, a), nscale: m.normalScale?.x ?? 1, ...extra };
  if (m.emissive && (m.emissive.r + m.emissive.g + m.emissive.b) > 0) { o.emissive = col(m.emissive).map(v => v * (m.emissiveIntensity ?? 1)); if (m.emissiveMap) o.emap = srgb(m.emissiveMap, a); } if (m.alphaTest > 0) o.acut = true; return fn(o);
}
function srgb(t, a) { if (!t) return null; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = a; return t; }

async function loadShip(E, dir, tick) {
  const [hyd, sails, ropes, sdf, lights] = await Promise.all(['hydro', 'sails', 'ropes', 'hullsdf', 'lights'].map(n => has(dir + n + '.json'))); if (!sails && !hyd) { tick('No ship'); return null; }
  const out = { hydro: hyd, sails, furled: {} };
  if (sdf) { const b = new Uint16Array(await (await fetch(dir + 'hullsdf.bin')).arrayBuffer()); const [nx, ny, nz] = sdf.dims || sdf.size || [144, 48, 48]; const t = new THREE.Data3DTexture(b, nx, ny, nz); t.format = THREE.RedFormat; t.type = THREE.HalfFloatType; t.minFilter = t.magFilter = THREE.LinearFilter; t.unpackAlignment = 2; t.needsUpdate = true; E.S.tHull.value = t; }
  tick('Stepping the masts');
  let g = null; try { g = await gltf().loadAsync(dir + 'ship.glb'); } catch (e) { console.warn('ship.glb', e.message); }
  if (g) { g.scene.updateMatrixWorld(true); const cache = new Map(); const meshes = []; g.scene.traverse(o => { if (o.isMesh) meshes.push(o); });
    for (const m of meshes) { const src = m.material, key = src.uuid + !!m.geometry.attributes.color; let mat = cache.get(key); if (!mat) { mat = convert(src, o => E.shipMaterial(o), { ao: rawTex(src.aoMap, 8), glow: /glow/i.test(src.name) ? 1.1 : 0, glowC: src.emissive ? [src.emissive.r, src.emissive.g, src.emissive.b] : undefined, vcolor: !!m.geometry.attributes.color }); mat.name = src.name; cache.set(key, mat); }
      if (!m.geometry.attributes.uv1) m.geometry.setAttribute('uv1', m.geometry.attributes.uv || new THREE.BufferAttribute(new Float32Array(m.geometry.attributes.position.count * 2), 2)); if (!m.geometry.attributes.uv) m.geometry.setAttribute('uv', m.geometry.attributes.uv1); if (!m.geometry.attributes.normal) m.geometry.computeVertexNormals();
      const q = new THREE.Mesh(m.geometry, mat); q.matrixAutoUpdate = false; q.matrix.copy(m.matrixWorld); q.frustumCulled = false; q.name = src.name; E.ship.add(q); const ob = { mesh: q, mat, solid: true }; E.objs.push(ob);
      let n = m; while (n && !/^furled_/.test(n.name)) n = n.parent; if (n) (out.furled[n.name.slice(7)] ||= []).push(ob); }
    out.glow = [...cache.values()].filter(m => m.uniforms.uGlow.value > 0); }
  tick('Setting up the rigging');
  // sail corners that running rigging is made fast to
  const corners = Array.from({ length: 80 }, () => new THREE.Vector3()), names = [], rest = [];
  if (ropes) { const ends = new Map(); for (const r of ropes.ropes) if (r.dynamicEnd) { const k = r.dynamicEnd.sail + ':' + r.dynamicEnd.corner; if (!ends.has(k)) { ends.set(k, names.length); names.push(k); rest.push(new THREE.Vector3(...r.points[r.points.length - 1])); } }
    if (names.length > 80) console.warn('too many dynamic rope ends', names.length); const geo = ropesGeometry(ropes, d => { const i = ends.get(d.sail + ':' + d.corner); return i < 80 ? i : -1; }); const mat = E.ropeMaterial(corners); const m = new THREE.Mesh(geo, mat); m.frustumCulled = false; m.renderOrder = 10; E.ship.add(m); E.objs.push({ mesh: m, mat, rope: true }); out.ropeMesh = m; }
  out.corners = { vec: corners, names, rest }; E.S.uShipReady = { value: 1 };
  // the six lamps that actually throw light; portholes and skylights only glow
  const LAMPS = { stern_lantern: 1, sidelight_S: .55, sidelight_P: .55, deck_lamp_2: 1, deck_lamp_3: 1, deck_lamp_4: .8 };
  if (lights) Object.entries(LAMPS).forEach(([id, w], i) => { const l = lights.lights.find(q => q.id === id); if (!l) return; E.S.uLant.value[i].set(...l.pos, w); E.S.uLantT.value[i].set(...l.color); });
  tick('Bending on sail'); return out;
}
/** build one draw call for all cloth. index: [{id,offset,nu,nv,...}] ; defs: sails.json */
export function buildSails(E, index, defs, total) {
  const W = 256, Hh = Math.ceil(total / W) + 1, data = new Float32Array(W * Hh * 4), t = new THREE.DataTexture(data, W, Hh, THREE.RGBAFormat, THREE.FloatType); t.minFilter = t.magFilter = THREE.NearestFilter; t.needsUpdate = true;
  const by = Object.fromEntries([...(defs?.sails || []), ...(defs?.flags || [])].map(s => [s.id, s])); const list = [];
  for (const [n, s] of index.entries()) { const d = by[s.id] || {}; const flag = !!d.fly || /flag|ensign|pennant/i.test(s.id); const N = flag ? 40 : 44, M = flag ? 26 : 40; const uv = [], bl = [], inf = [], pos = [], id = []; const type = flag ? (/ensign/i.test(s.id + (d.type || '')) ? 3 : 4) : d.type === 'square' ? 0 : d.type === 'gaff' ? 2 : 1;
    for (let j = 0; j <= M; j++) for (let i = 0; i <= N; i++) { uv.push(i / N, j / M); bl.push(s.offset, s.nu, s.nv, 0); inf.push(d.cloths || 14, type === 0 ? (typeof d.reefBands === 'number' ? d.reefBands : d.reefBands?.length || 0) : 0, type, n * .37); pos.push(0, 0, 0); } for (let j = 0; j < M; j++) for (let i = 0; i < N; i++) { const a = j * (N + 1) + i; id.push(a, a + N + 1, a + 1, a + 1, a + N + 1, a + N + 2); }
    const g = new THREE.BufferGeometry(), A = (k, v, z) => g.setAttribute(k, new THREE.Float32BufferAttribute(v, z)); A('position', pos, 3); A('aUv', uv, 2); A('aBlock', bl, 4); A('aInfo', inf, 4); g.setIndex(id); const mat = E.sailMaterial(t, W); const m = new THREE.Mesh(g, mat); m.frustumCulled = false; E.ship.add(m); const o = { mesh: m, mat }; E.objs.push(o); list.push({ id: s.id, obj: o, s }); }
  return { tex: t, data, list, set(src, stride = 3) { const n = total; if (stride === 3) for (let i = 0, a = 0, b = 0; i < n; i++, a += 3, b += 4) { data[b] = src[a]; data[b + 1] = src[a + 1]; data[b + 2] = src[a + 2]; } t.needsUpdate = true; } };
}

const texBig = async (u, o = {}) => { const im = await new Promise((res, rej) => new THREE.ImageLoader().load(u, res, undefined, rej)); const t = new THREE.Texture(im); t.colorSpace = THREE.NoColorSpace; Object.assign(t, o); t.needsUpdate = true; return t; };
async function loadRoom(E, dir, tick) {
  const [pj, lj, rj] = await Promise.all(['panos', 'lightmaps', 'room'].map(n => has(dir + n + '.json'))); if (!pj) { tick('Lighting the lamp'); return null; }
  const lin = { minFilter: THREE.LinearFilter, generateMipmaps: false, wrapS: THREE.RepeatWrapping }, keys = ['window', 'sun', 'lamp'];
  const pano = async k => { const p = pj.panos[k], [c, g] = await Promise.all([texBig(dir + p.rgb, lin), texBig(dir + p.gain, lin)]); return { c, g, peak: p.PEAK }; };
  const panos = Promise.all(keys.flatMap(k => ['env', 'far'].map(s => pano(s + '_' + k)))), maps = Promise.all([...keys.map(k => lj.maps[k].file), lj.sunIndirect.file].map(f => texBig(dir + f, { flipY: false, anisotropy: 4 })));
  const g = await gltf().loadAsync(dir + 'room.glb'); tick('Laying out the desk'); const lm = await maps; tick('Trimming the lamp'); const P = await panos;
  E.envr.setComponents(Object.fromEntries(keys.map((k, i) => [k, { env: P[i * 2], far: P[i * 2 + 1] }])), 0, { E: rj.lights.sun.irradianceNormal, dir: rj.lights.sun.directionNormalized });
  const S = E.S, b = rj.roomBox, d = rj.desk; S.uRoomMin.value.set(...b.min, 0); S.uRoomMax.value.set(...b.max, 0); S.uDeskRect.value.set(...d.min, ...d.max); E.lampPos.set(...rj.lights.lamp.position); S.uLmM.value.set(...keys.map(k => lj.maps[k].M), lj.sunIndirect.M);
  const stand = E.room.getObjectByName('standin'); if (stand) E.room.remove(stand);
  g.scene.updateMatrixWorld(true); const cache = new Map(), meshes = []; g.scene.traverse(o => { if (o.isMesh) meshes.push(o); });
  for (const m of meshes) { const src = m.material; let mat = cache.get(src.uuid); if (!mat) { const glass = src.transparent && src.opacity < 1; mat = convert(src, o => E.roomMaterial(o), { lmW: lm[0], lmS: lm[1], lmL: lm[2], lmI: lm[3], glass: glass ? src.opacity : 0, flame: /flame/.test(src.name) }); mat.name = src.name; cache.set(src.uuid, mat); }
    let n = m; while (n.parent && n.parent !== g.scene) n = n.parent; const id = n.name; const put = scene => { const q = new THREE.Mesh(m.geometry, mat); q.matrixAutoUpdate = false; q.matrix.copy(m.matrixWorld); q.name = id; scene.add(q); return q; };
    if (id === 'cork') { put(E.front); E.insideExtra.add(put(E.inside)); } else { const q = put(E.room); if (id === 'lamp_flame') E.flame = q; if (id === 'stand' || id === 'neckcord') put(E.front); } }
  return { panos: pj, lightmaps: lj, room: rj };
}
