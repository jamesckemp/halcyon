// Stage 8c: node 72_pack.mjs -> public/assets/room/room.glb  (identity nodes, UV1 = uint16, WebP, EXT_meshopt_compression)
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
import { NodeIO, Accessor, TextureInfo } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression, EXTTextureWebP, KHRMeshQuantization, KHRMaterialsEmissiveStrength } from '@gltf-transform/extensions';
import { weld, dedup, prune, reorder } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
const H = path.dirname(fileURLToPath(import.meta.url)), W = H + '/cache/web/', OUT = process.env.ROOM_OUT || path.resolve(H, '../../public/assets/room');   // ROOM_OUT: try a build without touching the live files
await MeshoptEncoder.ready; await MeshoptDecoder.ready; fs.mkdirSync(OUT, { recursive: true });
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(H + '/cache/room_raw.glb'), root = doc.getRoot(), mats = JSON.parse(fs.readFileSync(H + '/cache/mats.json')), map = JSON.parse(fs.readFileSync(W + 'map.json'));
doc.createExtension(EXTTextureWebP).setRequired(true); doc.createExtension(KHRMeshQuantization).setRequired(true); const ES = doc.createExtension(KHRMaterialsEmissiveStrength);
const tex = f => doc.createTexture(f.replace('.webp', '')).setImage(fs.readFileSync(W + f)).setMimeType('image/webp').setURI(f);
for (const m of root.listMaterials()) {
  const n = m.getName(), d = mats[n], t = map[n]; if (!d) throw new Error(n);
  m.setBaseColorFactor([...d.color, 1]).setRoughnessFactor(d.rough).setMetallicFactor(d.metal).setDoubleSided(['chart_paper', 'chart_back', 'letter_paper', 'spyglass_leather', 'sealing_wax', 'ink', 'felt'].includes(n));
  if (t) {
    m.setBaseColorTexture(tex(t.color)); if (t.normal) m.setNormalTexture(tex(t.normal)).setNormalScale((t.nk ?? 1) * d.nscale);
    if (t.orm) { const o = tex(t.orm); m.setMetallicRoughnessTexture(o).setRoughnessFactor(1).setMetallicFactor(1); if (!t.noao) m.setOcclusionTexture(o); } else m.setRoughnessFactor(t.rough).setMetallicFactor(0);
    if (n === 'desk_wood') for (const i of [m.getBaseColorTextureInfo(), m.getNormalTextureInfo(), m.getMetallicRoughnessTextureInfo(), m.getOcclusionTextureInfo()]) i.setWrapS(TextureInfo.WrapMode.MIRRORED_REPEAT).setWrapT(TextureInfo.WrapMode.MIRRORED_REPEAT);
  }
  if (d.alpha < 1) m.setAlphaMode('BLEND').setBaseColorFactor([...(n === 'round_spectacles_glass' ? [.96, .98, .97] : d.color), d.alpha]).setRoughnessFactor(Math.max(d.rough > .4 ? .02 : d.rough, .02));
  if (n === 'lamp_flame') m.setEmissiveFactor([1, .62, .26]).setExtension('KHR_materials_emissive_strength', ES.createEmissiveStrength().setEmissiveStrength(40));
}
// spectacles glass: plain clear lens, no maps
for (const m of root.listMaterials()) if (m.getName().endsWith('_glass')) m.setBaseColorTexture(null).setNormalTexture(null).setMetallicRoughnessTexture(null).setOcclusionTexture(null).setMetallicFactor(0);
for (const me of root.listMeshes()) for (const p of me.listPrimitives()) for (const s of p.listSemantics()) if (s.startsWith('COLOR')) p.setAttribute(s, null);
await doc.transform(dedup(), weld(), prune({ keepAttributes: true, keepLeaves: true }));
const done = new Set();
for (const me of root.listMeshes()) for (const p of me.listPrimitives()) for (const s of p.listSemantics()) {
  const a = p.getAttribute(s); if (done.has(a)) continue; done.add(a); const src = a.getArray(), q = (k) => { const o = new Float32Array(src.length); for (let i = 0; i < o.length; i++) o[i] = Math.round(src[i] * k) / k; return o; };
  if (s === 'POSITION') a.setArray(q(256)); else if (s === 'TEXCOORD_0') a.setArray(q(p.getMaterial().getName() === 'chart_paper' ? 32768 : 8192));
  else if (s === 'TEXCOORD_1') { const o = new Uint16Array(src.length); for (let i = 0; i < o.length; i++) { if (src[i] < 0 || src[i] > 1) throw new Error('uv1 range'); o[i] = Math.round(src[i] * 65535); } a.setArray(o).setNormalized(true); }
  else if (s === 'NORMAL') { const o = new Int16Array(src.length); for (let i = 0; i < o.length; i++) o[i] = Math.round(Math.max(-1, Math.min(1, src[i])) * 1023) * 32; a.setArray(o).setNormalized(true); }
}
await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }));
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
root.getAsset().generator = 'blender/room'; await io.write(OUT + '/room.glb', doc); let tris = 0, prims = 0;
for (const n of root.listNodes()) { const m = n.getMesh(); if (!m) continue; let t = 0; for (const p of m.listPrimitives()) { t += p.getIndices().getCount() / 3; prims++; } tris += t; console.log(n.getName(), t, n.getMatrix().join() === '1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1' ? '' : 'NOT IDENTITY', m.listPrimitives().map(p => p.getMaterial().getName() + ':' + p.listSemantics().join('/')).join(' | ')); }
console.log('tris', tris, 'draws', prims, 'bytes', fs.statSync(OUT + '/room.glb').size);
