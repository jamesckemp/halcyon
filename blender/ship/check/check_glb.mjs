// Structural check of public/assets/ship/ship.glb with glTF-Transform (decodes EXT_meshopt_compression) and of the JSON side files.
//   node blender/ship/check/check_glb.mjs
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const A = path.join(root, 'public/assets/ship');
await MeshoptDecoder.ready; await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(path.join(A, 'ship.glb'));
const r = doc.getRoot();
let tris = 0, verts = 0, prims = 0; const perMat = {}; const problems = [];
const bb = [[1e9, 1e9, 1e9], [-1e9, -1e9, -1e9]];
for (const node of r.listNodes()) {
  const mesh = node.getMesh(); if (!mesh) continue;
  const M = node.getWorldMatrix();
  for (const p of mesh.listPrimitives()) {
    prims++;
    const pos = p.getAttribute('POSITION'), idx = p.getIndices();
    const n = idx.getCount() / 3; tris += n; verts += pos.getCount();
    const mn = p.getMaterial().getName(); perMat[mn] = (perMat[mn] || 0) + n;
    for (const s of ['NORMAL', 'TEXCOORD_0', 'TEXCOORD_1']) if (!p.getAttribute(s)) problems.push(`${node.getName()}/${mn}: no ${s}`);
    const mi = pos.getMinNormalized([]), ma = pos.getMaxNormalized([]);
    for (const c of [mi, ma]) { const w = [0, 1, 2].map(i => M[i] * c[0] + M[4 + i] * c[1] + M[8 + i] * c[2] + M[12 + i]); for (let i = 0; i < 3; i++) { bb[0][i] = Math.min(bb[0][i], w[i]); bb[1][i] = Math.max(bb[1][i], w[i]); } }
    const t1 = p.getAttribute('TEXCOORD_1'); if (t1) { const a = t1.getMinNormalized([]), b = t1.getMaxNormalized([]); if (Math.min(...a) < -1e-3 || Math.max(...b) > 1 + 1e-3) problems.push(`${node.getName()}/${mn}: TEXCOORD_1 outside 0..1 ${a} ${b}`); }
  }
}
const mats = r.listMaterials().map(m => ({ name: m.getName(), base: !!m.getBaseColorTexture(), normal: !!m.getNormalTexture(), orm: !!m.getMetallicRoughnessTexture(),
  ao: m.getOcclusionTexture() ? m.getOcclusionTextureInfo().getTexCoord() : null, emissive: m.getEmissiveFactor() }));
for (const m of mats) if (m.ao !== 1) problems.push(`material ${m.name}: occlusionTexture texCoord != 1`);
const tex = r.listTextures().map(t => [t.getName(), t.getMimeType(), t.getSize()?.join('x'), t.getImage().byteLength]);
for (const t of tex) if (t[1] !== 'image/webp') problems.push(`texture ${t[0]} is ${t[1]}`);
const names = r.listNodes().map(n => n.getName());
const sails = JSON.parse(fs.readFileSync(path.join(A, 'sails.json'))); const ropes = JSON.parse(fs.readFileSync(path.join(A, 'ropes.json')));
for (const s of sails.sails) if (!names.includes('furled_' + s.id)) problems.push('no furled node for ' + s.id);
const ids = new Set(sails.sails.map(s => s.id)); let dyn = 0;
for (const rp of ropes.ropes) if (rp.dynamicEnd) { dyn++; const s = sails.sails.find(q => q.id === rp.dynamicEnd.sail); if (!s) problems.push('rope ' + rp.id + ' -> unknown sail'); else if (!(rp.dynamicEnd.corner in s.corners)) problems.push('rope ' + rp.id + ' -> unknown corner ' + rp.dynamicEnd.corner); }
const sdfj = JSON.parse(fs.readFileSync(path.join(A, 'hullsdf.json'))); const sdf = fs.readFileSync(path.join(A, 'hullsdf.bin'));
if (sdf.byteLength !== sdfj.dims[0] * sdfj.dims[1] * sdfj.dims[2] * 2) problems.push('hullsdf.bin size mismatch');
const hydro = JSON.parse(fs.readFileSync(path.join(A, 'hydro.json'))); const lights = JSON.parse(fs.readFileSync(path.join(A, 'lights.json')));
if (hydro.stations.length < 41) problems.push('fewer than 41 stations'); for (const s of hydro.stations) if (s.half.length < 24) problems.push('station with < 24 points');
const size = f => (fs.statSync(path.join(A, f)).size / 1e6).toFixed(2) + ' MB';
console.log(JSON.stringify({ file: size('ship.glb'), extensionsUsed: r.listExtensionsUsed().map(e => e.extensionName), extensionsRequired: r.listExtensionsRequired().map(e => e.extensionName),
  nodes: names.length, meshNodes: names.filter(n => n !== 'Halcyon').length, primitives: prims, drawCallsShip: r.listMeshes().find(m => m.getName() === 'ship').listPrimitives().length,
  triangles: tris, vertices: verts, bbox: bb.map(v => v.map(x => +x.toFixed(2))), perMaterial: perMat, materials: mats.length, textures: tex.length,
  textureBytes: tex.reduce((a, t) => a + t[3], 0), ropes: ropes.ropes.length, dynamicRopes: dyn, sails: sails.sails.length, flags: sails.flags.length,
  stations: hydro.stations.length, lights: lights.lights.length, sizes: { ropes: size('ropes.json'), sails: size('sails.json'), hydro: size('hydro.json'), sdf: size('hullsdf.bin') } }, null, 1));
console.log(problems.length ? 'PROBLEMS\n' + problems.join('\n') : 'OK: no problems');
process.exit(problems.length ? 1 : 0);
