// Mixes the baked light components into one HDR environment, splits off key lights, SH + GGX prefilter.
import * as THREE from 'three';
import { Pass, rt, U } from './gl.js';
import { CONST } from '../shaders/lib.js';
const MIX = /* glsl */`in vec2 vUv;out vec4 o;${CONST}
uniform sampler2D tC[3],tG[3];uniform vec3 uW[3];uniform vec3 uPeak;uniform float uYaw;
vec3 dec(sampler2D c,sampler2D g,float pk,vec2 u){vec3 a=texture(c,u).rgb;float m=exp2(texture(g,u).r*log2(1.+pk))-1.;return a*a*m;}
void main(){vec2 u=vec2(fract(vUv.x+uYaw),vUv.y);o=vec4(min(dec(tC[0],tG[0],uPeak.x,u)*uW[0]+dec(tC[1],tG[1],uPeak.y,u)*uW[1]+dec(tC[2],tG[2],uPeak.z,u)*uW[2],vec3(6e4)),1.);}`;
const PRE = /* glsl */`in vec2 vUv;out vec4 o;${CONST}
uniform sampler2D tPano;uniform int uFace;uniform float uRough;
vec2 d2uv(vec3 d){return vec2(atan(d.z,d.x)/(2.*PI)+.5,asin(clamp(d.y,-1.,1.))/PI+.5);}
void main(){vec2 p=vUv*2.-1.;vec3 d=uFace==0?vec3(1,-p.y,-p.x):uFace==1?vec3(-1,-p.y,p.x):uFace==2?vec3(p.x,1,p.y):uFace==3?vec3(p.x,-1,-p.y):uFace==4?vec3(p.x,-p.y,1):vec3(-p.x,-p.y,-1);
 vec3 N=normalize(d);if(uRough<.01){o=vec4(textureLod(tPano,d2uv(N),2.5).rgb,1.);return;}
 vec3 up=abs(N.y)<.99?vec3(0,1,0):vec3(1,0,0);vec3 T=normalize(cross(up,N)),B=cross(N,T);float a=uRough*uRough;vec3 s=vec3(0.);float w=0.;const int M=96;
 for(int i=0;i<M;i++){vec2 x=vec2((float(i)+.5)/float(M),fract(float(i)*.61803398875));float ph=2.*PI*x.y;float ct=sqrt((1.-x.x)/(1.+(a*a-1.)*x.x)),st=sqrt(1.-ct*ct);vec3 H=T*(cos(ph)*st)+B*(sin(ph)*st)+N*ct;vec3 L=2.*dot(N,H)*H-N;float nl=dot(N,L);if(nl<=0.)continue;
  float q=ct*ct*(a*a-1.)+1.;float D=a*a/(PI*q*q);float pdf=D*.25+1e-4;float sa=1./(float(M)*pdf);float ts=4.*PI/(float(textureSize(tPano,0).x)*float(textureSize(tPano,0).y)*.6);float lod=.5*log2(sa/ts)+.5;s+=min(textureLod(tPano,d2uv(L),lod).rgb,vec3(60.))*nl;w+=nl;}
 o=vec4(s/max(w,1e-4),1.);}`;

function smallDecode(imgC, imgG, peak, w = 256, h = 128) {
  const get = im => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d', { willReadFrequently: true }); x.imageSmoothingQuality = 'high'; x.drawImage(im, 0, 0, w, h); return x.getImageData(0, 0, w, h).data; };
  const a = get(imgC), g = get(imgG), out = new Float32Array(w * h * 3), lp = Math.log2(1 + peak);
  for (let i = 0; i < w * h; i++) { const m = 2 ** (g[i * 4] / 255 * lp) - 1; for (let k = 0; k < 3; k++) { const v = a[i * 4 + k] / 255; out[i * 3 + k] = v * v * m; } }
  return { data: out, w, h };
}
/** Split one component into dominant directional part + SH of the remainder. Row 0 = top (v=1). */
function analyse(p, yaw, keyFrac) {
  const { data, w, h } = p; let mean = 0, W = 0; const L = new Float32Array(w * h);
  for (let y = 0; y < h; y++) { const th = Math.PI * (y + .5) / h, s = Math.sin(th); for (let x = 0; x < w; x++) { const i = y * w + x; L[i] = .2126 * data[i * 3] + .7152 * data[i * 3 + 1] + .0722 * data[i * 3 + 2]; mean += L[i] * s; W += s; } }
  mean /= W; const thr = mean * keyFrac; const sh = Array.from({ length: 9 }, () => [0, 0, 0]); const dir = [0, 0, 0], E = [0, 0, 0];
  for (let y = 0; y < h; y++) { const th = Math.PI * (y + .5) / h, s = Math.sin(th), dw = s * (Math.PI / h) * (2 * Math.PI / w); for (let x = 0; x < w; x++) {
    const i = y * w + x; let u = (x + .5) / w - yaw; const ph = (u - .5) * 2 * Math.PI; const d = [Math.cos(ph) * s, Math.cos(th), Math.sin(ph) * s];
    let k = L[i] > thr ? 1 - thr * .5 / L[i] : 0; const Y = [.282095, .488603 * d[1], .488603 * d[2], .488603 * d[0], 1.092548 * d[0] * d[1], 1.092548 * d[1] * d[2], .315392 * (3 * d[2] * d[2] - 1), 1.092548 * d[0] * d[2], .546274 * (d[0] * d[0] - d[1] * d[1])];
    const lw = L[i] * k * dw; dir[0] += d[0] * lw; dir[1] += d[1] * lw; dir[2] += d[2] * lw;
    for (let c = 0; c < 3; c++) { const v = data[i * 3 + c] * dw; E[c] += v * k; for (let j = 0; j < 9; j++) sh[j][c] += v * (1 - k) * Y[j]; }
  } }
  const A = [Math.PI, 2.0944, 2.0944, 2.0944, .785398, .785398, .785398, .785398, .785398], K = [.282095, .488603, .488603, .488603, 1.092548, 1.092548, .315392, 1.092548, .546274];
  for (let j = 0; j < 9; j++) for (let c = 0; c < 3; c++) sh[j][c] *= A[j] * K[j];
  const n = Math.hypot(...dir) || 1; return { sh, dir: dir.map(v => v / n), E };
}
export class Environment {
  constructor(shared, W = 4096) {
    this.shared = shared; this.W = W;
    const o = { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, wrapS: THREE.RepeatWrapping };
    this.env = rt(W, W / 2, o); this.far = rt(W, W / 2, o);
    this.cube = new THREE.WebGLCubeRenderTarget(128, { type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: false });
    this.cube.texture.mipmaps = Array.from({ length: 7 }, () => ({})); // reserve the chain
    const black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); black.needsUpdate = true;
    this.mix = new Pass(MIX, { tC: U([black, black, black]), tG: U([black, black, black]), uW: U([0, 1, 2].map(() => new THREE.Vector3())), uPeak: U(new THREE.Vector3(1, 1, 1)), uYaw: U(0) });
    this.pre = new Pass(PRE, { tPano: U(this.env.texture), uFace: U(0), uRough: U(0) });
    shared.tPano.value = this.env.texture; shared.tPanoFar.value = this.far.texture; shared.tEnvCube.value = this.cube.texture;
    this.comp = null; this.last = '';
  }
  /** comps: {window,sun,lamp} each {env:{c,g,peak}, far:{c,g,peak}} with THREE.Texture c,g */
  setComponents(comps, yaw, sun, lamp) {
    this.comp = ['window', 'sun', 'lamp'].map(k => comps[k]); this.yaw = yaw; this.sunInfo = sun;
    this.info = this.comp.map((c, i) => analyse(smallDecode(c.env.c.image, c.env.g.image, c.env.peak), yaw, i === 2 ? 14 : 5));
    if (lamp) { this.info[2].E = lamp.E; this.info[2].dir = lamp.dir; } // the flame is far too small and bright for the panorama to hold: it is given as a source of its own
    this.last = ''; this.done = this.stage = undefined;
  }
  piece(r, n) {
    if (n < 2) { const set = n ? 'far' : 'env', u = this.mix.u; u.tC.value = this.comp.map(c => c[set].c); u.tG.value = this.comp.map(c => c[set].g); u.uPeak.value.set(...this.comp.map(c => c[set].peak)); this.mix.render(r, this[set]); return; }
    this.pre.u.uRough.value = (n - 2) / 6; for (let f = 0; f < 6; f++) { this.pre.u.uFace.value = f; this.pre.render(r, this.cube, f, n - 2); }
  }
  /** While the weather turns, the heavy maps are renewed one piece per frame from a latched set of weights; the first call does it all. */
  update(r, light, all = false) {
    if (!this.comp) return false; const W = [light.window, light.sun, light.lamp], key = JSON.stringify(W.map(a => a.map(v => +v.toFixed(3)))); const cold = this.done === undefined;
    if (this.stage === undefined && key !== this.done) { this.stage = 0; this.latch = key; W.forEach((w, i) => this.mix.u.uW.value[i].set(...w)); this.mix.u.uYaw.value = this.yaw; }
    while (this.stage !== undefined) { this.piece(r, this.stage); if (++this.stage > 8) { this.stage = undefined; this.done = this.latch; } if (!cold && !all) break; }
    if (key === this.last) return false; this.last = key;
    const s = this.shared; for (let j = 0; j < 9; j++) { const v = [0, 0, 0]; for (let i = 0; i < 3; i++) for (let c = 0; c < 3; c++) v[c] += this.info[i].sh[j][c] * W[i][c]; s.uSH.value[j].set(...v); }
    // key A = sun beam + bright window area; key B = lamp
    const lum = a => .2126 * a[0] + .7152 * a[1] + .0722 * a[2]; const mul = (a, b) => a.map((v, i) => v * b[i]);
    const Ew = mul(this.info[0].E, W[0]), Es0 = mul(this.info[1].E, W[1]), Es = W[1].map(v => v * this.sunInfo.E), El = mul(this.info[2].E, W[2]);
    for (let c = 0; c < 3; c++) Ew[c] += Es0[c]; const dw = this.info[0].dir, ds = this.sunInfo.dir, lw = lum(Ew), ls = lum(Es);
    const d = dw.map((v, i) => v * lw + ds[i] * ls); s.uDirA.value.set(...d).normalize(); s.uColA.value.set(...Ew.map((v, i) => v + Es[i])); s.sunShare = ls / Math.max(1e-6, ls + lw);
    s.uDirB.value.set(...this.info[2].dir).normalize(); s.uColB.value.set(...El);
    return true;
  }
}
/** crude stand-in room so that the renderer can run before the baked one lands */
export function standInComponents() {
  const make = (fn, peak) => { const w = 512, h = 256, a = new Uint8Array(w * h * 4), g = new Uint8Array(w * h * 4); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const th = Math.PI * (1 - (y + .5) / h), ph = ((x + .5) / w - .5) * 2 * Math.PI; const L = fn(Math.cos(ph) * Math.sin(th), Math.cos(th), Math.sin(ph) * Math.sin(th)); const m = Math.max(...L, 1e-5), i = (y * w + x) * 4; for (let c = 0; c < 3; c++) a[i + c] = 255 * Math.sqrt(L[c] / m); a[i + 3] = 255; g[i] = g[i + 1] = g[i + 2] = 255 * Math.log2(1 + m) / Math.log2(1 + peak); g[i + 3] = 255; }
    const t = d => { const c = document.createElement('canvas'); c.width = w; c.height = h; const id = new ImageData(new Uint8ClampedArray(d), w, h); const f = document.createElement('canvas'); f.width = w; f.height = h; f.getContext('2d').putImageData(id, 0, 0); const x = c.getContext('2d'); x.translate(0, h); x.scale(1, -1); x.drawImage(f, 0, 0); const q = new THREE.CanvasTexture(c); q.colorSpace = THREE.NoColorSpace; return q; };
    const o = { c: t(a), g: t(g), peak }; return { env: o, far: o }; };
  const win = (x, y, z) => { if (z > -.2 || x > -.1) return 0; const a = Math.atan2(-x, -z), e = Math.asin(y); if (a < .45 || a > 1.05 || e < .15 || e > .85) return 0; const f = (v, n) => { const q = (v * n) % 1; return q > .06 && q < .94; }; return f((a - .45) / .6, 3) && f((e - .15) / .7, 4) ? 1 : .02; };
  const wood = (x, y, z) => { const s = .5 + .5 * Math.sin(Math.atan2(z, x) * 40); return [.05 + .02 * s, .035 + .012 * s, .022 + .006 * s].map(v => v * (y < 0 ? .7 : 1)); };
  return { window: make((x, y, z) => win(x, y, z) ? [9, 9.4, 10] : wood(x, y, z).map(v => v * 1.4), 12), sun: make((x, y, z) => win(x, y, z) ? [6, 6, 6] : wood(x, y, z).map(v => v * 1.8), 12),
    lamp: make((x, y, z) => { const d = x * .815 + y * .33 + z * -.47; return d > .9985 ? [90, 70, 40] : wood(x, y, z).map(v => v * (1.2 + 3 * Math.max(0, d) ** 6)); }, 100) };
}
