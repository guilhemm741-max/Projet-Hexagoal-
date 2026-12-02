// Moteur de rendu déterministe — Hexagoal TV
// Chaque image est une fonction pure du temps : aucun requestAnimationFrame, aucun hasard non semé.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';

const VERT = typeof location !== 'undefined' && new URLSearchParams(location.search).has('v');   // ?v=1 : format vertical 9:16
export const W = VERT ? 1080 : 1920, H = VERT ? 1920 : 1080, FPS = 25;
export const RES = '../../06_ressources/';

// Charte
export const COL = {
  noir: '#03060d', nuit: '#071226', argent: '#dfe6f2', bleu: '#3d8bff', vert: '#c8f53a', blanc: '#ffffff',
};
export const LEAGUE_RGB = [[1.0, 0.97, 0.9], [0.24, 0.52, 1.0], [0.72, 1.0, 0.18]];
export const LEAGUE_CSS = ['#f3f1ea', '#4d93ff', '#c8f53a'];

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const seg = (t, a, b) => clamp((t - a) / (b - a));
export const smooth = (t) => t * t * (3 - 2 * t);
export const E = {
  out3: (t) => 1 - Math.pow(1 - t, 3),
  out5: (t) => 1 - Math.pow(1 - t, 5),
  in3: (t) => t * t * t,
  in5: (t) => t * t * t * t * t,
  io3: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  io5: (t) => (t < 0.5 ? 16 * t ** 5 : 1 - Math.pow(-2 * t + 2, 5) / 2),
  expo: (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  back: (t) => 1 + 2.2 * Math.pow(t - 1, 3) + 1.2 * Math.pow(t - 1, 2),
};
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export async function loadFonts() {
  const defs = [
    ['Archivo', 'fonts/Archivo-VF.ttf', { weight: '100 900', stretch: '62% 125%', style: 'normal' }],
    ['Archivo', 'fonts/Archivo-Italic-VF.ttf', { weight: '100 900', stretch: '62% 125%', style: 'italic' }],
    ['Inter', 'fonts/Inter-VF.ttf', { weight: '100 900', style: 'normal' }],
  ];
  for (const [fam, url, desc] of defs) {
    const f = new FontFace(fam, `url(${RES}${url})`, desc);
    await f.load(); document.fonts.add(f);
  }
  await document.fonts.ready;
}

const texLoader = new THREE.TextureLoader();
export function loadTex(url, srgb = true) {
  return new Promise((res, rej) => texLoader.load(url, (t) => {
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter;
    res(t);
  }, undefined, rej));
}

// ---------- Typographie (canvas 2D → texture, composée avant le bloom) ----------
const STRETCH = { 62: 'extra-condensed', 75: 'condensed', 87: 'semi-condensed', 100: 'normal', 112: 'semi-expanded', 125: 'expanded' };
export function setFont(ctx, o) {
  const { size = 100, weight = 800, stretch = 125, track = 0, italic = false, family = 'Archivo' } = o;
  ctx.font = `${italic ? 'italic ' : ''}${weight} ${size}px ${family}`;
  ctx.fontStretch = STRETCH[stretch] || 'normal';
  ctx.letterSpacing = `${track}px`;
  ctx.fontKerning = 'normal';
}
// reveal 0→1 : la ligne monte derrière un cache ; out 0→1 : elle ressort par le haut.
export function txt(ctx, s, x, y, o = {}) {
  const { size = 100, color = '#fff', align = 'left', alpha = 1, reveal = 1, out = 0 } = o;
  if (alpha <= 0 || reveal <= 0 || out >= 1) return 0;
  ctx.save();
  setFont(ctx, o);
  ctx.textAlign = align; ctx.textBaseline = 'alphabetic';
  const w = ctx.measureText(s).width;
  if (reveal < 1 || out > 0) {
    ctx.beginPath(); ctx.rect(0, y - size * 0.98, W, size * 1.26); ctx.clip();
    ctx.translate(0, (1 - E.out5(reveal)) * size * 1.15 - E.in3(out) * size * 1.15);
  }
  ctx.globalAlpha = alpha; ctx.fillStyle = color; ctx.fillText(s, x, y);
  ctx.restore();
  return w;
}
export function measure(ctx, s, o) { ctx.save(); setFont(ctx, o); const w = ctx.measureText(s).width; ctx.restore(); return w; }
// Enveloppe d'apparition/disparition d'un bloc de texte
export function io(t, tIn, tOut, dIn = 0.55, dOut = 0.3) {
  return { reveal: seg(t, tIn, tIn + dIn), out: seg(t, tOut - dOut, tOut) };
}

// ---------- Scène ----------
const FS_VERT = `varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }`;

const FINAL_FRAG = `
precision highp float;
uniform sampler2D tDiffuse; uniform float uSeed, uFade, uFlash, uVig, uCA, uGrain, uExposure; uniform vec3 uFlashCol; uniform vec2 uRes;
varying vec2 vUv;
float hash(vec2 p){ vec3 p3=fract(vec3(p.xyx)*.1031); p3+=dot(p3,p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z); }
vec3 shoulder(vec3 c){ vec3 k=vec3(.72); return mix(c, k+(1.-exp(-(c-k)/(1.-k)))*(1.-k), step(k,c)); }
void main(){
  vec2 d=vUv-.5; float r2=dot(d,d);
  vec2 off=d*r2*uCA;
  vec3 c=vec3(texture2D(tDiffuse,vUv-off).r, texture2D(tDiffuse,vUv).g, texture2D(tDiffuse,vUv+off).b);
  c*=uExposure;
  c+=uFlashCol*uFlash;
  c*=mix(1., smoothstep(.95,.18,sqrt(r2)*1.15), uVig);
  c=shoulder(max(c,0.));
  c=pow(c, vec3(1./2.2));
  // légère courbe de contraste + noirs teintés bleu nuit
  c=mix(c, c*c*(3.-2.*c), .22);
  c+=vec3(.0015,.003,.007)*(1.-c);
  c*=uFade;
  float g=hash(gl_FragCoord.xy+uSeed*vec2(17.13,91.7))+hash(gl_FragCoord.xy*1.37+uSeed*vec2(47.3,13.9))-1.;
  c+=g*uGrain*(.55+.45*(1.-dot(c,vec3(.33))));
  gl_FragColor=vec4(c,1.);
}`;

export class Stage {
  constructor(canvas, scale = 1) {
    this.scale = scale;
    const w = Math.round(W * scale), h = Math.round(H * scale);
    this.w = w; this.h = h;
    const r = this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    r.setPixelRatio(1); r.setSize(w, h, false);
    r.toneMapping = THREE.NoToneMapping; r.outputColorSpace = THREE.LinearSRGBColorSpace; r.autoClear = true;
    const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 4 });
    this.composer = new EffectComposer(r, rt); this.composer.renderToScreen = false;
    this.scene = new THREE.Scene(); this.camera = new THREE.PerspectiveCamera(35, W / H, 0.1, 500);
    this.pass = new RenderPass(this.scene, this.camera);
    this.composer.addPass(this.pass);
    // calque typographique
    this.textCanvas = document.createElement('canvas'); this.textCanvas.width = W; this.textCanvas.height = H;
    this.ctx = this.textCanvas.getContext('2d');
    this.textTex = new THREE.CanvasTexture(this.textCanvas); this.textTex.colorSpace = THREE.SRGBColorSpace;
    this.textTex.minFilter = THREE.LinearFilter; this.textTex.generateMipmaps = false;
    this.ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.overlay = new THREE.Scene();
    this.textMat = new THREE.MeshBasicMaterial({ color: 0xf0f0f0, map: this.textTex, transparent: true, depthTest: false, depthWrite: false, premultipliedAlpha: false });
    this.overlay.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.textMat));
    this.opass = new RenderPass(this.overlay, this.ortho); this.opass.clear = false; this.opass.clearDepth = true;
    this.composer.addPass(this.opass);
    this.bloom = new UnrealBloomPass(new THREE.Vector2(w, h), 0.45, 0.6, 1.0);
    this.composer.addPass(this.bloom);
    // accumulation (flou de mouvement) + passe finale
    this.acc = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType });
    this.fsGeo = new THREE.PlaneGeometry(2, 2);
    this.accMat = new THREE.ShaderMaterial({ uniforms: { tDiffuse: { value: null }, uK: { value: 1 } }, vertexShader: FS_VERT,
      fragmentShader: `uniform sampler2D tDiffuse; uniform float uK; varying vec2 vUv; void main(){ gl_FragColor=vec4(texture2D(tDiffuse,vUv).rgb*uK,1.); }`,
      blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, transparent: true });
    this.finalMat = new THREE.ShaderMaterial({ vertexShader: FS_VERT, fragmentShader: FINAL_FRAG, depthTest: false, depthWrite: false,
      uniforms: { tDiffuse: { value: null }, uSeed: { value: 0 }, uFade: { value: 1 }, uFlash: { value: 0 }, uFlashCol: { value: new THREE.Vector3(1, 1, 1) },
        uVig: { value: 1 }, uCA: { value: 0.006 }, uGrain: { value: 0.02 }, uExposure: { value: 1 }, uRes: { value: new THREE.Vector2(w, h) } } });
    this.fsScene = new THREE.Scene(); this.fsMesh = new THREE.Mesh(this.fsGeo, this.accMat); this.fsScene.add(this.fsMesh);
    this.fx = this.finalMat.uniforms;
  }
  use(scene, camera) { this.pass.scene = scene; this.pass.camera = camera; }
  // film : { update(t), text(t, ctx), blur(t) → nb de sous-images }
  renderFrame(film, frame) {
    const w = film.warp || ((x) => x); const tr = frame / FPS, t = w(tr), r = this.renderer;   // warp : temps réel → temps du film (recalage sur le tempo de la musique)
    const n = Math.max(1, film.blur ? film.blur(t) : 1);
    this.ctx.clearRect(0, 0, W, H);
    film.text(t, this.ctx);
    this.textTex.needsUpdate = true;
    r.setRenderTarget(this.acc); r.setClearColor(0x000000, 1); r.clear();
    for (let i = 0; i < n; i++) {
      film.update(n > 1 ? w(tr + ((i + 0.5) / n - 0.5) * 0.5 / FPS) : t, this); // obturateur 180°
      this.composer.render();
      this.fsMesh.material = this.accMat; this.accMat.uniforms.tDiffuse.value = this.composer.readBuffer.texture; this.accMat.uniforms.uK.value = 1 / n;
      r.setRenderTarget(this.acc); r.autoClear = false; r.render(this.fsScene, this.ortho); r.autoClear = true;
    }
    film.update(t, this); // remet les uniformes finaux (fondu, flash) à l'instant exact
    this.fsMesh.material = this.finalMat; this.fx.tDiffuse.value = this.acc.texture; this.fx.uSeed.value = frame % 997;
    r.setRenderTarget(null); r.render(this.fsScene, this.ortho);
  }
}

// ---------- Sprites instanciés (lumières, faisceaux, halos) ----------
// mode : 'bill' (face caméra), 'beam' (vertical, pivote autour de Y), 'ground' (à plat XZ), 'plane' (plan XY local)
export function makeSprites(items, mode, frag, extraUniforms = {}) {
  const g = new THREE.InstancedBufferGeometry();
  const base = new THREE.PlaneGeometry(1, 1);
  g.index = base.index; g.setAttribute('position', base.attributes.position); g.setAttribute('uv', base.attributes.uv);
  const n = items.length;
  const f = (k, sz, fn) => { const a = new Float32Array(n * sz); items.forEach((it, i) => a.set(fn(it), i * sz)); g.setAttribute(k, new THREE.InstancedBufferAttribute(a, sz)); };
  f('iPos', 3, (it) => it.pos); f('iCol', 3, (it) => it.col || [1, 1, 1]); f('iPar', 4, (it) => [it.t0 ?? 0, it.size ?? 1, it.seed ?? 0, it.h ?? 1]);
  g.instanceCount = n;
  const place = {
    bill: `vec4 mv=modelViewMatrix*vec4(iPos,1.); mv.xy+=position.xy*iPar.y*uSize; gl_Position=projectionMatrix*mv;`,
    beam: `vec3 wp=(modelMatrix*vec4(iPos,1.)).xyz; vec3 cd=cameraPosition-wp; vec3 rt=normalize(cross(vec3(0.,1.,0.),cd));
           wp+=rt*position.x*iPar.y*uSize+vec3(0.,1.,0.)*(position.y+.5)*iPar.w*uH; gl_Position=projectionMatrix*viewMatrix*vec4(wp,1.);`,
    ground: `vec3 p=iPos+vec3(position.x,0.,position.y)*iPar.y*uSize; gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);`,
    plane: `vec3 p=iPos+vec3(position.xy,0.)*iPar.y*uSize; gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);`,
  }[mode];
  const m = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uSize: { value: 1 }, uH: { value: 1 }, uGain: { value: 1 }, ...extraUniforms },
    vertexShader: `attribute vec3 iPos; attribute vec3 iCol; attribute vec4 iPar; uniform float uTime,uSize,uH; varying vec2 vUv; varying vec3 vCol; varying vec4 vPar;
      void main(){ vUv=uv; vCol=iCol; vPar=iPar; ${place} }`,
    fragmentShader: `precision highp float; uniform float uTime,uGain; varying vec2 vUv; varying vec3 vCol; varying vec4 vPar;
      float ign(float t){ if(t<0.) return 0.; float a=smoothstep(0.,.04,t); float over=1.+1.6*exp(-t*8.); float fl=1.-.55*exp(-pow((t-.1)/.035,2.)); return a*over*fl; }
      float hex(vec2 p){ p=abs(p); return max(p.x*.866+p.y*.5,p.y); }
      ${frag}`,
    transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false;
  return mesh;
}

// Environnement « studio » pour les métaux (bandes lumineuses) → PMREM
export function studioEnv(renderer) {
  const s = new THREE.Scene(); s.background = new THREE.Color(0x010204);
  const strip = (w, h, x, y, z, col, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(...col).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m); };
  strip(14, 3, 0, 9, 4, [1, 1, 1], 9); strip(3, 12, -10, 2, 3, [0.5, 0.7, 1], 5); strip(3, 12, 10, 1, 2, [1, 1, 1], 4);
  strip(10, 1.2, 0, -7, 6, [0.72, 1, 0.18], 3); strip(6, 6, 0, 3, -10, [0.25, 0.45, 1], 2.5); strip(2, 8, 6, 5, 9, [1, 1, 1], 6);
  const pm = new THREE.PMREMGenerator(renderer); const env = pm.fromScene(s, 0.02).texture; pm.dispose();
  return env;
}

// Grille hexagonale : cellules à distance d ∈ [a,b] du centre, orientation « pointe en haut »
export function hexCells(a, b, s = 1) {
  const out = [];
  for (let q = -b; q <= b; q++) for (let r = -b; r <= b; r++) {
    const d = Math.max(Math.abs(q), Math.abs(r), Math.abs(q + r));
    if (d >= a && d <= b) out.push({ q, r, d, x: s * Math.sqrt(3) * (q + r / 2), y: -s * 1.5 * r });
  }
  return out;
}
