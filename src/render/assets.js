import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { ropesGeometry } from './ropes.js';
export const gltf = () => new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
export const json = async u => { const r = await fetch(u); if (!r.ok || !(r.headers.get('content-type') || 'json').includes('json')) throw new Error(u); return r.json(); };
export const has = async u => { try { return await json(u); } catch { return null; } };
export function rawTex(t, aniso = 8) { if (!t) return null; t.colorSpace = THREE.NoColorSpace; t.anisotropy = aniso; return t; }
