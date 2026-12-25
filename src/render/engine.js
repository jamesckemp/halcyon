import * as THREE from 'three';
import { Pass, rt, U, material, uIgn, DEFS } from './gl.js';
import { waterVert, waterFrag, seaBodyFrag, ringFrag, beadFrag, glassVert, glassFrag, photonVert, photonFrag, airFrag } from '../shaders/surfaces.js';
import { shipVert, shipFrag, ropeVert, ropeFrag, sailVert, sailFrag, ropeShadowFrag, plainShadowFrag, farFrag, roomVert, roomFrag } from '../shaders/objects.js';
import { Environment, standInComponents } from './environment.js';
import { WaterState } from './waterState.js';
import { Post } from './post.js';
import { bottleGeometry } from './bottleMesh.js';
import { proceduralTextures } from './proctex.js';
import { B } from '../shared/bottle.js';

const V2 = (x = 0, y = 0) => new THREE.Vector2(x, y), V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), V4 = (x = 0, y = 0, z = 0, w = 0) => new THREE.Vector4(x, y, z, w);
const DT = (w, h, type = THREE.UnsignedIntType) => { const d = new THREE.DepthTexture(w, h, type); d.minFilter = d.magFilter = THREE.NearestFilter; return d; };

export class Engine {
  constructor(canvas, { nx, nz, quality }) {
    const r = this.r = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', depth: false, stencil: false });
    r.autoClear = false; r.outputColorSpace = THREE.LinearSRGBColorSpace; r.toneMapping = THREE.NoToneMapping; r.info.autoReset = false;
    Object.assign(DEFS, quality.defs || {}); this.q = quality; this.aniso = Math.min(8, r.capabilities.getMaxAnisotropy());
    this.cam = new THREE.PerspectiveCamera(28, 1.6, 12, 6000);
    const hull = new THREE.Data3DTexture(new Float32Array(8).fill(20), 2, 2, 2); hull.format = THREE.RedFormat; hull.type = THREE.FloatType; hull.minFilter = hull.magFilter = THREE.LinearFilter; hull.needsUpdate = true;
    const S = this.S = {
      tPano: U(null), tPanoFar: U(null), tEnvCube: U(null), uSH: U(Array.from({ length: 9 }, () => V3())), uRoomMin: U(V4(-2400, -900, -2000)), uRoomMax: U(V4(2400, 1600, 2200)),
      uDirA: U(V3(-.62, .5, -.6).normalize()), uColA: U(V3(1, 1, 1)), uDirB: U(V3(.8, .3, -.45).normalize()), uColB: U(V3()), uSoftA: U(.0012), uSoftB: U(.0025),
      tShA: U(null), tShB: U(null), uMatA: U(new THREE.Matrix4()), uMatB: U(new THREE.Matrix4()), uFlashPos: U(V3(0, 44, 0)), uFlashCol: U(V3()),
      tH: U(null), tFoam: U(null), tCaus: U(null), tCausL: U(null), tLit: U(null), tHull: U(hull), uShipInv: U(new THREE.Matrix4()), uShipMat: U(new THREE.Matrix4()), uShipMatL: U(new THREE.Matrix4()),
      uSigA: U(V3(.075, .024, .020)), uSigS: U(V3(.010, .016, .017)), uTime: U(0), uTimeL: U(0),
      tRoom: U(null), tRoomDepth: U(null), tDesk: U(null), uDeskMap: U(V4(-170, -150, 420, 320)), uVP: U(new THREE.Matrix4()), uVPc: U(new THREE.Matrix4()), uVPR: U(new THREE.Matrix4()), uIVP: U(new THREE.Matrix4()), uVPg: U(new THREE.Matrix4()), uIVPr: U(new THREE.Matrix4()), uCam: U(V3()), uCamL: U(V3()),
      uDeskRect: U(V4(-560, -340, 560, 400)), uAmbTop: U(V3(.3, .35, .4)), uAmbSide: U(V3(.1, .12, .12)), uRes: U(V2()), uPix: U(.001),
      uCloud: U(0), uCloudCol: U(V3()), uWetness: U(0), uSnowCover: U(0), uLant: U(Array.from({ length: 6 }, () => V4(0, -999, 0, 0))), uLantT: U(Array.from({ length: 6 }, () => V3(1, .68, .34))), uLantCol: U(V3()), uMirror: U(0), uClip: U(0),
      tC2: U(null), uL2: U(5.3), tRefl: U(null), tFoamTex: U(null), tVelF: U(null), tRing: U(null), tBody: U(null), tBead: U(null), uRain: U(0), uWindS: U(0), uWindV: U(V2()), uGustOff: U(V2()), uBub: U(.25),
      tInt: U(null), tIntD: U(null), tVol: U(null), tHz: U(null), tGridA: U(null), uAir: U(0), tDust: U(null), tWob: U(null), uWet: U(0), uFrost: U(0), uGlassAbs: U(V3(.0135, .0045, .0085)),
    };
    const vol = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); vol.needsUpdate = true; S.tVol.value = vol; this.volClear = vol;
    this.envr = new Environment(S, quality.pano); this.envr.setComponents(standInComponents(), 0, { E: 6.3, dir: [-.62, .5, -.6].map(v => v / Math.hypot(.62, .5, .6)) });
    const pt = proceduralTextures(r, this.aniso); S.tFoamTex.value = pt.foam; S.tDust.value = pt.dust; S.tWob.value = pt.wob; this.canvasTex = pt.canvas;
    this.water = new WaterState({ nx, nz, W: quality.water, H: quality.water / 2, shared: S });
    S.tCaus.value = S.tCausL.value = this.water.caus.texture; S.tH.value = this.water.h.texture; S.tC2.value = this.water.c2.out.texture; S.tLit.value = this.water.lit.texture;
    this.post = new Post();
    // --- shadow maps
    const sh = n => { const t = rt(n, n, { type: THREE.UnsignedByteType, depthBuffer: true, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); const d = new THREE.DepthTexture(n, n, THREE.UnsignedIntType); d.compareFunction = THREE.LessEqualCompare; d.minFilter = d.magFilter = THREE.LinearFilter; t.depthTexture = d; return t; };
    this.shA = sh(quality.shadow); this.shB = sh(quality.shadow / 2); S.tShA.value = this.shA.depthTexture; S.tShB.value = this.shB.depthTexture;
    for (const t of [this.shA, this.shB]) { r.initRenderTarget(t); r.setRenderTarget(t); r.clear(true, true, false); }
    this.shCam = new THREE.OrthographicCamera(-52, 52, 52, -52, 1, 260);
    // --- scenes
    this.inside = new THREE.Scene(); this.ship = new THREE.Group(); this.ship.matrixAutoUpdate = false; this.mirror = new THREE.Group(); this.mirror.matrixAutoUpdate = false; this.inside.add(this.mirror); this.mirror.add(this.ship); this.insideExtra = new THREE.Group(); this.inside.add(this.insideExtra);
    this.room = new THREE.Scene(); this.front = new THREE.Scene(); this.inside.matrixWorldAutoUpdate = true;
    this.shipMeshes = []; this.objs = [];
    const wg = new THREE.PlaneGeometry(1, 1, quality.mesh, quality.mesh * .4 | 0); wg.translate(.5, .5, 0);
    this.waterMat = material({ vertexShader: waterVert, fragmentShader: waterFrag, uniforms: this.pick('tWob tH uVPc tPano uSH uRoomMin uRoomMax uDirA uColA uDirB uColB uSoftA uSoftB tShA tShB uMatA uMatB uFlashPos uFlashCol tFoam tLit tHull uShipInv uShipMat uSigA uSigS uTime tRoom tRoomDepth tDesk uDeskMap uVP uCam uDeskRect uAmbTop uAmbSide tC2 tRefl tFoamTex tVelF tRing tBody uL2 uRain uCloud uWindS uCloudCol uWindV uGustOff uBub uRes uPix uVPR'), side: THREE.DoubleSide, defines: quality.waterDefs || {} });
    this.waterMat.uniforms.tVelF = U(this.water.tB); this.water.velUsers = [this.waterMat.uniforms.tVelF];
    this.bodyMat = material({ vertexShader: waterVert, fragmentShader: seaBodyFrag, uniforms: this.waterMat.uniforms, defines: { WB: 2, WS: 5, SB: 8, HT: 18, BODY: 1 }, side: THREE.DoubleSide }); this.bodyScene = new THREE.Scene(); { const m = new THREE.Mesh(wg, this.bodyMat); m.frustumCulled = false; this.bodyScene.add(m); }
    this.ringRT = rt(512, 512, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping }); S.tRing.value = this.ringRT.texture; this.ringPass = new Pass(ringFrag, this.pick('uRain uTime'));
    this.beadRT = rt(1024, 1024, { minFilter: THREE.LinearFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping }); new Pass(beadFrag, {}).render(r, this.beadRT); S.tBead.value = this.beadRT.texture;
    this.waterMesh = new THREE.Mesh(wg, this.waterMat); this.waterMesh.frustumCulled = false; this.waterMesh.renderOrder = 5; this.insideExtra.add(this.waterMesh);
    S.tIntS = U(null); this.small = new Pass('in vec2 vUv;out vec4 o;uniform sampler2D t;uniform vec2 d;void main(){o=.25*(textureLod(t,vUv+d,0.)+textureLod(t,vUv-d,0.)+textureLod(t,vUv+vec2(d.x,-d.y),0.)+textureLod(t,vUv+vec2(-d.x,d.y),0.));}', { t: U(null), d: U(V2()) }); // the inside of the bottle at a quarter size, for the drops to show
    this.glassMat = material({ vertexShader: glassVert, fragmentShader: glassFrag, uniforms: this.pick('uVPc tPano uSH uRoomMin uRoomMax uDirA uColA uDirB uColB uSoftA uSoftB tShA tShB uMatA uMatB uFlashPos uFlashCol tH tFoam tLit tHull uShipInv uShipMat uSigA uSigS uTime tRoom tRoomDepth tDesk uDeskMap uVP uCam uDeskRect uAmbTop uAmbSide tInt tIntS tVol tDust tWob tBead uVPg uRes uWet uFrost uGlassAbs uBub'), side: THREE.DoubleSide });
    this.bottle = new THREE.Mesh(bottleGeometry(quality.bottleSeg), this.glassMat); this.bottle.frustumCulled = false; this.front.add(this.bottle);
    this.airPass = new Pass(airFrag, { tC: U(null), ...this.pick('tIntD tVol tHz uIVP uVPg uCam') }, { mat: { depthTest: true, depthWrite: true, depthFunc: THREE.AlwaysDepth } });
    // --- far room
    this.farPass = new Pass(farFrag, this.pick('tPanoFar uRoomMin uRoomMax uIVPr uCamL'), { mat: { depthTest: true, depthWrite: true, depthFunc: THREE.AlwaysDepth } });
    // the room behind the bottle; its depth (pushed back a little) keeps nearer things on the desk in front of the glass
    this.copy = new Pass('in vec2 vUv;out vec4 o;uniform sampler2D t,tRoomDepth;void main(){o=vec4(textureLod(t,vUv,0.).rgb,1.);float d=textureLod(tRoomDepth,vUv,0.).r;gl_FragDepth=min(1.,d+1.5*(1.-d)*(1.-d)/12.);}', { t: U(null), tRoomDepth: S.tRoomDepth }, { mat: { depthTest: true, depthWrite: true, depthFunc: THREE.AlwaysDepth } });
    // --- photon maps (light through the bottle on to the desk)
    this.phA = rt(quality.photon, quality.photon, { samples: 4 }); this.phB = rt(quality.photon / 2, quality.photon / 2, { samples: 4 }); const phm = { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }; this.phTmp = [1, 2].map(k => rt(quality.photon / k, quality.photon / k)); this.phOut = [1, 2].map(k => rt(quality.photon / k, quality.photon / k, phm));
    this.phBlur = new Pass('in vec2 vUv;out vec4 o;uniform sampler2D t;uniform vec2 d;void main(){vec4 s=texture(t,vUv)*.332;s+=(texture(t,vUv+d)+texture(t,vUv-d))*.235;s+=(texture(t,vUv+2.*d)+texture(t,vUv-2.*d))*.083;s+=(texture(t,vUv+3.*d)+texture(t,vUv-3.*d))*.016;o=s;}', { t: U(null), d: U(V2()) });
    const pg = new THREE.PlaneGeometry(2, 2, quality.photonGrid, quality.photonGrid * .6 | 0);
    const add = { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation, depthTest: false, depthWrite: false, side: THREE.DoubleSide };
    this.phMat = material({ vertexShader: photonVert, fragmentShader: photonFrag, uniforms: { tH: S.tH, uL: U(V3()), uLPos: U(V3()), uPoint: U(0), uIor: U(1.52), uMap: U(V4()), uCx: U(V3()), uAx: U(V3()), uAy: U(V3()), uSig: U(V3()), uGA: S.uGlassAbs, uShM: U(null), tSh: U(null), uMask: U(V3()) }, ...add });
    this.phScene = new THREE.Scene(); const pm = new THREE.Mesh(pg, this.phMat); pm.frustumCulled = false; this.phScene.add(pm);
    S.tPhA = U(this.phOut[0].texture); S.tPhB = U(this.phOut[1].texture); S.uMapA = U(V4()); S.uMapB = U(V4());
    // --- room light uniforms
    Object.assign(S, { uWinC: U(V3()), uSunC: U(V3()), uLampC: U(V3()), uLmM: U(V4(1, 1, 1, 1)), uOrthoView: U(0), uBottleGlow: U(V3(.05, .08, .08)), uPhMix: U(.6), uFlashTint: U(V3()) });
    this.lampPos = V3(330, 130, -190);
    this.deskRT = rt(1536, 1170, { samples: 4, anisotropy: 8, depthBuffer: true, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }); S.tDesk.value = this.deskRT.texture;
    this.deskCam = new THREE.OrthographicCamera(); this.standIn();
    this.shadowMat = new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide });
    this.light = { window: [1, 1, 1], sun: [1, 1, 1], lamp: [0, 0, 0] }; this.hooks = { inside: [], after: [], post: [] };
    this.accMat = new Pass('in vec2 vUv;out vec4 o;uniform sampler2D t;uniform float k;void main(){o=vec4(min(texelFetch(t,ivec2(gl_FragCoord.xy),0).rgb,vec3(200.))*k,k);}', { t: U(null), k: U(1) }, { mat: { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, transparent: true } }); this.nAcc = 0;
  }
  pick(s) { const o = {}; for (const k of s.split(' ')) { if (!this.S[k]) throw new Error('uniform ' + k); o[k] = this.S[k]; } return o; }
  roomMaterial(m = {}) {
    const d = {}; const u = { ...this.pick('tPano tEnvCube uSH uRoomMin uRoomMax uDirA uColA uDirB uColB uSoftA uSoftB tShA tShB uMatA uMatB uFlashPos uFlashCol uCamL tPhA tPhB uWinC uSunC uLampC uLmM uMapA uMapB uOrthoView uBottleGlow uPhMix uFlashTint uMirror'), uBase: U(new THREE.Vector3(...(m.base || [.8, .8, .8]))), uEmis: U(new THREE.Vector3(...(m.emissive || [0, 0, 0]))), uRM: U(new THREE.Vector3(m.rough ?? .6, m.metal ?? 0, 0)), uNScale: U(m.nscale ?? 1), tLmW: U(m.lmW || this.white()), tLmS: U(m.lmS || this.white()), tLmL: U(m.lmL || this.white()), tLmI: U(m.lmI || this.black()), uGlassA: U(m.glass || 0) };
    if (m.glass) d.GLASS = 1; if (m.flame) d.FLAME = 1; if (m.flame || m.glass) u.uTime = this.S.uTime;
    if (m.map) { d.MAP = 1; u.tMap = U(m.map); } if (m.normalMap) { d.NMAP = 1; u.tNor = U(m.normalMap); } if (m.orm) { d.ORM = 1; u.tOrm = U(m.orm); } if (m.emap) { d.EMAP = 1; u.tEmi = U(m.emap); } if (m.acut) d.ACUT = 1; if (m.vcolor) d.VCOLOR = 1;
    return material({ vertexShader: roomVert, fragmentShader: roomFrag, uniforms: u, defines: d, side: m.glass ? THREE.FrontSide : THREE.DoubleSide, ...(m.glass || m.flame ? { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor } : {}) });
  }
  black() { if (!this._b) { this._b = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); this._b.needsUpdate = true; } return this._b; }
  white() { if (!this._w) { this._w = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1); this._w.needsUpdate = true; } return this._w; }
  shipMaterial(m = {}) {
    const d = {}; const u = { ...this.litUniforms(), uBase: U(new THREE.Vector3(...(m.base || [.8, .8, .8]))), uRM: U(new THREE.Vector3(m.rough ?? .6, m.metal ?? 0, 0)), uGlow: U(m.glow || 0), uEmisC: U(new THREE.Vector3(...(m.glowC || [1, .72, .4]))), uNScale: U(m.nscale ?? 1) };
    if (m.map) { d.MAP = 1; u.tMap = U(m.map); } if (m.normalMap) { d.NMAP = 1; u.tNor = U(m.normalMap); } if (m.orm) { d.ORM = 1; u.tOrm = U(m.orm); } if (m.ao) { d.AOMAP = 1; u.tAO = U(m.ao); } if (m.vcolor) d.VCOLOR = 1;
    return material({ vertexShader: shipVert, fragmentShader: shipFrag, uniforms: u, defines: { ...d, QUADSH: 1 }, side: THREE.DoubleSide });
  }
  litUniforms() { return this.pick('tPano tEnvCube uSH uRoomMin uRoomMax uDirA uColA uDirB uColB uSoftA uSoftB tShA tShB uMatA uMatB uFlashPos uFlashCol tCausL uCloud uWetness uSnowCover uTimeL uMirror uClip uCloudCol uLant uLantT uLantCol uShipMatL uCamL'); }
  // moving objects cast shadows through a bare version of their own vertex shader (it must not read the map being drawn)
  withShadow(m, frag) { m.shadow = material({ vertexShader: m.vertexShader, fragmentShader: frag, uniforms: m.uniforms, side: THREE.DoubleSide, colorWrite: false }); return m; }
  ropeMaterial(corners) { return this.withShadow(material({ vertexShader: ropeVert, fragmentShader: ropeFrag, uniforms: { ...this.litUniforms(), uPix: U(.001), uCorner: U(corners), uOrthoDir: U(V3()), uOrtho: U(0), uMinPx: U(.62), uSway: U(0), uTimeR: this.S.uTime, tGridA: this.S.tGridA, uAir: this.S.uAir }, side: THREE.DoubleSide, transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor }), ropeShadowFrag); }
  sailMaterial(tCloth, w) { return this.withShadow(material({ vertexShader: sailVert, fragmentShader: sailFrag, uniforms: { ...this.litUniforms(), tCloth: U(tCloth), uClothW: U(w), tCanvas: U(this.canvasTex) }, defines: { QUADSH: 1 }, side: THREE.DoubleSide }), plainShadowFrag); }
  standIn() { const g = new THREE.PlaneGeometry(1120, 740); g.rotateX(-Math.PI / 2); g.translate(0, B.DESK_Y, 30); const m = new THREE.Mesh(g, this.roomMaterial({ base: [.28, .16, .09], rough: .35 })); m.name = 'standin'; this.room.add(m); }
  resize(w, h) {
    if (this.w === w && this.h === h) return; this.w = w; this.h = h; this.r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); const S = this.S;
    [this.int, this.clear, this.body, this.roomRT, this.roomBlur, this.refl, this.main, this.quarter].forEach(t => { t?.depthTexture?.dispose(); t?.dispose(); });
    this.int = rt(w, h, { samples: this.q.msaa, depthBuffer: true, depthTexture: DT(w, h) }); this.roomRT = rt(w, h, { samples: this.q.msaaRoom ?? this.q.msaa, depthBuffer: true, depthTexture: DT(w, h) });
    this.roomBlur = rt(w, h, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }); this.refl = rt(w * this.q.refl | 0, h * this.q.refl | 0, { samples: this.q.msaaRefl ?? 0, depthBuffer: true, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    this.body = rt(w * .42 | 0, h * .42 | 0, { depthBuffer: true }); S.tBody.value = this.body.texture;
    this.main = rt(w, h, { samples: this.q.msaaMain ?? this.q.msaa, depthBuffer: true }); this.acc?.dispose(); this.acc = null; this.nAcc = 0;
    this.quarter = rt(w >> 2, h >> 2, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }); S.tIntS.value = this.quarter.texture;
    this.clear = rt(w, h, { depthBuffer: true }); S.tInt.value = this.clear.texture; S.tIntD.value = this.int.depthTexture; S.tRoom.value = this.roomBlur.texture; S.tRoomDepth.value = this.roomRT.depthTexture; S.tRefl.value = this.refl.texture; S.uRes.value.set(w, h); this.post.resize(w, h); this.onresize?.(w, h);
  }
  setPass(name) { // main | shadow | mirror
    const sh = name === 'shadow'; this.S.uMirror.value = name === 'mirror' ? 1 : 0; this.S.uClip.value = name === 'mirror' ? 1 : 0;
    for (const o of this.objs) { o.mesh.material = sh ? o.mat.shadow || this.shadowMat : o.mat; if (o.noShadow) o.mesh.visible = !sh && o.on !== false; if (o.noMirror) o.mesh.visible = name === 'main'; }
    this.insideExtra.visible = name === 'main'; this.mirror.matrix.makeScale(1, name === 'mirror' ? -1 : 1, 1); this.mirror.matrixWorldNeedsUpdate = true;
  }
  shadow(rtv, dir, mat) { const c = this.shCam, q = V3(-2, 16, 0); c.position.copy(q).addScaledVector(dir, 130); c.up.set(0, 1, 0); c.lookAt(q); c.updateMatrixWorld(); mat.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse);
    for (const o of this.objs) if (o.rope) { o.mat.uniforms.uOrtho.value = 1; o.mat.uniforms.uOrthoDir.value.copy(dir).negate(); o.mat.uniforms.uPix.value = 104 / rtv.width; }
    const r = this.r; c.layers.enable(1); r.setRenderTarget(rtv); r.clear(true, true, false); r.render(this.inside, c); for (const o of this.objs) if (o.rope) { o.mat.uniforms.uOrtho.value = 0; o.mat.uniforms.uPix.value = this.S.uPix.value; } }
  photons(rtv, L, point, shM, sh, map) {
    const u = this.phMat.uniforms, S = this.S, r = this.r; const d = V3(...L.toArray()).normalize(); const ax = V3(1, 0, 0).addScaledVector(d, -d.x).normalize(), ay = V3().crossVectors(d, ax).normalize(); const cx = V3(35, B.AXIS_Y, 0);
    // footprint of the bottle's bounding box on the desk
    const mn = V2(1e9, 1e9), mx = V2(-1e9, -1e9); for (const x of [-74, 144]) for (const y of [-24, 52]) for (const z of [-38, 38]) { const p = V3(x, y, z), dir = point ? p.clone().sub(this.lampPos).normalize() : d.clone().negate(); const t = (B.DESK_Y - p.y) / Math.min(dir.y, -.02); p.addScaledVector(dir, t); mn.min(V2(p.x, p.z)); mx.max(V2(p.x, p.z)); }
    const pad = 22; map.value.set(mn.x - pad, mn.y - pad, mx.x - mn.x + 2 * pad, mx.y - mn.y + 2 * pad);
    u.uL.value.copy(d); u.uLPos.value.copy(this.lampPos); u.uPoint.value = point ? 1 : 0; u.uMap.value.copy(map.value); u.uCx.value.copy(cx); u.uAx.value.copy(ax).multiplyScalar(175); u.uAy.value.copy(ay).multiplyScalar(105); u.uShM.value = shM.value; u.tSh.value = sh.value; u.uSig.value.copy(S.uSigA.value).addScaledVector(S.uSigS.value, .5);
    // one trace at the green line; the slight spread between red and blue is added where the map is read
    r.setRenderTarget(rtv); r.setClearColor(0, 0); r.clear(); u.uIor.value = 1.52; u.uMask.value.set(1, 1, 1); r.render(this.phScene, this.cam);
    const i = point ? 1 : 0, b = this.phBlur; b.u.t.value = rtv.texture; b.u.d.value.set(1 / rtv.width, 0); b.render(r, this.phTmp[i]); b.u.t.value = this.phTmp[i].texture; b.u.d.value.set(0, 1 / rtv.width); b.render(r, this.phOut[i]);
  }
  /** s: {time, dt, mix, wind:[x,z], Hs, shipPos, shipQuat, shipSpeed, weather (blended), reset} */
  render(s) {
    const r = this.r, S = this.S, cam = this.cam; r.info.reset(); const W = s.weather; r.setClearColor(0, 0);
    // while time is held and the camera rests, integrate jittered frames into one clean exposure
    const pose = [...cam.position.toArray(), cam.quaternion.x, cam.quaternion.y, cam.fov, this.w].map(v => v.toFixed(4)).join(); if (s.hold && pose === this.lastPose) this.nAcc = Math.min(this.nAcc + 1, 256); else this.nAcc = 0; this.lastPose = pose; const na = this.nAcc;
    if (na > 0 && na < 256) { const hal = (i, b) => { let f = 1, r2 = 0; while (i > 0) { f /= b; r2 += f * (i % b); i = i / b | 0; } return r2; }; cam.setViewOffset(this.w, this.h, hal(na, 2) - .5, hal(na, 3) - .5, this.w, this.h); uIgn.value.set((na * 47) % 193, (na * 31) % 157); } else { cam.clearViewOffset(); uIgn.value.set(0, 0); }
    if (na >= 256) return;
    cam.updateMatrixWorld(); S.uCam.value.copy(cam.position); S.uCamL.value.copy(cam.position); S.uVP.value.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); this.gcam ||= new THREE.PerspectiveCamera(); const gc = this.gcam; gc.copy(cam); { const e = gc.projectionMatrix.elements; for (let i = 0; i < 4; i++) { e[i * 4] /= 1.07; e[i * 4 + 1] /= 1.07; } gc.projectionMatrixInverse.copy(gc.projectionMatrix).invert(); gc.matrixWorld.copy(cam.matrixWorld); gc.matrixWorldInverse.copy(cam.matrixWorldInverse); gc.matrixAutoUpdate = gc.matrixWorldAutoUpdate = false; } // the scene inside the glass is drawn a little wider than the frame, for rays the glass bends inwards
    S.uVPg.value.multiplyMatrices(gc.projectionMatrix, gc.matrixWorldInverse); S.uIVP.value.copy(S.uVPg.value).invert(); S.uIVPr.value.copy(S.uVP.value).invert(); S.uPix.value = 2 * Math.tan(cam.fov * Math.PI / 360) / this.h; S.uTime.value = S.uTimeL.value = s.time;
    this.light = W.light; this.envr.update(r, W.light);
    S.uWinC.value.set(...W.light.window); S.uSunC.value.set(...W.light.sun); S.uLampC.value.set(...W.light.lamp); S.uPhMix.value = .55;
    const ss = this.envr.sunShare ?? .5; S.uSoftA.value = .004 * (1 - ss) + .0009 * ss + .002 * (1 - ss);
    // water optics
    const tb = W.turbidity; S.uSigA.value.set(.165 + .02 * tb, .070 + .022 * tb, .063 + .050 * tb); S.uSigS.value.set(.0010 + .0075 * tb, .0022 + .0125 * tb, .0030 + .0115 * tb);
    const sh = S.uSH.value, irr = (x, y, z) => V3().copy(sh[0]).addScaledVector(sh[1], y).addScaledVector(sh[2], z).addScaledVector(sh[3], x).addScaledVector(sh[6], 3 * z * z - 1).addScaledVector(sh[8], x * x - y * y).max(V3());
    S.uAmbTop.value.copy(irr(0, 1, 0)).multiplyScalar(.8 / Math.PI).lerp(S.uCloudCol.value.clone().multiplyScalar(.9), W.cloud * .7); S.uAmbSide.value.copy(irr(0, 0, 1)).add(irr(0, 0, -1)).multiplyScalar(.35 / Math.PI);
    S.uBottleGlow.value.copy(S.uAmbSide.value).multiply(S.uSigS.value).divide(S.uSigA.value.clone().add(S.uSigS.value)).multiplyScalar(1.6);
    const cl = irr(0, 1, 0).add(irr(0, 0, 1)).multiplyScalar(.5 / Math.PI); const cd = 1 - .72 * W.cloudDark; S.uCloudCol.value.copy(cl).multiplyScalar(cd).addScaledVector(S.uColA.value, .05 * cd); S.uCloud.value = W.cloud; S.uRain.value = W.rain; S.uWindS.value = Math.hypot(...s.wind); S.uWindV.value.set(s.wind[0], s.wind[1]);
    S.uFlashTint.value.copy(S.uFlashCol.value);
    { const t = s.time, f = .93 + .05 * Math.sin(t * 9.1) * Math.sin(t * 3.7) + .02 * Math.sin(t * 23); S.uLantCol.value.setScalar(W.lanterns * f * 4); } // oil flames never burn quite steady
    // ship transform
    this.ship.matrix.compose(s.shipPos, s.shipQuat, V3(1, 1, 1)); S.uShipMat.value.copy(this.ship.matrix); S.uShipMatL.value.copy(this.ship.matrix); S.uShipInv.value.copy(this.ship.matrix).invert(); this.ship.matrixWorldNeedsUpdate = true;
    this.water.update(r, { time: s.time, dt: s.dt, mix: s.mix, wind: s.wind, shipSpeed: s.shipSpeed || 0, Hs: s.Hs, reset: s.reset }); S.tFoam.value = this.water.f0.texture;
    // Slow-moving maps take turns, so no single frame pays for all of them. Everything runs while cold or while a still is exposing.
    const fr = this.frame || 0, all = fr < 8 || na > 0, turn = k => all || fr % 2 === k, turn4 = k => all || fr % 6 === k, hasB = S.uColB.value.length() > .01, moved = pose !== this.roomPose;
    if (turn(0)) { this.setPass('shadow'); this.shadow(this.shA, S.uDirA.value, S.uMatA.value); if (turn4(0)) this.photons(this.phA, S.uDirA.value, false, S.uMatA, S.tShA, S.uMapA); }
    if (turn(1) && hasB) { this.setPass('shadow'); this.shadow(this.shB, S.uDirB.value, S.uMatB.value); if (turn4(3)) this.photons(this.phB, S.uDirB.value, true, S.uMatB, S.tShB, S.uMapB); }
    // room + desk radiance map
    if (all || fr % 3 === 0) { const dm = S.uDeskMap.value; const dc = this.deskCam; dc.left = dm.x; dc.right = dm.x + dm.z; dc.top = -dm.y; dc.bottom = -(dm.y + dm.w); dc.near = 0; dc.far = 40; dc.position.set(0, B.DESK_Y + 9, 0); dc.up.set(0, 0, -1); dc.lookAt(0, B.DESK_Y - 1, 0); dc.updateProjectionMatrix(); dc.updateMatrixWorld();
    S.uMirror.value = 0; S.uOrthoView.value = 1; this.flipY = true; dc.projectionMatrix.elements[5] *= -1; dc.projectionMatrix.elements[13] *= -1; dc.projectionMatrixInverse.copy(dc.projectionMatrix).invert(); r.setRenderTarget(this.deskRT); r.clear(true, true); r.render(this.room, dc); S.uOrthoView.value = 0; }
    if (moved || all || fr % 3 === 0) { this.roomPose = pose;
    this.farPass.render(r, this.roomRT); r.render(this.room, cam);
    this.post.dof.u.uN.value = moved && !all ? 20 : 40; const focus = this.focus ?? cam.position.distanceTo(V3(0, 10, 0)); this.post.dofRoom(r, this.roomRT.texture, this.roomRT.depthTexture, cam, focus, this.roomBlur); }
    // ship mirrored in the sea
    if (turn(1)) { S.uVPR.value.copy(S.uVP.value); this.setPass('mirror'); r.setRenderTarget(this.refl); r.clear(true, true); cam.layers.enable(1); r.render(this.inside, cam); cam.layers.disable(1); }
    // inside of the bottle
    if (W.rain > .01) this.ringPass.render(r, this.ringRT); S.uVPc.value.copy(S.uVPg.value); r.setRenderTarget(this.body); r.clear(true, true); r.render(this.bodyScene, gc);
    this.setPass('main'); r.setRenderTarget(this.int); r.clear(true, true); r.render(this.inside, gc); S.uVPc.value.copy(S.uVP.value);
    for (const f of this.hooks.after) f(r, s);
    // lay the air over it, then draw what is thinner than a pixel: ropes, rain, spray, the glow of the lamps
    this.airPass.u.tC.value = this.int.texture; this.airPass.render(r, this.clear); gc.layers.set(1); r.render(this.inside, gc); gc.layers.set(0);
    if (S.uWet.value > .01) { const q = this.small; q.u.t.value = this.clear.texture; q.u.d.value.set(1 / this.w, 1 / this.h); q.render(r, this.quarter); }
    // assemble
    this.copy.u.t.value = this.roomBlur.texture; r.setRenderTarget(this.main); r.clear(true, true); this.copy.render(r, this.main); r.render(this.front, cam);
    for (const f of this.hooks.post) f(r, s);
    const P = this.post.final.u; P.uExp.value = W.exposure * (this.expo ?? 1); P.uTime.value = s.time % 7.3; P.uLift.value.set(.011, .011, .013).addScaledVector(V3(.007, .007, .008), W.lightning);  let out = this.main.texture; if (na > 0) { this.acc ||= rt(this.w, this.h, { type: THREE.FloatType }); this.accMat.u.t.value = out; this.accMat.u.k.value = 1 / na; this.accMat.render(r, this.acc); out = this.acc.texture; } this.post.run(r, out, null); this.frame = (this.frame || 0) + 1;
  }
}
