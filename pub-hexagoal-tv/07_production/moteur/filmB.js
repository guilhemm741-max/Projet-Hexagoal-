// FILM B — « VERRE LIQUIDE » (film produit, 88 temps à 152,66 BPM ≈ 34,6 s, 25 i/s)
// Un seul tempo : tout est écrit en temps (b) sur la grille du morceau, premier temps à T0.
// Une matière unique — du verre liquide — naît, se divise en trois, fusionne, devient l'application, le prix, puis le logo.
import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { W, H, RES, E, seg, clamp, lerp, smooth, txt, measure, loadTex, studioEnv } from './common.js';
import { buildEndcard } from './endcard.js';

export const BPM = 152.66, T0 = 0.05, BEATS = 104;
const P = 60 / BPM; const B = (b) => T0 + b * P;
export const DURATION = Math.round(B(BEATS) * 25) / 25;
const END = 88;                                  // temps de l'impact du logo (coup de basse mesuré à 34,65 s)
const SIL = [0.86, 0.9, 1.0], BLU = [0.2, 0.5, 1.0], LIM = [0.72, 1.0, 0.18], ICE = [0.6, 0.8, 1.0];
const N = 8;

const VS = `varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }`;

// ── fond : nuit, rubans de lumière, bandes qui balayent (la matière que le verre réfracte) ──
const BG_FRAG = `precision highp float; varying vec2 vUv; uniform float uT,uEnergy,uPulse; uniform vec3 uAccent;
float hash(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float noise(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y); }
float fbm(vec2 p){ float a=.5,s=0.; for(int i=0;i<5;i++){ s+=a*noise(p); p=p*2.03+vec2(11.3,7.7); a*=.5; } return s; }
float hexd(vec2 p){ p=abs(p); return max(p.x*.866+p.y*.5,p.y); }
float hexgrid(vec2 p){ vec2 s=vec2(1.,1.732); vec2 a=mod(p,s)-s*.5; vec2 b=mod(p-s*.5,s)-s*.5; vec2 g=dot(a,a)<dot(b,b)?a:b; return hexd(g.yx); }
void main(){ vec2 p=(vUv-.5)*vec2(1.7778,1.); float t=uT*.07;
  vec2 w=p*1.25+vec2(fbm(p*1.2+t),fbm(p*1.2-t+5.))*.9;
  float r1=pow(smoothstep(.38,.78,fbm(w*1.5+vec2(t*2.,-t))),1.6);
  float r2=pow(smoothstep(.5,.86,fbm(w*2.4+7.+t)),2.2);
  float r3=pow(smoothstep(.6,.9,fbm(w*3.2-3.+t*1.6)),3.);
  vec3 c=vec3(.003,.006,.018);
  c+=vec3(.015,.07,.34)*r1*uEnergy;
  c+=vec3(.05,.28,.95)*r2*.55*uEnergy;
  c+=uAccent*r3*.7*uEnergy;
  float band=pow(.5+.5*sin((p.x*1.1+p.y*.75)*8.+uT*.8),16.); c+=vec3(.3,.5,1.)*band*.1*uEnergy;
  float h=hexgrid(p*7.+vec2(uT*.02,0.)); c+=vec3(.06,.12,.3)*smoothstep(.478,.5,h)*.16*uEnergy*exp(-dot(p,p)*1.2);
  c*=1.+uPulse*.25; c*=smoothstep(1.25,.25,length(p*vec2(.9,1.25)));
  gl_FragColor=vec4(c,1.); }`;

// ── verre liquide : champ de distance → relief → réfraction, dispersion, givre, reflets ──
const GLASS_FRAG = `precision highp float; varying vec2 vUv;
uniform sampler2D tBg,tSdf,tLogo;
uniform vec2 uPos[${N}],uSize[${N}]; uniform vec4 uPar[${N}],uCont[${N}]; uniform vec3 uTint[${N}]; uniform float uRot[${N}],uFill[${N}];
uniform float uK,uTime,uRip,uRipPh,uTiltX,uTiltY,uZoom,uRefr,uFrost,uFlood,uBass; uniform vec2 uRipC;
float sdBox(vec2 p,vec2 b,float r){ vec2 q=abs(p)-b+r; return length(max(q,0.))+min(max(q.x,q.y),0.)-r; }
float sdHex(vec2 p,float r){ const vec3 k=vec3(-.8660254,.5,.5773503); p=abs(p.yx); p-=2.*min(dot(k.xy,p),0.)*k.xy; p-=vec2(clamp(p.x,-k.z*r,k.z*r),r); return length(p)*sign(p.y); }
float sdText(vec2 l,vec2 hs,float row){ float bx=sdBox(l,hs,0.); if(bx>0.) return bx+.09375*hs.x; vec2 u=l/hs;
  float s=texture2D(tSdf,vec2(u.x*.5+.5,1.-(row+1.)/4.+(u.y*.5+.5)/4.)).r; return (.5-s)*.1875*hs.x; }
float sdLogo(vec2 l,vec2 hs,float row){ float bx=sdBox(l,hs,0.); if(bx>0.) return bx+.125*hs.x; vec2 u=l/hs;
  float s=texture2D(tLogo,vec2(u.x*.5+.5,1.-(row+1.)/3.+(u.y*.5+.5)/3.)).r; return (.5-s)*.25*hs.x; }
float prim(float ty,vec2 l,vec2 hs,float rad){
  if(ty<.5) return length(l)-hs.x;
  if(ty<1.5) return sdBox(l,hs,min(rad,min(hs.x,hs.y)));
  if(ty<2.5) return sdHex(l,max(hs.x-rad,.0001))-rad;
  if(ty<6.5) return sdText(l,hs,ty-3.);
  return sdLogo(l,hs,ty-7.); }
float smin(float a,float b,float k){ float h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25; }
vec2 rot(vec2 p,float a){ float c=cos(a),s=sin(a); return vec2(c*p.x+s*p.y,-s*p.x+c*p.y); }
float shapeD(int i,vec2 q,out vec2 l){ l=rot(q-uPos[i],uRot[i]); float a=prim(uPar[i].x,l,uSize[i],uPar[i].w); if(uPar[i].z<=0.) return a; return mix(a,prim(uPar[i].y,l,uSize[i],uPar[i].w),uPar[i].z); }
float map(vec2 q){ float d=9.; vec2 l; for(int i=0;i<${N};i++){ if(uSize[i].x<=0.) continue; d=smin(d,shapeD(i,q,l),uK); } return d-uFlood; }
float Hh(vec2 q){ float d=map(q); float t=clamp(-d/.055,0.,1.); float h=sqrt(max(1.-(1.-t)*(1.-t),0.));
  float rr=length(q-uRipC); h+=uRip*sin(52.*rr-uRipPh)*exp(-2.6*rr)*.05*t;
  h+=(.010+.02*uBass)*sin(q.x*37.+uTime*2.3)*sin(q.y*29.-uTime*1.9)*t; return h; }   // micro-ondulations du liquide
vec3 envRefl(vec3 R){ float top=smoothstep(.35,.8,R.y)*smoothstep(.9,.2,abs(R.x)); float side=smoothstep(.55,.95,abs(R.x))*smoothstep(.8,0.,abs(R.y));
  return vec3(1.,1.,1.)*top*1.6+vec3(.25,.5,1.)*side*.9+vec3(.6,1.,.2)*smoothstep(.5,.9,-R.y)*.25; }
void main(){
  vec2 p=(vUv-.5)*vec2(1.7778,1.);
  // plan de verre incliné, vu en perspective
  float cx=cos(uTiltX),sx=sin(uTiltX),cy=cos(uTiltY),sy=sin(uTiltY);
  vec3 ex=vec3(cy,0.,-sy), ey=vec3(sx*sy,cx,sx*cy), en=vec3(cx*sy,-sx,cx*cy);
  vec3 ro=vec3(0.,0.,2.), rd=vec3(p,-2.); float tt=dot(-ro,en)/dot(rd,en); vec3 hit=ro+rd*tt; vec2 q=vec2(dot(hit,ex),dot(hit,ey))/uZoom;
  float d=9.,dn=9.; int id=0; vec2 lid=vec2(0.); vec3 tint=vec3(0.); float wsum=0.,fill=0.;
  for(int i=0;i<${N};i++){ if(uSize[i].x<=0.) continue; vec2 l; float di=shapeD(i,q,l); d=smin(d,di,uK); if(di<dn){ dn=di; id=i; lid=l; }
    float w=exp(-22.*max(di,0.)); tint+=uTint[i]*w; fill+=uFill[i]*w; wsum+=w; }
  d-=uFlood; tint/=max(wsum,1e-4); fill/=max(wsum,1e-4);
  vec3 bg=texture2D(tBg,vUv).rgb;
  float e=.0022; float hx=Hh(q+vec2(e,0.))-Hh(q-vec2(e,0.)), hy=Hh(q+vec2(0.,e))-Hh(q-vec2(0.,e));
  vec3 n=normalize(vec3(-hx/(2.*e)*.05,-hy/(2.*e)*.05,1.));
  float t=clamp(-d/.055,0.,1.); float mask=smoothstep(.0025,-.0025,d);
  // ombre portée du verre sur le fond
  vec2 qs=q+vec2(.012,.03); float ds=map(qs); vec3 col=bg*(1.-.5*smoothstep(.018,-.02,ds))+tint*.06*smoothstep(.018,0.,d);
  if(mask>0.){
    vec2 off=n.xy*uRefr*(.35+.65*(1.-t*.7));
    vec3 sh=vec3(texture2D(tBg,vUv-off*.92).r,texture2D(tBg,vUv-off).g,texture2D(tBg,vUv-off*1.09).b);
    vec3 fr=texture2D(tBg,vUv-off,5.).rgb;
    vec3 g=mix(sh,fr,uFrost)*1.08+tint*(.045+.05*t);
    g=mix(g,tint*1.25+vec3(.12),fill*smoothstep(.0,.02,-d));          // mots : remplis de lumière
    vec3 L=normalize(vec3(-.45+.25*sin(uTime*.5),.6,.65)); vec3 V=vec3(0.,0.,1.);
    float spec=pow(max(dot(reflect(-L,n),V),0.),70.)*1.6+pow(max(dot(reflect(-normalize(vec3(.6,-.4,.7)),n),V),0.),40.)*.35;
    float rim=pow(1.-n.z,1.6); float edge=1.-t;
    float hl=smoothstep(.15,.95,dot(normalize(n.xy+1e-5),normalize(L.xy)))*edge;
    float fres=.04+.96*pow(1.-n.z,3.); g+=envRefl(reflect(-V,n))*fres*.9;                  // reflets d'un studio de lumière
    g+=vec3(.75,.88,1.)*(rim*.5+hl*.8)+vec3(1.)*spec; g*=mix(.82,1.,t); g*=mix(vec3(1.),.9+tint*.12,t*.6);   // absorption dans l'épaisseur
    col=mix(col,g,mask); }
  col=mix(col,vec3(1.4),smoothstep(.9,1.6,uFlood));
  gl_FragColor=vec4(col,1.); }`;

// ───────────────────────── appareils 3D (dessins originaux, sans marque) ─────────────────────────
function rr(w, h, r) { const s = new THREE.Shape(); const x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s; }
const SCREEN_FRAG = `precision highp float; uniform sampler2D uMap; uniform float uScroll,uWin,uGain,uAspect,uRad,uSheen; varying vec2 vUv;
  void main(){ vec3 c=min(texture2D(uMap,vec2(vUv.x,1.-(uScroll+(1.-vUv.y)*uWin))).rgb,vec3(.93));
    vec2 p=(vUv-.5)*vec2(uAspect,1.); vec2 q=vec2(uAspect,1.)*.5-uRad; float d=length(max(abs(p)-q,0.))-uRad;
    c+=vec3(.6,.75,1.)*pow(max(0.,1.-abs(vUv.x*.8+vUv.y*.5-uSheen)),12.)*.06;      // reflet qui glisse sur la dalle
    gl_FragColor=vec4(c*uGain,smoothstep(.003,-.003,d)); }`;
const SVS = `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`;
function screenMesh(tex, w, h, rad, win = 1) {
  const m = new THREE.ShaderMaterial({ vertexShader: SVS, fragmentShader: SCREEN_FRAG, transparent: true,
    uniforms: { uMap: { value: tex }, uScroll: { value: 0 }, uWin: { value: win }, uGain: { value: 1 }, uAspect: { value: w / h }, uRad: { value: rad / h }, uSheen: { value: -1 } } });
  return new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); }
const M = {
  frame: () => new THREE.MeshStandardMaterial({ color: 0x4a4f5a, metalness: 1, roughness: 0.26, envMapIntensity: 1.9 }),      // métal brossé sombre
  alu: () => new THREE.MeshStandardMaterial({ color: 0x8c93a1, metalness: 1, roughness: 0.34, envMapIntensity: 1.5 }),
  glass: () => new THREE.MeshStandardMaterial({ color: 0x020304, metalness: 0.2, roughness: 0.06, envMapIntensity: 1.6 }),   // dalle noire brillante
  matte: () => new THREE.MeshStandardMaterial({ color: 0x14171d, metalness: 0.5, roughness: 0.5, envMapIntensity: 0.9 }),
  lens: () => new THREE.MeshStandardMaterial({ color: 0x05070b, metalness: 0.9, roughness: 0.08, envMapIntensity: 2.2 }),
};
function makePhone(tex, win) {       // 0,72 × 1,50 : bords fins, coins arrondis, poinçon caméra, boutons, bloc optique au dos
  const g = new THREE.Group(); const Wd = 0.72, Hd = 1.5, D = 0.062, R = 0.105;
  const body = new THREE.Mesh(new THREE.ExtrudeGeometry(rr(Wd - 0.03, Hd - 0.03, R - 0.015), { depth: D - 0.03, bevelEnabled: true, bevelThickness: 0.015, bevelSize: 0.015, bevelSegments: 6, curveSegments: 28 }), M.frame());
  body.position.z = -D / 2 + 0.015 - (D - 0.03) / 2 - 0.0; body.position.z = -(D - 0.03) / 2; g.add(body);
  const front = new THREE.Mesh(new THREE.ShapeGeometry(rr(Wd - 0.022, Hd - 0.022, R - 0.011), 28), M.glass()); front.position.z = D / 2 + 0.0004; g.add(front);
  const scr = screenMesh(tex, Wd - 0.05, Hd - 0.05, R - 0.025, win); scr.position.z = D / 2 + 0.001; g.add(scr);
  const hole = new THREE.Mesh(new THREE.CircleGeometry(0.014, 24), new THREE.MeshBasicMaterial({ color: 0x000000 })); hole.position.set(0, Hd / 2 - 0.07, D / 2 + 0.0016); g.add(hole);
  const back = new THREE.Mesh(new THREE.ShapeGeometry(rr(Wd - 0.022, Hd - 0.022, R - 0.011), 28), M.matte()); back.position.z = -D / 2 - 0.0004; back.rotation.y = Math.PI; g.add(back);
  const isl = new THREE.Mesh(new THREE.ExtrudeGeometry(rr(0.3, 0.32, 0.07), { depth: 0.012, bevelEnabled: true, bevelThickness: 0.006, bevelSize: 0.006, bevelSegments: 3, curveSegments: 16 }), M.frame());
  isl.rotation.y = Math.PI; isl.position.set(0.17, Hd / 2 - 0.24, -D / 2 - 0.002); g.add(isl);
  for (const [x, y] of [[0.105, 0.07], [0.235, 0.07], [0.17, -0.07]]) { const l = new THREE.Mesh(new THREE.CylinderGeometry(0.048, 0.048, 0.016, 28), M.lens()); l.rotation.x = Math.PI / 2; l.position.set(x, Hd / 2 - 0.24 + y, -D / 2 - 0.024); g.add(l); }
  for (const [x, y, h] of [[Wd / 2 + 0.003, 0.22, 0.2], [-Wd / 2 - 0.003, 0.3, 0.1], [-Wd / 2 - 0.003, 0.15, 0.1]]) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.01, h, 0.022), M.frame()); b.position.set(x, y, 0); g.add(b); }
  g.userData = { u: scr.material.uniforms }; return g; }
function keysTexture() { const c = document.createElement('canvas'); c.width = 1100; c.height = 430; const x = c.getContext('2d'); x.fillStyle = '#1b1e25'; x.fillRect(0, 0, 1100, 430);
  const rows = [14, 14, 13, 12, 11]; let y = 14; for (const n of rows) { const kw = (1100 - 28 - (n - 1) * 8) / n; for (let i = 0; i < n; i++) { x.fillStyle = '#0c0e12'; x.beginPath(); x.roundRect(14 + i * (kw + 8), y, kw, 60, 9); x.fill(); } y += 68; }
  x.fillStyle = '#0c0e12'; x.beginPath(); x.roundRect(14, y, 150, 60, 9); x.fill(); x.beginPath(); x.roundRect(172, y, 150, 60, 9); x.fill(); x.beginPath(); x.roundRect(330, y, 440, 60, 9); x.fill(); x.beginPath(); x.roundRect(778, y, 150, 60, 9); x.fill(); x.beginPath(); x.roundRect(936, y, 150, 60, 9); x.fill();
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
function makeLaptop(tex, win) {      // portable 2,6 × 1,75 : base aluminium, clavier, pavé tactile, écran à bords fins sur charnière
  const g = new THREE.Group(); const Wd = 2.6, Dp = 1.75, T = 0.06;
  const base = new THREE.Mesh(new THREE.ExtrudeGeometry(rr(Wd - 0.03, Dp - 0.03, 0.1), { depth: T - 0.03, bevelEnabled: true, bevelThickness: 0.015, bevelSize: 0.015, bevelSegments: 5, curveSegments: 20 }), M.alu());
  base.rotation.x = -Math.PI / 2; base.position.y = -T + 0.015; g.add(base);
  const kb = new THREE.Mesh(new THREE.PlaneGeometry(2.25, 0.88), new THREE.MeshStandardMaterial({ map: keysTexture(), metalness: 0.3, roughness: 0.6 })); kb.rotation.x = -Math.PI / 2; kb.position.set(0, 0.0015, -0.2); g.add(kb);
  const pad = new THREE.Mesh(new THREE.ShapeGeometry(rr(0.95, 0.5, 0.04), 12), new THREE.MeshStandardMaterial({ color: 0x7d8492, metalness: 1, roughness: 0.42, envMapIntensity: 1.2 })); pad.rotation.x = -Math.PI / 2; pad.position.set(0, 0.0015, 0.55); g.add(pad);
  const lid = new THREE.Group(); lid.position.set(0, 0.004, -Dp / 2 + 0.03); g.add(lid);
  const LH = 1.7, sh = new THREE.Mesh(new THREE.ExtrudeGeometry(rr(Wd - 0.02, LH - 0.02, 0.09), { depth: 0.014, bevelEnabled: true, bevelThickness: 0.01, bevelSize: 0.01, bevelSegments: 4, curveSegments: 20 }), M.alu());
  sh.position.set(0, LH / 2, -0.03); lid.add(sh);
  const fr = new THREE.Mesh(new THREE.ShapeGeometry(rr(Wd - 0.03, LH - 0.03, 0.085), 20), M.glass()); fr.position.set(0, LH / 2, 0.0052); lid.add(fr);
  const scr = screenMesh(tex, Wd - 0.09, (Wd - 0.09) / 1.6, 0.055, win); scr.position.set(0, LH / 2 + 0.01, 0.006); lid.add(scr);
  g.userData = { u: scr.material.uniforms, lid }; return g; }
function makeTV(tex, win) {          // téléviseur 3,4 × 1,95 : dalle bord à bord, tranche métal, pied central
  const g = new THREE.Group(); const Wd = 3.4, Hd = 1.95;
  const body = new THREE.Mesh(new THREE.ExtrudeGeometry(rr(Wd - 0.02, Hd - 0.02, 0.03), { depth: 0.03, bevelEnabled: true, bevelThickness: 0.01, bevelSize: 0.01, bevelSegments: 4, curveSegments: 12 }), M.frame()); body.position.z = -0.04; g.add(body);
  const fr = new THREE.Mesh(new THREE.ShapeGeometry(rr(Wd - 0.012, Hd - 0.012, 0.028), 12), M.glass()); fr.position.z = 0.0004; g.add(fr);
  const scr = screenMesh(tex, Wd - 0.04, Hd - 0.04, 0.02, win); scr.position.z = 0.001; g.add(scr);
  const neck = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.34, 0.05), M.frame()); neck.position.set(0, -Hd / 2 - 0.15, -0.06); g.add(neck);
  const foot = new THREE.Mesh(new THREE.ExtrudeGeometry(rr(1.2, 0.42, 0.2), { depth: 0.02, bevelEnabled: true, bevelThickness: 0.008, bevelSize: 0.008, bevelSegments: 3, curveSegments: 20 }), M.alu()); foot.rotation.x = -Math.PI / 2; foot.position.set(0, -Hd / 2 - 0.33, 0.0); g.add(foot);
  g.userData = { u: scr.material.uniforms }; return g; }

export async function build(stage) {
  const r = stage.renderer;
  const names = ['mob_home', 'desk_matchs', 'desk_l1', 'mob_l1', 'mob_l2', 'mob_l3'];
  const ui = await Promise.all(names.map((n) => loadTex(`${RES}ui/${n}.png`)));
  const sdf = await loadTex(`${RES}verre/sdf_mots.png`, false); sdf.generateMipmaps = false; sdf.minFilter = THREE.LinearFilter;
  const sdfL = await loadTex(`${RES}verre/sdf_logos.png`, false); sdfL.generateMipmaps = false; sdfL.minFilter = THREE.LinearFilter;
  const bassData = await (await fetch('./data/film_B_basses.json')).json();
  const bass = (t) => { const x = t * bassData.rate, i = Math.floor(x); if (i < 0) return 0; const e = bassData.env; if (i >= e.length - 1) return 0; return lerp(e[i], e[i + 1], x - i); };
  const end = await buildEndcard();
  const bgRT = new THREE.WebGLRenderTarget(stage.w, stage.h, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter });
  const ocam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); const quad = new THREE.PlaneGeometry(2, 2);
  const bgMat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: BG_FRAG, depthTest: false, uniforms: { uT: { value: 0 }, uEnergy: { value: 0 }, uPulse: { value: 0 }, uAccent: { value: new THREE.Vector3(...LIM) } } });
  const bgScene = new THREE.Scene(); bgScene.add(new THREE.Mesh(quad, bgMat));
  const U = { tBg: { value: bgRT.texture }, tSdf: { value: sdf }, tLogo: { value: sdfL },
    uPos: { value: Array.from({ length: N }, () => new THREE.Vector2()) }, uSize: { value: Array.from({ length: N }, () => new THREE.Vector2()) },
    uPar: { value: Array.from({ length: N }, () => new THREE.Vector4()) }, uCont: { value: Array.from({ length: N }, () => new THREE.Vector4(-1, 0, 1, 0)) },
    uTint: { value: Array.from({ length: N }, () => new THREE.Vector3(1, 1, 1)) }, uRot: { value: new Array(N).fill(0) }, uFill: { value: new Array(N).fill(0) },
    uK: { value: 0.1 }, uTime: { value: 0 }, uRip: { value: 0 }, uRipPh: { value: 0 }, uRipC: { value: new THREE.Vector2() }, uTiltX: { value: 0 }, uTiltY: { value: 0 }, uZoom: { value: 1 }, uRefr: { value: 0.1 }, uFrost: { value: 0.32 }, uFlood: { value: 0 }, uBass: { value: 0 } };
  const gMat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: GLASS_FRAG, depthTest: false, uniforms: U });
  const gScene = new THREE.Scene(); gScene.add(new THREE.Mesh(quad, gMat));
  const PWIN = (1170 / ((0.72 - 0.05) / (1.5 - 0.05))) / 7200;

  // scène des appareils : rendue par-dessus le verre, avec son reflet dans un sol miroir
  const dev = new THREE.Scene(); dev.environment = studioEnv(r); const dcam = new THREE.PerspectiveCamera(30, W / H, 0.1, 200);
  const key = new THREE.DirectionalLight(0xffffff, 1.4); key.position.set(-3, 6, 6); const rimB = new THREE.PointLight(0x3d8bff, 60, 0, 2); rimB.position.set(-5, 1, -2); const rimG = new THREE.PointLight(0xc8f53a, 22, 0, 2); rimG.position.set(5, -0.5, 1); dev.add(key, rimB, rimG);
  const FLOOR = -1.14; const world = new THREE.Group(), mirror = new THREE.Group(); mirror.scale.y = -1; mirror.position.y = 2 * FLOOR; dev.add(mirror, world);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 40), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uT: { value: 0 }, uA: { value: 1 }, uBass: { value: 0 } },
    vertexShader: `varying vec3 vW; void main(){ vec4 w=modelMatrix*vec4(position,1.); vW=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }`,
    fragmentShader: `precision highp float; varying vec3 vW; uniform float uT,uA,uBass;
      void main(){ float dist=length(vW.xz-vec2(0.,6.)); vec2 g=abs(fract(vW.xz*.9+vec2(0.,uT*.12))-.5); float line=smoothstep(.485,.5,max(g.x,g.y));
        float fade=exp(-dist*.14); vec3 c=vec3(.004,.008,.02)+vec3(.05,.16,.5)*line*fade*(.5+uBass*1.2);
        gl_FragColor=vec4(c,(.72+.22*smoothstep(4.,16.,dist))*uA); }` }));
  floor.rotation.x = -Math.PI / 2; floor.position.y = FLOOR; floor.renderOrder = 1; dev.add(floor);
  const mk = () => ({ phone: makePhone(ui[0], PWIN), laptop: makeLaptop(ui[1], 1), tv: makeTV(ui[2], 0.5), p3: [3, 4, 5].map((i) => makePhone(ui[i], PWIN)) });
  const A = mk(), Bm = mk(); for (const s of [[A, world], [Bm, mirror]]) { s[1].add(s[0].phone, s[0].laptop, s[0].tv, ...s[0].p3); }
  const all = (f) => { f(A); f(Bm); };
  function put(name, o, idx) { all((S_) => { const d = idx === undefined ? S_[name] : S_[name][idx]; const s = o.s ?? 1; d.visible = s > 0.002; if (!d.visible) return;
    d.position.set(o.p[0], o.p[1], o.p[2]); d.rotation.set(o.r[0], o.r[1], o.r[2]); d.scale.setScalar(s); const u = d.userData.u; u.uGain.value = o.g ?? 1; if (o.scroll !== undefined) u.uScroll.value = o.scroll; u.uSheen.value = o.sheen ?? -1; if (o.lid !== undefined && d.userData.lid) d.userData.lid.rotation.x = o.lid; }); }
  const devPass = new (stage.pass.constructor)(dev, dcam); devPass.clear = false; devPass.clearDepth = true; devPass.enabled = false; stage.composer.insertPass(devPass, 1);

  const OFF = { p: [0, 0], s: [0, 0], ta: 0, tb: 0, m: 0, rad: 0, rot: 0, tint: SIL, fill: 0, c: [-1, 0, 1, 0] };
  const mixv = (a, b, u) => a.map((x, i) => lerp(x, b[i], u));
  function set(i, o) { const s = { ...OFF, ...o };
    U.uPos.value[i].set(s.p[0], s.p[1]); U.uSize.value[i].set(s.s[0], s.s[1]); U.uPar.value[i].set(s.ta, s.tb, s.m, s.rad); U.uRot.value[i] = s.rot;
    U.uTint.value[i].set(...s.tint); U.uFill.value[i] = s.fill; U.uCont.value[i].set(...s.c); }
  const HID = { p: [0, -9, 0], r: [0, 0, 0], s: 0 };
  const L3 = (a, b, u) => [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)];

  function update(t, st) {
    const fx = st.fx; fx.uFade.value = seg(t, 0, 0.2); fx.uFlash.value = 0; fx.uExposure.value = 1; fx.uVig.value = 0.9; fx.uGrain.value = 0.014; fx.uCA.value = 0.004;
    st.bloom.radius = 0.7; st.bloom.threshold = 1.0;
    const b = (t - T0) / P; const bs = bass(t); st.bloom.strength = 0.45 + 0.3 * bs;
    if (b >= END) { devPass.enabled = false; st.use(end.scene, end.cam); end.update(t - B(END)); fx.uFlash.value = Math.exp(-(t - B(END)) * 9) * 1.2; st.bloom.strength = 0.16; fx.uCA.value = 0; fx.uGrain.value = 0.012; fx.uVig.value = 0.85; return; }
    const S = (a, c) => seg(b, a, c); const fb = b - Math.floor(b); const pulse = b >= 0 ? Math.exp(-fb * 4.5) : 0;
    const hit = (x) => (b >= x ? Math.exp(-(b - x) * 1.8) : 0);
    for (let i = 0; i < N; i++) set(i, OFF);
    let k = 0.12, tiltX = 0.05 * Math.sin(b * 0.2), tiltY = 0.1 * Math.sin(b * 0.13), zoom = 1, ripC = [0, 0], frost = 0.3, flood = 0, accent = LIM, energy = 0.4 + 0.25 * S(0, 8);
    const tints = [SIL, BLU, LIM]; const LX = 0.5;
    if (b < 8) {                                    // mesures 1–2 : une goutte naît et respire
      const g = E.back(S(0.2, 2.2));
      for (let i = 0; i < 3; i++) { const a = b * 0.9 + i * 2.1; set(i, { p: [Math.cos(a) * 0.035, Math.sin(a * 1.3) * 0.035], s: [g * 0.1 * (1 + 0.07 * pulse * (b > 1 ? 1 : 0)), 0], tint: ICE }); }
      k = 0.16;
    } else if (b < 24) {                            // mesures 3–6 : elle se divise en trois gouttes, qui deviennent les logos des trois championnats
      const sp = E.io3(S(8, 10.4)), lg = smooth(S(9.6, 12)); const Lf = b < 12 ? -1 : Math.min(2, Math.floor((b - 12) / 4));
      for (let i = 0; i < 3; i++) { const lb = b - 12 - i * 4; const act = b >= 12 ? smooth(seg(lb, 0, 0.8)) * (1 - smooth(seg(lb, 3.4, 4.0))) * (i === 2 && b > 23 ? 1 : 1) : 0;
        const hs = lerp(0.105, lerp(0.17, 0.27, act), lg) * (1 + 0.02 * pulse * act);
        set(i, { p: [(i - 1) * LX * sp, 0.01 + 0.02 * act], s: [hs, hs], ta: 0, tb: 7 + i, m: lg, tint: mixv(ICE, tints[i], sp), fill: lg * lerp(0.42, 0.9, act) }); }
      k = lerp(0.2, 0.012, S(10.2, 11.8)); energy = 0.55 + 0.2 * S(12, 24); if (Lf >= 0) { accent = tints[Lf]; ripC = [(Lf - 1) * LX, 0.02]; }
    } else if (b < 40) {                            // mesures 7–10 : les logos redeviennent liquides, fusionnent en hexagone ; le morceau retient son souffle
      const ml = smooth(S(24, 26)), j = E.io3(S(25, 28.5)), hx = smooth(S(28, 30.5)), gr = E.out5(S(28, 31.5));
      for (let i = 1; i < 3; i++) { const a = i * 2.094 + b * 0.5; const hs = lerp(0.17, 0.085, ml) * (1 - hx);
        set(i, { p: [lerp((i - 1) * LX, Math.cos(a) * 0.05, j), lerp(0.01, Math.sin(a) * 0.05, j)], s: [hs, hs], ta: 0, tb: 7 + i, m: 1 - ml, tint: tints[i], fill: 0.42 * (1 - ml) }); }
      const squeeze = 1 - 0.16 * E.in3(S(38.6, 40));
      const hs0 = lerp(lerp(0.17, 0.085, ml), 0.3, gr) * (1 + 0.025 * pulse + 0.05 * bs) * squeeze;
      set(0, { p: [lerp(-LX, Math.cos(b * 0.5) * 0.05 * (1 - hx), j), lerp(0.01, Math.sin(b * 0.5) * 0.05 * (1 - hx), j)], s: [hs0, hs0], ta: hx > 0 ? 0 : 0, tb: hx > 0 ? 2 : 7, m: hx > 0 ? hx : 1 - ml, rad: 0.03, rot: 1.047 * E.io3(S(30, 38)), tint: mixv(SIL, ICE, hx), fill: 0.42 * (1 - ml) * (hx > 0 ? 0 : 1) });
      k = lerp(0.012, 0.22, S(24.5, 27)); energy = 0.65 + 0.3 * S(28, 32) - 0.25 * S(32, 34) + 0.3 * S(38, 40); frost = 0.34;
    } else if (b >= 80) {                           // mesures 21–22 : un prix de verre, puis le verre envahit l'écran
      const a = E.back(S(80.2, 81.6));
      set(6, { p: [0.04, 0.02], s: [0.22 * seg(b, 80, 80.6) * (1 - seg(b, 80.6, 81.8)), 0], tint: LIM });
      set(7, { p: [0.04, 0.02], s: [0.7 * a * (1 + 0.012 * pulse + 0.02 * bs), 0.175 * a], ta: 6, tint: LIM, fill: 0.9 });
      flood = Math.pow(S(87, 88), 3) * 1.7; k = 0.1; energy = 1; ripC = [0.04, 0.02]; tiltY = 0.06 * Math.sin(b * 0.35); frost = 0.34 + 0.4 * S(87, 88);
    } else { energy = 0.85; }
    U.uK.value = k; U.uTime.value = t; U.uRip.value = (b >= 8 ? pulse * 0.4 : pulse * 0.25) + bs * 1.5; U.uRipPh.value = fb * 16 + t * 3; U.uRipC.value.set(...ripC); U.uBass.value = bs;
    U.uTiltX.value = tiltX; U.uTiltY.value = tiltY; U.uZoom.value = zoom * (1 + 0.025 * bs); U.uFrost.value = frost; U.uFlood.value = flood; U.uRefr.value = 0.11 + 0.05 * bs;
    bgMat.uniforms.uT.value = t; bgMat.uniforms.uEnergy.value = energy; bgMat.uniforms.uPulse.value = pulse * 0.3 + bs * 0.9; bgMat.uniforms.uAccent.value.set(...accent);
    r.setRenderTarget(bgRT); r.render(bgScene, ocam); r.setRenderTarget(null);
    st.use(gScene, ocam);
    fx.uFlash.value = hit(40) * 0.9 + hit(72) * 1.0 + hit(80) * 0.7 + Math.pow(S(87.3, 88), 4) * 1.0;

    // ── appareils 3D : chaque entrée tombe sur un double coup de basse (40, 48, 56, 64), l'ensemble sur le drop (72) ──
    devPass.enabled = b >= 40 && b < 80; if (!devPass.enabled) return;
    const sheen = ((t * 0.25) % 2.4) - 0.6; const fl = Math.sin(t * 1.1) * 0.02, kick = 1 + 0.035 * bs;
    put('phone', HID); put('laptop', HID); put('tv', HID); for (let i = 0; i < 3; i++) put('p3', HID, i);
    let cp = [0, 0.32, 6.2], cl = [0, -0.12, 0];
    if (b < 48) { const u = E.expo(S(40, 41.7)), o = E.in3(S(47.3, 48));
      put('phone', { p: [1.32, lerp(-3.4, -0.02, u) + fl + o * 4.5, 0.3], r: [lerp(0.7, 0.03, u) - o * 0.5, lerp(-3.4, -0.46, u) + Math.sin(t * 0.6) * 0.03, lerp(0.25, 0.02, u)], s: 1.36 * kick, scroll: 0.008 + 0.05 * smooth(S(42, 48)), sheen });
      cp = [lerp(0.25, -0.1, S(40, 48)), 0.32, lerp(6.5, 5.9, E.out3(S(40, 48)))];
    } else if (b < 56) { const u = E.expo(S(48, 49.7)), o = E.in3(S(55.3, 56));
      put('laptop', { p: [lerp(5.5, 1.25, u) + o * 5, -0.98 + fl * 0.5, 0.3], r: [0.0, lerp(-1.4, -0.5, u) + Math.sin(t * 0.5) * 0.02, 0], s: 0.8 * kick, lid: lerp(1.56, -0.24, E.out5(S(48.4, 50.8))), g: smooth(S(49.0, 50.4)), scroll: 0, sheen });
      cp = [lerp(-0.2, 0.25, S(48, 56)), lerp(0.45, 0.3, S(48, 56)), lerp(6.4, 5.8, E.out3(S(48, 56)))];
    } else if (b < 64) { const u = E.expo(S(56, 57.7)), o = E.in3(S(63.3, 64));
      put('tv', { p: [1.12, lerp(-3.6, 0.02, u) - o * 4, lerp(-3, -0.7, u)], r: [0, -0.34 + Math.sin(t * 0.5) * 0.02, 0], s: 0.8 * kick, scroll: 0.33 * E.io3(S(57, 61.5)), sheen });
      cp = [lerp(0.3, -0.15, S(56, 64)), 0.3, lerp(6.5, 5.9, E.out3(S(56, 64)))];
    } else if (b < 72) { const roll = E.in3(S(67, 72));
      for (let i = 0; i < 3; i++) { const u = E.expo(seg(b, 64 + i, 65.4 + i));
        put('p3', { p: [0.5 + i * 0.84, lerp(3.6, -0.22 + (i === 1 ? 0.12 : 0), u) + fl + roll * 0.25 * Math.sin(t * 9 + i), 0.1 * i - roll * 1.2], r: [lerp(-0.6, 0.02, u), -0.32 + roll * (2.2 + i * 0.5) + Math.sin(t * 0.6 + i) * 0.03, 0], s: 0.98 * kick * (1 - 0.25 * roll), scroll: 0.02 + 0.08 * smooth(S(65, 72)), sheen }, i); }
      cp = [lerp(-0.25, 0.2, S(64, 72)), 0.3, lerp(6.4, 6.0, S(64, 72)) + roll * 0.5];
    } else { const u = E.expo(S(72, 73.3)), o = E.in3(S(79.2, 80)), sc = (1 - o * 0.9) * kick; const orb = lerp(-0.55, 0.55, smooth(S(72, 80)));
      put('tv', { p: [0, 0.12 + fl * 0.4, lerp(-7, -3.4, u)], r: [0, 0, 0], s: 1.0 * sc, scroll: 0.33, sheen });
      put('laptop', { p: [lerp(-5, -1.55, u), -1.0, 0.5], r: [0, 0.48, 0], s: 0.66 * sc, lid: -0.24, scroll: 0, sheen });
      put('phone', { p: [lerp(5, 1.72, u), -0.3 + fl, 0.95], r: [0.02, -0.5, 0.02], s: 1.0 * sc, scroll: 0.03, sheen });
      cp = [orb, 0.42, lerp(7.4, 6.7, E.out3(S(72, 80)))]; cl = [0, -0.2, -0.6];
    }
    dcam.position.set(cp[0], cp[1], cp[2] - 0.1 * bs); dcam.lookAt(cl[0], cl[1], cl[2]);
    floor.material.uniforms.uT.value = t; floor.material.uniforms.uBass.value = bs; floor.material.uniforms.uA.value = 1;
    rimB.intensity = 60 + 60 * bs; rimG.intensity = 22 + 30 * bs;
  }

  // titres : fixes, simple fondu, ni tiret ni point final
  function title(ctx, b, a, c, l1, l2, sub, size = 80) {
    if (b < a || b > c) return; const al = smooth(seg(b, a + 0.5, a + 1.6)) * (1 - smooth(seg(b, c - 0.9, c - 0.15))); const X = 150, y = l2 ? 440 : 500;
    ctx.save(); ctx.shadowColor = 'rgba(0,0,0,0.55)'; ctx.shadowBlur = 24;
    txt(ctx, l1, X, y, { size, weight: 800, stretch: 125, track: -1, alpha: al, color: '#f4f6fb' });
    if (l2) txt(ctx, l2, X, y + size * 1.1, { size, weight: 800, stretch: 125, track: -1, alpha: al, color: '#f4f6fb' });
    if (sub) txt(ctx, sub, X + 3, y + (l2 ? size * 1.1 : 0) + 66, { size: 28, weight: 500, stretch: 100, family: 'Inter', color: '#b9c5db', alpha: al });
    ctx.restore(); }
  function text(t, ctx) {
    const b = (t - T0) / P;
    if (b >= END) return end.text(t - B(END), ctx);
    title(ctx, b, 40, 48, 'ENFIN', 'RÉUNIES', 'Tout le football français dans une seule application');
    title(ctx, b, 48, 56, 'TOUTES', 'LES AFFICHES', 'Chaque rencontre, sa propre page');
    title(ctx, b, 56, 64, 'CHAQUE', 'JOURNÉE', 'Classements et résultats des trois championnats');
    title(ctx, b, 64, 72, 'TROIS', 'CHAMPIONNATS', 'Chacun sa page, tous dans votre poche', 66);
    if (b >= 72 && b < 80) { const al = smooth(seg(b, 72.6, 73.8)) * (1 - smooth(seg(b, 79, 79.7))); ctx.save(); ctx.shadowColor = 'rgba(0,0,0,0.7)'; ctx.shadowBlur = 26;
      txt(ctx, 'ET BIEN PLUS ENCORE', W / 2, 150, { size: 70, weight: 800, stretch: 125, track: -1, align: 'center', alpha: al, color: '#f4f6fb' });
      txt(ctx, 'De nombreuses autres fonctionnalités à découvrir sur l’application et sur le site', W / 2, 206, { size: 29, weight: 500, stretch: 100, family: 'Inter', align: 'center', color: '#c3cee2', alpha: al }); ctx.restore(); }
    if (b >= 80) { const al = smooth(seg(b, 81.4, 82.6)) * (1 - smooth(seg(b, 86.2, 87)));
      txt(ctx, 'LES TROIS CHAMPIONNATS INCLUS', W / 2 + 40, 290, { size: 24, weight: 700, stretch: 112, track: 8, align: 'center', color: '#dbe4f5', alpha: al });
      txt(ctx, 'DÈS', W / 2 - 470, 478, { size: 40, weight: 700, stretch: 125, track: 2, align: 'right', color: '#dbe4f5', alpha: al });
      txt(ctx, 'PAR MOIS*', W / 2 + 40, 770, { size: 34, weight: 700, stretch: 125, track: 6, align: 'center', color: '#dbe4f5', alpha: al });
      txt(ctx, '*Offre étudiante, sur justificatif. Offre standard : 19,99 €/mois avec engagement de 12 mois. Voir conditions sur Hexagoal TV.', W / 2, 1012, { size: 19, weight: 500, stretch: 100, family: 'Inter', align: 'center', color: '#8793ad', alpha: al }); }
  }
  const blur = (t) => { const b = (t - T0) / P; if (b < 40 || b >= 80) return 1; const f = b % 8; return f < 1.6 || f > 7.2 || (b > 67 && b < 72) ? 4 : 1; };
  return { update, text, blur, duration: DURATION };
}
