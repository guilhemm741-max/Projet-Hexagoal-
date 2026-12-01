// FILM B — « VERRE LIQUIDE » (film produit, 88 temps à 152,66 BPM ≈ 34,6 s, 25 i/s)
// Un seul tempo : tout est écrit en temps (b) sur la grille du morceau, premier temps à T0.
// Une matière unique — du verre liquide — naît, se divise en trois, fusionne, devient l'application, le prix, puis le logo.
import * as THREE from 'three';
import { W, H, RES, E, seg, clamp, lerp, smooth, txt, measure, loadTex } from './common.js';
import { buildEndcard } from './endcard.js';

export const BPM = 152.66, T0 = 0.05, BEATS = 88;
const P = 60 / BPM; const B = (b) => T0 + b * P;
export const DURATION = Math.round(B(BEATS) * 25) / 25;
const END = 72;                                  // temps de l'impact du logo (début de la 19e mesure : le morceau est à pleine puissance)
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
uniform sampler2D tBg,tSdf,tU0,tU1,tU2,tU3,tU4,tU5;
uniform vec2 uPos[${N}],uSize[${N}]; uniform vec4 uPar[${N}],uCont[${N}]; uniform vec3 uTint[${N}]; uniform float uRot[${N}],uFill[${N}];
uniform float uK,uTime,uRip,uRipPh,uTiltX,uTiltY,uZoom,uRefr,uFrost,uFlood; uniform vec2 uRipC;
float sdBox(vec2 p,vec2 b,float r){ vec2 q=abs(p)-b+r; return length(max(q,0.))+min(max(q.x,q.y),0.)-r; }
float sdHex(vec2 p,float r){ const vec3 k=vec3(-.8660254,.5,.5773503); p=abs(p.yx); p-=2.*min(dot(k.xy,p),0.)*k.xy; p-=vec2(clamp(p.x,-k.z*r,k.z*r),r); return length(p)*sign(p.y); }
float sdText(vec2 l,vec2 hs,float row){ float bx=sdBox(l,hs,0.); if(bx>0.) return bx+.09375*hs.x; vec2 u=l/hs;
  float s=texture2D(tSdf,vec2(u.x*.5+.5,1.-(row+1.)/4.+(u.y*.5+.5)/4.)).r; return (.5-s)*.1875*hs.x; }
float prim(float ty,vec2 l,vec2 hs,float rad){
  if(ty<.5) return length(l)-hs.x;
  if(ty<1.5) return sdBox(l,hs,min(rad,min(hs.x,hs.y)));
  if(ty<2.5) return sdHex(l,max(hs.x-rad,.0001))-rad;
  return sdText(l,hs,ty-3.); }
float smin(float a,float b,float k){ float h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25; }
vec2 rot(vec2 p,float a){ float c=cos(a),s=sin(a); return vec2(c*p.x+s*p.y,-s*p.x+c*p.y); }
float shapeD(int i,vec2 q,out vec2 l){ l=rot(q-uPos[i],uRot[i]); float a=prim(uPar[i].x,l,uSize[i],uPar[i].w); if(uPar[i].z<=0.) return a; return mix(a,prim(uPar[i].y,l,uSize[i],uPar[i].w),uPar[i].z); }
float map(vec2 q){ float d=9.; vec2 l; for(int i=0;i<${N};i++){ if(uSize[i].x<=0.) continue; d=smin(d,shapeD(i,q,l),uK); } return d-uFlood; }
float Hh(vec2 q){ float d=map(q); float t=clamp(-d/.055,0.,1.); float h=sqrt(max(1.-(1.-t)*(1.-t),0.));
  float rr=length(q-uRipC); h+=uRip*sin(52.*rr-uRipPh)*exp(-2.6*rr)*.05*t; return h; }
vec3 cont(float idx,vec2 uv){ if(idx<.5) return texture2D(tU0,uv).rgb; if(idx<1.5) return texture2D(tU1,uv).rgb; if(idx<2.5) return texture2D(tU2,uv).rgb; if(idx<3.5) return texture2D(tU3,uv).rgb; if(idx<4.5) return texture2D(tU4,uv).rgb; return texture2D(tU5,uv).rgb; }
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
  float ds=map(q+vec2(.012,.03)); vec3 col=bg*(1.-.5*smoothstep(.05,-.02,ds))+tint*.05*smoothstep(.05,0.,d);
  if(mask>0.){
    vec2 off=n.xy*uRefr*(.35+.65*(1.-t*.7));
    vec3 sh=vec3(texture2D(tBg,vUv-off*.92).r,texture2D(tBg,vUv-off).g,texture2D(tBg,vUv-off*1.09).b);
    vec3 fr=texture2D(tBg,vUv-off,5.).rgb;
    vec3 g=mix(sh,fr,uFrost)*1.08+tint*(.045+.05*t);
    // contenu pris dans la masse (interface de l'application)
    vec4 cc=uCont[id]; if(cc.x>-.5 && cc.w>0.){ vec2 cu=lid/uSize[id]*.5+.5+n.xy*.012; float inner=smoothstep(.014,.034,-dn)*step(0.,cu.x)*step(cu.x,1.)*step(0.,cu.y)*step(cu.y,1.);
      vec3 ui=min(cont(cc.x,vec2(cu.x,1.-(cc.y+(1.-cu.y)*cc.z))),vec3(.92)); g=mix(g,ui*1.05+g*.06,inner*cc.w); }
    g=mix(g,tint*1.25+vec3(.12),fill*smoothstep(.0,.02,-d));          // mots : remplis de lumière
    vec3 L=normalize(vec3(-.45+.25*sin(uTime*.5),.6,.65)); vec3 V=vec3(0.,0.,1.);
    float spec=pow(max(dot(reflect(-L,n),V),0.),70.)*1.6+pow(max(dot(reflect(-normalize(vec3(.6,-.4,.7)),n),V),0.),40.)*.35;
    float rim=pow(1.-n.z,1.6); float edge=1.-t;
    float hl=smoothstep(.15,.95,dot(normalize(n.xy+1e-5),normalize(L.xy)))*edge;
    g+=vec3(.75,.88,1.)*(rim*.55+hl*.85)+vec3(1.)*spec; g*=mix(.86,1.,t);
    col=mix(col,g,mask); }
  col=mix(col,vec3(1.4),smoothstep(.9,1.6,uFlood));
  gl_FragColor=vec4(col,1.); }`;

export async function build(stage) {
  const r = stage.renderer;
  const names = ['mob_home', 'desk_matchs', 'desk_l1', 'mob_l1', 'mob_l2', 'mob_l3'];
  const ui = await Promise.all(names.map((n) => loadTex(`${RES}ui/${n}.png`)));
  const sdf = await loadTex(`${RES}verre/sdf_mots.png`, false); sdf.generateMipmaps = false; sdf.minFilter = THREE.LinearFilter;
  const end = await buildEndcard();
  const bgRT = new THREE.WebGLRenderTarget(stage.w, stage.h, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter });
  const ocam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); const quad = new THREE.PlaneGeometry(2, 2);
  const bgMat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: BG_FRAG, depthTest: false, uniforms: { uT: { value: 0 }, uEnergy: { value: 0 }, uPulse: { value: 0 }, uAccent: { value: new THREE.Vector3(...LIM) } } });
  const bgScene = new THREE.Scene(); bgScene.add(new THREE.Mesh(quad, bgMat));
  const U = { tBg: { value: bgRT.texture }, tSdf: { value: sdf },
    uPos: { value: Array.from({ length: N }, () => new THREE.Vector2()) }, uSize: { value: Array.from({ length: N }, () => new THREE.Vector2()) },
    uPar: { value: Array.from({ length: N }, () => new THREE.Vector4()) }, uCont: { value: Array.from({ length: N }, () => new THREE.Vector4(-1, 0, 1, 0)) },
    uTint: { value: Array.from({ length: N }, () => new THREE.Vector3(1, 1, 1)) }, uRot: { value: new Array(N).fill(0) }, uFill: { value: new Array(N).fill(0) },
    uK: { value: 0.1 }, uTime: { value: 0 }, uRip: { value: 0 }, uRipPh: { value: 0 }, uRipC: { value: new THREE.Vector2() }, uTiltX: { value: 0 }, uTiltY: { value: 0 }, uZoom: { value: 1 }, uRefr: { value: 0.1 }, uFrost: { value: 0.32 }, uFlood: { value: 0 } };
  ui.forEach((t, i) => (U['tU' + i] = { value: t }));
  const gMat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: GLASS_FRAG, depthTest: false, uniforms: U });
  const gScene = new THREE.Scene(); gScene.add(new THREE.Mesh(quad, gMat));
  const PWIN = (1170 / 0.4626) / 7200;   // hauteur d'un écran de téléphone dans la capture

  // état d'une forme : {p:[x,y], s:[a,b], ta, tb, m, rad, rot, tint, fill, c:[idx,scroll,win,gain]}
  const OFF = { p: [0, 0], s: [0, 0], ta: 0, tb: 0, m: 0, rad: 0, rot: 0, tint: SIL, fill: 0, c: [-1, 0, 1, 0] };
  const mixv = (a, b, u) => a.map((x, i) => lerp(x, b[i], u));
  function set(i, o) { const s = { ...OFF, ...o };
    U.uPos.value[i].set(s.p[0], s.p[1]); U.uSize.value[i].set(s.s[0], s.s[1]); U.uPar.value[i].set(s.ta, s.tb, s.m, s.rad); U.uRot.value[i] = s.rot;
    U.uTint.value[i].set(...s.tint); U.uFill.value[i] = s.fill; U.uCont.value[i].set(...s.c); }

  function update(t, st) {
    const fx = st.fx; fx.uFade.value = seg(t, 0, 0.2); fx.uFlash.value = 0; fx.uExposure.value = 1; fx.uVig.value = 0.9; fx.uGrain.value = 0.014; fx.uCA.value = 0.004;
    st.bloom.strength = 0.5; st.bloom.radius = 0.7; st.bloom.threshold = 1.0;
    const b = (t - T0) / P;
    if (b >= END) { st.use(end.scene, end.cam); end.update(t - B(END)); fx.uFlash.value = Math.exp(-(t - B(END)) * 9) * 1.2; st.bloom.strength = 0.16; fx.uCA.value = 0; fx.uGrain.value = 0.012; fx.uVig.value = 0.85; return; }
    const S = (a, c) => seg(b, a, c); const fb = b - Math.floor(b); const pulse = b >= 0 ? Math.exp(-fb * 4.5) : 0;
    const hit = (x) => (b >= x ? Math.exp(-(b - x) * 1.6) : 0); const big = hit(32) + hit(40) + hit(48) + hit(56) + hit(64);
    for (let i = 0; i < N; i++) set(i, OFF);
    let k = 0.12, tiltX = 0.05 * Math.sin(b * 0.2), tiltY = 0.1 * Math.sin(b * 0.13), zoom = 1, ripC = [0, 0], frost = 0.3, flood = 0, accent = LIM, energy = 0.4 + 0.25 * S(0, 8);
    if (b < 12) {                                   // mesures 1–3 : la goutte naît, respire, puis se divise en trois
      const g = E.back(S(0.2, 2.2)), sp = E.io3(S(8, 10.6));
      const tints = [SIL, BLU, LIM];
      for (let i = 0; i < 3; i++) { const a = b * 0.9 + i * 2.1; const wob = 0.035 * (1 - sp);
        set(i, { p: [(i - 1) * 0.44 * sp + Math.cos(a) * wob, Math.sin(a * 1.3) * wob], s: [g * lerp(0.1, 0.105, sp) * (1 + 0.07 * pulse * (b > 1 ? 1 : 0)), 0], tint: mixv(ICE, tints[i], sp) }); }
      k = lerp(0.16, 0.22, sp) * (1 - 0.75 * S(10.2, 11.6)) + 0.03;
    } else if (b < 24) {                            // mesures 4–6 : LIGUE 1, LIGUE 2, LIGUE 3 — un mot de verre par mesure
      const L = Math.min(2, Math.floor((b - 12) / 4)), lb = b - 12 - L * 4; const tints = [SIL, BLU, LIM]; accent = tints[L];
      for (let i = 0; i < 3; i++) { const act = i === L ? 1 : 0; set(i, { p: [(i - 1) * 0.16, -0.36], s: [0.036 + 0.02 * act * (0.6 + 0.4 * pulse), 0], tint: tints[i], fill: 0.5 * act }); }
      const a = E.back(seg(lb, 0, 0.9)) * (1 - E.in3(seg(lb, 3.45, 3.95)));
      set(3 + L, { p: [0, 0.04], s: [0.66 * a * (1 + 0.012 * pulse), 0.165 * a], ta: 3 + L, tint: tints[L], fill: 0.88 });
      set(6, { p: [0, 0.04], s: [0.16 * (1 - seg(lb, 0, 1.1)) * seg(lb, 0, 0.15) + 0.14 * seg(lb, 3.4, 3.95) * (1 - seg(lb, 3.95, 4)), 0], tint: tints[L] }); // la goutte d'où sort le mot
      k = 0.09; energy = 0.7; ripC = [0, 0.04];
    } else if (b < 32) {                            // mesures 7–8 : les trois gouttes fusionnent en un hexagone
      const j = E.io3(S(24, 27.5)), hx = smooth(S(27, 29.5)), gr = E.out5(S(27, 30.5)); const tints = [SIL, BLU, LIM];
      for (let i = 0; i < 3; i++) { const a = i * 2.094 + b * 0.5; set(i, { p: [lerp((i - 1) * 0.16, Math.cos(a) * 0.05 * (1 - hx), j), lerp(-0.36, Math.sin(a) * 0.05 * (1 - hx), j)], s: [lerp(0.05, 0.085, j) * (1 - hx * (i ? 1 : 0)), 0], tint: tints[i] }); }
      set(0, { p: [0, 0], s: [lerp(0.085, 0.3, gr) * (1 + 0.03 * pulse), 0], ta: 0, tb: 2, m: hx, rad: 0.03, rot: S(29, 32) * 1.047 * E.io3(S(29, 32)), tint: mixv(SIL, ICE, hx) });
      if (hx <= 0) set(0, { p: [lerp(-0.16, Math.cos(b * 0.5) * 0.05, j), lerp(-0.36, Math.sin(b * 0.5) * 0.05, j)], s: [lerp(0.05, 0.085, j), 0], tint: SIL });
      k = lerp(0.1, 0.22, j); energy = 0.7 + 0.3 * S(28, 32); frost = 0.35;
    } else if (b < 40) {                            // mesures 9–10 : la basse entre — l'hexagone devient l'application
      const m = E.out5(S(32, 34));
      set(6, { p: [lerp(0, 0.4, m), 0], s: [lerp(0.27, 0.2, m), lerp(0.27, 0.432, m)], ta: 2, tb: 1, m: smooth(S(32, 33)), rad: lerp(0.03, 0.045, m), tint: ICE, c: [0, 0.008 + 0.03 * smooth(S(34, 40)), PWIN, smooth(S(32.6, 34))] });
      tiltY = lerp(0.55, -0.2, m) + 0.05 * Math.sin(b * 0.4); tiltX = 0.06; energy = 1; k = 0.06; ripC = [0.4, 0]; zoom = 1 + 0.03 * S(32, 40);
    } else if (b < 56) {                            // mesures 11–14 : les affiches, puis le classement — un grand écran de verre
      const m = E.out5(S(40, 41.8)), sw = b >= 48 ? 1 : 0;
      set(6, { p: [lerp(0.4, 0.41, m), 0], s: [lerp(0.2, 0.44, m), lerp(0.432, 0.275, m)], ta: 1, rad: 0.04, tint: ICE,
        c: sw ? [2, 0.33 * E.io3(S(48.3, 52)), 0.5, smooth(S(48.15, 49))] : [1, 0, 1, smooth(S(40.5, 41.6))] });
      tiltY = -0.22 + 0.07 * Math.sin(b * 0.35); tiltX = 0.05 + 0.03 * Math.sin(b * 0.27); energy = 1; k = 0.06; ripC = [0.41, 0]; zoom = 1 + 0.02 * S(40, 56);
    } else if (b < 64) {                            // mesures 15–16 : l'écran se divise en trois téléphones
      const m = E.out5(S(56, 58)); const tints = [SIL, BLU, LIM];
      for (let i = 0; i < 3; i++) set(i === 1 ? 6 : i, { p: [lerp(0.41, 0.4, m) + (i - 1) * 0.27 * m, (i === 1 ? 0.03 : -0.03) * m], s: [lerp(i === 1 ? 0.44 : 0.1, 0.125, m), lerp(i === 1 ? 0.275 : 0.1, 0.27, m)], ta: 1, rad: 0.035, tint: tints[i], c: [3 + i, 0.02 + 0.05 * smooth(S(58, 64)), PWIN, smooth(S(56.5, 58))] });
      tiltY = -0.18 + 0.06 * Math.sin(b * 0.35); tiltX = 0.07; energy = 1; k = lerp(0.2, 0.05, m); ripC = [0.4, 0];
    } else {                                        // mesures 17–18 : tout se fond en un prix de verre, puis le verre envahit l'écran
      const m = E.io3(S(64, 65.6)), a = E.back(S(64.6, 66));
      for (let i = 0; i < 3; i++) set(i, { p: [lerp(0.4 + (i - 1) * 0.27, 0, m), 0.02], s: [lerp(0.125, 0, m), lerp(0.27, 0, m)], ta: 1, rad: 0.035, tint: [SIL, BLU, LIM][i] });
      set(6, { p: [0, 0.02], s: [0.2 * seg(b, 64.3, 65.4) * (1 - seg(b, 65.4, 66.4)), 0], tint: LIM });
      set(7, { p: [0.04, 0.02], s: [0.7 * a * (1 + 0.012 * pulse), 0.175 * a], ta: 6, tint: LIM, fill: 0.9 });
      flood = Math.pow(S(71, 72), 3) * 1.7; k = 0.1; energy = 1; ripC = [0, 0.02]; tiltY = 0.06 * Math.sin(b * 0.35); frost = 0.5 + 0.3 * S(70.6, 72);
    }
    U.uK.value = k; U.uTime.value = t; U.uRip.value = b >= 8 ? pulse * 0.55 + big * 1.6 : pulse * 0.3; U.uRipPh.value = fb * 16 + big * 4; U.uRipC.value.set(...ripC);
    U.uTiltX.value = tiltX; U.uTiltY.value = tiltY; U.uZoom.value = zoom; U.uFrost.value = frost; U.uFlood.value = flood; U.uRefr.value = 0.11 + 0.04 * big;
    bgMat.uniforms.uT.value = t; bgMat.uniforms.uEnergy.value = energy; bgMat.uniforms.uPulse.value = pulse * (b >= 32 ? 1 : 0.4) + big * 0.6; bgMat.uniforms.uAccent.value.set(...accent);
    r.setRenderTarget(bgRT); r.render(bgScene, ocam); r.setRenderTarget(null);
    st.use(gScene, ocam); fx.uFlash.value = hit(32) * 0.25 + Math.pow(S(71.3, 72), 4) * 1.0;
  }

  // titres : fixes, simple fondu, ni tiret ni point final
  function title(ctx, b, a, c, l1, l2, sub, size = 80) {
    if (b < a || b > c) return; const al = smooth(seg(b, a + 0.3, a + 1.4)) * (1 - smooth(seg(b, c - 1.0, c - 0.1))); const X = 150, y = l2 ? 486 : 540;
    txt(ctx, l1, X, y, { size, weight: 800, stretch: 125, track: -1, alpha: al, color: '#f4f6fb' });
    if (l2) txt(ctx, l2, X, y + size * 1.1, { size, weight: 800, stretch: 125, track: -1, alpha: al, color: '#f4f6fb' });
    if (sub) txt(ctx, sub, X + 3, y + (l2 ? size * 1.1 : 0) + 70, { size: 29, weight: 500, stretch: 100, family: 'Inter', color: '#aebbd4', alpha: al });
  }
  function text(t, ctx) {
    const b = (t - T0) / P;
    if (b >= END) return end.text(t - B(END), ctx);
    title(ctx, b, 32, 40, 'ENFIN', 'RÉUNIES', 'Tout le football français dans une seule application');
    title(ctx, b, 40, 48, 'TOUTES', 'LES AFFICHES', 'Chaque rencontre, sa propre page');
    title(ctx, b, 48, 56, 'CHAQUE', 'JOURNÉE', 'Classements et résultats des trois championnats');
    title(ctx, b, 56, 64, 'TROIS', 'CHAMPIONNATS', 'Chacun sa page, tous dans votre poche', 66);
    if (b >= 64) { const al = smooth(seg(b, 65.4, 66.6)) * (1 - smooth(seg(b, 70.2, 71)));
      txt(ctx, 'LES TROIS CHAMPIONNATS INCLUS', W / 2 + 40, 290, { size: 24, weight: 700, stretch: 112, track: 8, align: 'center', color: '#dbe4f5', alpha: al });
      txt(ctx, 'DÈS', W / 2 - 470, 478, { size: 40, weight: 700, stretch: 125, track: 2, align: 'right', color: '#dbe4f5', alpha: al });
      txt(ctx, 'PAR MOIS*', W / 2 + 40, 770, { size: 34, weight: 700, stretch: 125, track: 6, align: 'center', color: '#dbe4f5', alpha: al });
      txt(ctx, '*Offre étudiante, sur justificatif. Offre standard : 19,99 €/mois avec engagement de 12 mois. Voir conditions sur Hexagoal TV.', W / 2, 1012, { size: 19, weight: 500, stretch: 100, family: 'Inter', align: 'center', color: '#8793ad', alpha: al }); }
  }
  return { update, text, blur: () => 1, duration: DURATION };
}
