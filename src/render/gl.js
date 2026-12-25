import * as THREE from 'three';
import { FSQ_VERT } from '../shaders/lib.js';
const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
const tri = new THREE.BufferGeometry();
tri.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
tri.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9);
export const glsl = (...parts) => parts.join('\n');
export const uIgn = { value: new THREE.Vector2() };
export const DEFS = {}; // filled from the quality tier before any material is made
export function material(o) {
  o.uniforms = { ...(o.uniforms || {}), uIgn };
  return new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, ...o, defines: { ...DEFS, ...(o.defines || {}) } });
}
export class Pass {
  constructor(frag, uniforms, opts = {}) {
    this.material = material({ vertexShader: opts.vert || FSQ_VERT, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false, ...opts.mat });
    this.mesh = new THREE.Mesh(tri, this.material); this.mesh.frustumCulled = false;
    this.scene = new THREE.Scene(); this.scene.add(this.mesh);
  }
  get u() { return this.material.uniforms; }
  render(r, rt, face, mip) { r.setRenderTarget(rt, face, mip); r.render(this.scene, cam); }
}
export function rt(w, h, o = {}) {
  return new THREE.WebGLRenderTarget(w, h, {
    type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter,
    wrapS: THREE.ClampToEdgeWrapping, wrapT: THREE.ClampToEdgeWrapping, depthBuffer: false, generateMipmaps: false, ...o });
}
export const U = v => ({ value: v });
