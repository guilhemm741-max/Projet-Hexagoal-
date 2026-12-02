// FILM C — « UNE SEULE DESTINATION » (vertical 9:16, 56 temps à 134 BPM ≈ 25,2 s, 25 i/s) — index.html?film=C&v=1
// Motion design produit : l'interface réelle du site sort des écrans en relief, typographie mot à mot, aplats de couleur, logo final.
// Un seul tempo : tout est écrit en temps (b) sur la grille de « Run Boy Run » (temps 80 à 136 du morceau).
import * as THREE from 'three';
import { W, H, RES, E, seg, clamp, lerp, smooth, txt, measure, loadTex, studioEnv } from './common.js';
import { makePhone, makeLaptop } from './filmB.js';

export const BPM = 134, T0 = 0.08, BEATS = 56;
const P = 60 / BPM; const B = (b) => T0 + b * P;
export const DURATION = Math.round(B(BEATS) * 25) / 25;
const LG = ['#eef2fa', '#4d93ff', '#c8f53a'];

const BG_FRAG = `precision highp float; varying vec2 vUv; uniform float uT,uW1,uW2,uPulse,uAsp;
float hexd(vec2 p){ p=abs(p); return max(p.x*.866+p.y*.5,p.y); }
float hexgrid(vec2 p){ vec2 s=vec2(1.,1.732); vec2 a=mod(p,s)-s*.5; vec2 b=mod(p-s*.5,s)-s*.5; vec2 g=dot(a,a)<dot(b,b)?a:b; return hexd(g.yx); }
void main(){ vec2 p=(vUv-.5)*vec2(uAsp,1.)*2.;                       // p.y ∈ [-1,1]
  // studio nuit : halo derrière le sujet, nid d'abeilles à peine visible
  float r=length((p-vec2(0.,-.15))*vec2(1.,.75));
  vec3 c=mix(vec3(.006,.014,.045),vec3(.0012,.0025,.008),smoothstep(0.,1.15,r));
  c+=vec3(.006,.022,.085)*exp(-r*r*3.2)*(.6+uPulse*.5);
  float h=hexgrid(p*5.+vec2(0.,uT*.05)); c+=vec3(.02,.06,.2)*smoothstep(.47,.5,h)*.2*exp(-r*1.3);
  // aplat bleu électrique : un disque balaie l'écran, bordé d'un arc vert
  vec2 c1=vec2(1.5,-1.3), c2=vec2(-1.5,1.3); float R1=uW1*3.6, R2=uW2*3.6; float d1=length(p-c1)-R1, d2=length(p-c2)-R2;
  float m=smoothstep(.004,-.004,d1)*smoothstep(-.004,.004,d2);
  vec3 blue=mix(vec3(.012,.07,.5),vec3(.035,.16,.78),smoothstep(-1.,1.,p.y+p.x*.3)); blue+=vec3(.1,.2,.3)*smoothstep(.47,.5,h)*.25;
  c=mix(c,blue,m);
  float arc=(uW1>0.&&uW1<1.?exp(-pow(d1/.02,2.)):0.)+(uW2>0.&&uW2<1.?exp(-pow(d2/.02,2.)):0.);
  c+=vec3(.72,1.,.18)*arc*1.4;
  gl_FragColor=vec4(c,1.); }`;

const CARD_VS = `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`;
const CARD_FS = `precision highp float; varying vec2 vUv; uniform sampler2D uMap; uniform vec4 uRect; uniform vec3 uEdge; uniform float uA,uAspect,uRad,uSweep,uGain;
  void main(){ vec2 uv=vec2(mix(uRect.x,uRect.z,vUv.x),1.-mix(uRect.y,uRect.w,1.-vUv.y)); vec3 c=texture2D(uMap,uv).rgb*uGain+vec3(.004,.01,.03);
    vec2 p=(vUv-.5)*vec2(uAspect,1.); vec2 q=vec2(uAspect,1.)*.5-uRad; float d=length(max(abs(p)-q,0.))-uRad;
    c+=uEdge*smoothstep(.014,0.,abs(d+.008))*1.5; c+=vec3(.5,.7,1.)*pow(max(0.,1.-abs(vUv.x*.8+vUv.y*.4-uSweep)),10.)*.12;
    gl_FragColor=vec4(c,smoothstep(.004,-.004,d)*uA); }`;
const SHADOW_FS = `precision highp float; varying vec2 vUv; uniform float uA,uAspect; void main(){ vec2 p=(vUv-.5)*vec2(uAspect,1.)*2.; vec2 q=vec2(uAspect,1.)*.72; float d=length(max(abs(p)-q,0.)); gl_FragColor=vec4(0.,0.,.01,exp(-d*d*14.)*.6*uA); }`;

function hexShape(R) { const s = new THREE.Shape(); for (let i = 0; i < 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; (i ? s.lineTo : s.moveTo).call(s, Math.cos(a) * R, Math.sin(a) * R); } s.closePath(); return s; }
function rr(w, h, r) { const s = new THREE.Shape(); const x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s; }

export async function build(stage) {
  const r = stage.renderer;
  const names = ['mob_home', 'desk_home', 'desk_matchs', 'desk_l1', 'mob_l1', 'mob_l2', 'mob_l3'];
  const SZ = [[1170, 7200], [2880, 1800], [2880, 1800], [2880, 3600], [1170, 7200], [1170, 7200], [1170, 7200]];
  const ui = await Promise.all(names.map((n) => loadTex(`${RES}ui/${n}.png`)));
  const lgTex = await Promise.all([1, 2, 3].map((i) => loadTex(`${RES}logos_ligues/sombre_ligue${i}.png`)));
  const loadImg = (u) => new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = u; });
  const logo = await loadImg(`${RES}logo/logo-hexagoal-tv_4x.png`);
  const bassData = await (await fetch('./data/film_C_basses.json')).json();
  const bass = (t) => { const x = t * bassData.rate, i = Math.floor(x); if (i < 0) return 0; const e = bassData.env; if (i >= e.length - 1) return 0; return lerp(e[i], e[i + 1], x - i); };

  const scene = new THREE.Scene(); scene.environment = studioEnv(r); const cam = new THREE.PerspectiveCamera(32, W / H, 0.1, 200);
  const key = new THREE.DirectionalLight(0xffffff, 1.6); key.position.set(-3, 6, 7); const rimB = new THREE.PointLight(0x3d8bff, 70, 0, 2); rimB.position.set(-4, 2, -2); const rimG = new THREE.PointLight(0xc8f53a, 16, 0, 2); rimG.position.set(4, -2, 1); scene.add(key, rimB, rimG);
  const bgMat = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { uT: { value: 0 }, uW1: { value: 0 }, uW2: { value: 0 }, uPulse: { value: 0 }, uAsp: { value: W / H } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,1.,1.); }`, fragmentShader: BG_FRAG });
  const bg = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgMat); bg.frustumCulled = false; bg.renderOrder = -10; scene.add(bg);

  const PWIN = (1170 / ((0.72 - 0.05) / (1.5 - 0.05))) / 7200;
  const laptop = makeLaptop(ui[1], 1), phone = makePhone(ui[0], PWIN); scene.add(laptop, phone);
  const NC = 6; const cards = Array.from({ length: NC }, () => { const g = new THREE.Group();
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 1.5), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, vertexShader: CARD_VS, fragmentShader: SHADOW_FS, uniforms: { uA: { value: 1 }, uAspect: { value: 1 } } })); sh.position.set(0.03, -0.06, -0.12); sh.renderOrder = 2;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, vertexShader: CARD_VS, fragmentShader: CARD_FS,
      uniforms: { uMap: { value: ui[0] }, uRect: { value: new THREE.Vector4(0, 0, 1, 1) }, uEdge: { value: new THREE.Color(0.2, 0.55, 1.6) }, uA: { value: 0 }, uAspect: { value: 1 }, uRad: { value: 0.08 }, uSweep: { value: -1 }, uGain: { value: 1.3 } } })); m.renderOrder = 3;
    g.add(sh, m); g.userData = { m, sh }; scene.add(g); return g; });
  function putCard(i, o) { const g = cards[i]; g.visible = !!o && o.a > 0.004 && o.w > 0.01; if (!g.visible) return; const u = g.userData.m.material.uniforms, R = o.rect, Z = SZ[o.tex], asp = (R[2] - R[0]) / (R[3] - R[1]);
    u.uMap.value = ui[o.tex]; u.uRect.value.set(R[0] / Z[0], R[1] / Z[1], R[2] / Z[0], R[3] / Z[1]); u.uA.value = o.a; u.uAspect.value = asp; u.uRad.value = o.rad ?? 0.07; u.uSweep.value = o.sweep ?? -1; u.uEdge.value.set(o.edge ?? 0x3d8bff).multiplyScalar(1.6);
    g.userData.sh.material.uniforms.uA.value = o.a; g.userData.sh.material.uniforms.uAspect.value = asp;
    g.position.set(o.p[0], o.p[1], o.p[2]); g.rotation.set(o.r?.[0] ?? 0, o.r?.[1] ?? 0, o.r?.[2] ?? 0); g.scale.set(o.w, o.w / asp, 1); }
  // hexagone de métal : le motif de la marque, objet héros des transitions
  const hexMat = new THREE.MeshPhysicalMaterial({ color: 0xdfe6f2, metalness: 1, roughness: 0.22, envMapIntensity: 1.15, clearcoat: 1, clearcoatRoughness: 0.15 });
  const ringS = hexShape(1); ringS.holes.push(new THREE.Path(hexShape(0.66).getPoints()));
  const ring = new THREE.Mesh(new THREE.ExtrudeGeometry(ringS, { depth: 0.16, bevelEnabled: true, bevelThickness: 0.05, bevelSize: 0.05, bevelSegments: 5 }), hexMat); ring.geometry.center(); scene.add(ring);
  const core = new THREE.Mesh(new THREE.ExtrudeGeometry(hexShape(0.5), { depth: 0.1, bevelEnabled: true, bevelThickness: 0.04, bevelSize: 0.04, bevelSegments: 4 }), new THREE.MeshPhysicalMaterial({ color: 0x0c3fbf, metalness: 0.6, roughness: 0.2, envMapIntensity: 1.8, emissive: 0x1d5cff, emissiveIntensity: 0.5, clearcoat: 1 })); core.geometry.center(); ring.add(core);
  // tuiles des trois championnats : verre sombre biseauté, logo officiel en façade
  const tiles = [0, 1, 2].map((i) => { const g = new THREE.Group(); const asp = lgTex[i].image.width / lgTex[i].image.height; const tw = 1.32, th = 1.32;
    const body = new THREE.Mesh(new THREE.ExtrudeGeometry(rr(tw, th, 0.2), { depth: 0.1, bevelEnabled: true, bevelThickness: 0.035, bevelSize: 0.035, bevelSegments: 5, curveSegments: 20 }),
      new THREE.MeshPhysicalMaterial({ color: [0x10151f, 0x071a44, 0x0d1a12][i], metalness: 0.7, roughness: 0.22, envMapIntensity: 1.9, clearcoat: 1, clearcoatRoughness: 0.08 })); body.geometry.center(); g.add(body);
    const lh = 0.92, l = new THREE.Mesh(new THREE.PlaneGeometry(lh * asp, lh), new THREE.MeshBasicMaterial({ map: lgTex[i], transparent: true, depthWrite: false })); l.position.z = 0.09; l.renderOrder = 4; g.add(l);
    const l2 = l.clone(); l2.rotation.y = Math.PI; l2.position.z = -0.09; g.add(l2); scene.add(g); return g; });
  const HID = (o) => { o.visible = false; };
  const pose = (o, p, rt, s) => { o.visible = s > 0.003; if (!o.visible) return; o.position.set(p[0], p[1], p[2]); o.rotation.set(rt[0], rt[1], rt[2]); o.scale.setScalar(s); };

  // recadrages de l'interface réelle (pixels de la capture)
  const CR = { l1: [4, [0, 300, 1170, 1420]], l2: [5, [0, 300, 1170, 1420]], l3: [6, [0, 300, 1170, 1420]],
    aff: [2, [1010, 1090, 2060, 1790]], cla: [3, [200, 1900, 1700, 3200]], res: [3, [1742, 1850, 2680, 3130]], pro: [3, [200, 1180, 1400, 1640]], hero: [1, [200, 250, 1900, 1150]] };

  function update(t, st) {
    const fx = st.fx; const b = (t - T0) / P; const S = (a, c) => seg(b, a, c); const fb = b - Math.floor(b); const pulse = b >= 0 && b < 48 ? Math.exp(-fb * 4.5) : 0; const bs = bass(t);
    const hit = (x, k = 5) => (b >= x ? Math.exp(-(b - x) * k) : 0);
    fx.uFade.value = seg(t, 0, 0.12) * (1 - seg(t, DURATION - 0.5, DURATION - 0.05)); fx.uExposure.value = 1; fx.uVig.value = 0.55; fx.uGrain.value = 0.012; fx.uCA.value = 0.003;
    fx.uFlash.value = hit(0, 4) * 0.5 + hit(12) * 0.25 + hit(16) * 0.3 + hit(32) * 0.3 + hit(40) * 0.25 + hit(48, 3) * 0.9;
    st.bloom.strength = 0.14 + 0.06 * bs; st.bloom.radius = 0.6; st.bloom.threshold = 1.0; st.use(scene, cam);
    const U = bgMat.uniforms; U.uT.value = t; U.uPulse.value = pulse * 0.5 + bs;
    // aplats bleus : 12→16 (« Tout le football français ») et 40→48 (le prix)
    const w1 = b < 26 ? E.io3(S(11.6, 12.6)) : E.io3(S(39.6, 40.6)), w2 = b < 26 ? E.io3(S(15.6, 16.6)) : E.io3(S(47.5, 48.3)); U.uW1.value = w1; U.uW2.value = w2;
    HID(laptop); HID(phone); HID(ring); tiles.forEach(HID); for (let i = 0; i < NC; i++) putCard(i, null);
    const kick = 1 + 0.03 * bs, fl = Math.sin(t * 1.3) * 0.03, sweep = ((t * 0.3) % 2.6) - 0.6;
    let cp = [0, 0, 10], cl = [0, 0, 0];
    const lu = laptop.userData, pu = phone.userData.u; pu.uGain.value = 1; pu.uSheen.value = sweep; lu.u.uGain.value = 1; lu.u.uSheen.value = sweep; lu.u.uScroll.value = 0;
    if (b < 8) {                                    // 1 · ACCROCHE : l'ordinateur jaillit du centre, les trois championnats sortent de l'écran, un par mesure
      const g = E.back(S(0, 1.3)), out = E.in3(S(7.2, 8.4));
      pose(laptop, [0.05, -2.45 + fl * 0.5 - out * 0.3, 0 - out * 6], [0.12, -0.32 + 0.24 * smooth(S(0, 8)), 0], 0.86 * g * kick * (1 - out)); lu.lid.rotation.x = lerp(1.2, -0.2, E.out5(S(0.2, 1.8)));
      const TG = [[-0.5, -0.45, 1.2], [0.52, -1.1, 1.8], [-0.3, -1.85, 2.4]], ED = [0xdfe6f2, 0x3d8bff, 0xc8f53a];
      for (let i = 0; i < 3; i++) { const c0 = 2 + i * 2, u = E.out5(seg(b, c0, c0 + 1.2)), a = smooth(seg(b, c0, c0 + 0.4)) * (1 - out);
        putCard(i, { tex: CR['l' + (i + 1)][0], rect: CR['l' + (i + 1)][1], p: [lerp(0.1, TG[i][0], u), lerp(-1.4, TG[i][1], u) + Math.sin(t * 1.1 + i * 2) * 0.02 + out * 0.4, lerp(-0.3, TG[i][2], u) - out * 5], r: [0, (i - 1) * -0.22 * u, (i - 1) * 0.03], w: lerp(0.3, 1.12, u) * kick, a, edge: ED[i], sweep: sweep + i * 0.4 }); }
      cp = [lerp(-0.5, 0.4, smooth(S(0, 8))), 0.3, lerp(11.5, 9.6, E.out3(S(0, 8)))]; cl = [0, -0.35, 0];
    } else if (b < 16) {                            // 2 · RÉUNIES : tout converge dans un seul téléphone, l'hexagone de métal tourne derrière ; aplat bleu au temps 12
      const g = E.back(S(8, 9.4));
      pose(phone, [0, -1.15 + fl, 0.6], [0.04, lerp(1.6, -0.22, E.out5(S(8, 10.2))) + 0.25 * smooth(S(12, 16)), 0.02], 1.6 * g * kick); pu.uScroll.value = 0.006 + 0.03 * smooth(S(9, 16));
      pose(ring, [0, -1.15, -1.4], [0.25 * Math.sin(b * 0.4), b * 0.5, b * 0.12], 1.7 * E.out5(S(8.3, 10)) * (1 + 0.04 * bs));
      for (let i = 0; i < 3; i++) { const a0 = i * 2.094 + 0.6, u = E.in3(seg(b, 8 + i * 0.5, 9.6 + i * 0.5)), rad = lerp(2.4, 0, u);
        putCard(i, { tex: CR['l' + (i + 1)][0], rect: CR['l' + (i + 1)][1], p: [Math.cos(a0 + u * 3) * rad * 0.55, -1.15 + Math.sin(a0 + u * 3) * rad, 1.6 - u], r: [0, 0, u * 1.5], w: 1.1 * (1 - u), a: 1 - u * u, edge: [0xdfe6f2, 0x3d8bff, 0xc8f53a][i] }); }
      cp = [lerp(0.3, -0.25, smooth(S(8, 16))), 0.2, lerp(9.2, 10.2, E.io3(S(11.5, 13)))]; cl = [0, -0.2, 0];
    } else if (b < 32) {                            // 3 · LE PRODUIT : quatre cartes du site défilent en relief, une par mesure, avec leur détail au premier plan
      const K = ['aff', 'cla', 'res', 'pro'], WD = [2.65, 2.2, 1.95, 2.75];
      for (let k = 0; k < 4; k++) { const lb = b - 16 - k * 4; if (lb < -1 || lb > 5) continue; const u = E.out5(seg(lb, -0.15, 1.3)), o = E.in3(seg(lb, 3.55, 4.5)); const x = lerp(4.4, 0, u) - o * 4.4;
        putCard(k % 2 * 2, { tex: CR[K[k]][0], rect: CR[K[k]][1], p: [x, -0.55 + fl, 0], r: [0.02, lerp(-0.95, -0.14, u) + lerp(0, 0.3, smooth(seg(lb, 1, 4))) + o * 0.9, 0], w: WD[k] * kick, a: 1, rad: 0.05, sweep: sweep + k });
        // détail : la même interface, plus près, qui passe devant en parallaxe
        const d = E.out5(seg(lb, 0.9, 2.2)), R0 = CR[K[k]][1], hh = (R0[3] - R0[1]) * 0.26, yy = R0[1] + (R0[3] - R0[1]) * (0.2 + 0.1 * k);
        putCard(k % 2 * 2 + 1, { tex: CR[K[k]][0], rect: [R0[0] + (R0[2] - R0[0]) * 0.08, yy, R0[2] - (R0[2] - R0[0]) * 0.08, yy + hh], p: [x + lerp(1.6, 0.42, d), -1.95 + fl * 1.6, 1.7], r: [0, -0.3 + o * 0.6, -0.02], w: 2.25 * lerp(0.6, 1, d), a: smooth(seg(lb, 0.9, 1.4)) * (1 - o), rad: 0.12, edge: k % 2 ? 0xc8f53a : 0x3d8bff, sweep: sweep + 1 }); }
      cp = [0.35 * Math.sin((b - 16) * 0.39), 0.15, lerp(10.4, 9.7, S(16, 32))]; cl = [0, -0.35, 0];
    } else if (b < 40) {                            // 4 · TROIS CHAMPIONNATS : trois tuiles de verre arrivent du fond, une par temps, puis pivotent ensemble
      const o = E.in3(S(39.2, 40.2));
      for (let i = 0; i < 3; i++) { const u = E.expo(seg(b, 32 + i, 33.6 + i)), flip = E.io3(S(36, 37.6)) * Math.PI * 2;
        pose(tiles[i], [(i - 1) * 0.08, 0.3 - i * 1.3 + fl * (1 + i * 0.3), lerp(-30, 0, u) + o * 9], [0.0, lerp(1.2, -0.28 + i * 0.28, u) + flip + Math.sin(t * 0.9 + i) * 0.05, 0], 0.9 * kick * (1 - o)); }
      cp = [lerp(-0.7, 0.7, smooth(S(32, 40))), 0.2, lerp(10.6, 9.8, E.out3(S(32, 40)))]; cl = [0, -0.65, 0];
    } else if (b < 48) {                            // 5 · LE PRIX : aplat bleu, le téléphone revient sur la page d'accueil ; tout s'effondre vers le centre avant le logo
      const g = E.back(S(40, 41.4)), o = E.in5(S(46.6, 48));
      pose(phone, [0, -1.35 + fl - o * 0.2, 0.4 - o * 8], [0.1, -0.3 + 0.5 * smooth(S(40, 48)) + o * 3, 0.03], 1.62 * g * kick * (1 - o)); pu.uScroll.value = 0.012;
      pose(ring, [0, -1.35, -1.6], [0.3, b * 0.5, b * 0.15], 1.55 * E.out5(S(40.2, 42)) * (1 - o));
      cp = [lerp(0.3, -0.2, smooth(S(40, 48))), 0.2, 10]; cl = [0, -0.1, 0];
    } else {                                        // 6 · LOGO : l'hexagone se pose derrière la marque, lumière calme
      pose(ring, [0, 2.05, -1.0], [0.18 * Math.sin(t * 0.5), (b - 48) * 0.22, 0], 0.62 * E.back(S(48, 49.6)));
      cp = [0, 0, lerp(10.4, 10, E.out3(S(48, 56)))];
    }
    cam.position.set(cp[0], cp[1], cp[2] - 0.08 * bs); cam.lookAt(cl[0], cl[1], cl[2]);
    rimB.intensity = 40 + 30 * bs; rimG.intensity = 6 + 8 * bs;
  }

  // ── typographie : chaque mot monte derrière un cache sur son temps, les lignes sortent ensemble ──
  const HEAD = { weight: 800, stretch: 125, track: -1 };
  function line(ctx, b, words, y, size, b0, step, bOut, o = {}) {
    const WS = words.map((w) => (Array.isArray(w) ? w : [w, null])); const full = WS.map((w) => w[0]).join(' '); let sz = size; const mw = measure(ctx, full, { ...HEAD, size: sz }); if (mw > 960) sz *= 960 / mw;
    const tw = measure(ctx, full, { ...HEAD, size: sz }), sp = measure(ctx, ' ', { ...HEAD, size: sz }); let x = (W - tw) / 2; const out = seg(b, bOut - 0.55, bOut - 0.05);
    ctx.save(); if (o.shadow !== false) { ctx.shadowColor = 'rgba(0,4,16,0.55)'; ctx.shadowBlur = 26; }
    WS.forEach((w, i) => { const s = w[0], col = w[1] ?? o.color ?? '#f4f6fb'; const rv = seg(b, b0 + i * step, b0 + i * step + 0.7);
      txt(ctx, s, x, y, { ...HEAD, size: sz, color: col, reveal: rv, out }); x += measure(ctx, s, { ...HEAD, size: sz }) + sp; });
    ctx.restore(); }
  const small = (ctx, s, y, al, o = {}) => txt(ctx, s, W / 2, y, { size: 30, weight: 600, stretch: 100, family: 'Inter', align: 'center', color: '#c3cee2', alpha: al, ...o });
  function text(t, ctx) {
    const b = (t - T0) / P; const S = (a, c) => seg(b, a, c); const fade = (a, c) => smooth(S(a, a + 0.6)) * (1 - smooth(S(c - 0.6, c - 0.1)));
    if (b < 8.2) { small(ctx, 'LE FOOTBALL FRANÇAIS', 250, fade(0, 8), { track: 8, size: 28 });
      line(ctx, b, ['LIGUE 1'], 372, 100, 2, 0, 8, { color: LG[0] }); line(ctx, b, ['LIGUE 2'], 484, 100, 4, 0, 8, { color: LG[1] }); line(ctx, b, ['LIGUE 3'], 596, 100, 6, 0, 8, { color: LG[2] }); }
    if (b >= 8 && b < 12.2) { line(ctx, b, ['ENFIN'], 400, 150, 8, 0, 12); line(ctx, b, ['RÉUNIES'], 560, 150, 10, 0, 12); }
    if (b >= 12 && b < 16.2) { line(ctx, b, ['TOUT', 'LE'], 330, 118, 12, 0.5, 16); line(ctx, b, ['FOOTBALL'], 460, 118, 13, 0.5, 16); line(ctx, b, ['FRANÇAIS'], 590, 118, 13.5, 0.5, 16);
      small(ctx, 'Une seule destination', 668, fade(14, 16), { size: 40, color: '#f4f6fb', weight: 700 }); }
    const LB = [['LES', 'AFFICHES'], ['LES', 'CLASSEMENTS'], ['LES', 'RÉSULTATS'], ['CHAQUE', 'JOURNÉE']], SB = ['Chaque rencontre, sa propre page', 'Ligue 1, Ligue 2 et Ligue 3', 'Journée après journée', 'Les prochains matchs, leur stade, leur heure'];
    for (let k = 0; k < 4; k++) { const a = 16 + k * 4, c = a + 4; if (b < a - 0.1 || b > c + 0.2) continue;
      line(ctx, b, [LB[k][0]], 330, 92, a, 0, c); line(ctx, b, [LB[k][1]], 450, 118, a + 0.5, 0, c); small(ctx, SB[k], 524, fade(a + 1, c), { size: 32 });
      txt(ctx, `0${k + 1}`, W / 2 - 16, 232, { size: 26, weight: 700, stretch: 112, track: 6, align: 'right', color: '#c8f53a', alpha: fade(a, c) }); txt(ctx, '/ 04', W / 2 - 2, 232, { size: 26, weight: 600, stretch: 112, track: 6, color: '#8793ad', alpha: fade(a, c) }); }
    if (b >= 32 && b < 40.2) { line(ctx, b, ['TROIS'], 250, 96, 32, 0, 40); line(ctx, b, ['CHAMPIONNATS'], 356, 96, 33, 0, 40); line(ctx, b, ['UNE', 'SEULE', 'APPLICATION'], 1790, 64, 36, 0.5, 40, { color: '#c8f53a' }); }
    if (b >= 40 && b < 48.2) { const al = fade(40, 47.4); small(ctx, 'LES TROIS CHAMPIONNATS INCLUS', 250, al, { track: 6, size: 27, color: '#eaf0ff' });
      txt(ctx, 'DÈS', W / 2, 340, { size: 52, weight: 800, stretch: 125, track: 4, align: 'center', color: '#eaf0ff', reveal: S(40.5, 41.2), out: S(46.8, 47.4) });
      line(ctx, b, ['12,99 €'], 560, 215, 41, 0, 47.6, { color: '#ffffff' }); small(ctx, 'PAR MOIS*', 640, fade(42, 47.4), { track: 8, size: 34, color: '#eaf0ff', weight: 700 });
      small(ctx, '*Offre étudiante, sur justificatif. Offre standard : 19,99 €/mois', 1806, al, { size: 21, color: '#d5def0', weight: 500 }); small(ctx, 'avec engagement de 12 mois. Voir conditions sur Hexagoal TV.', 1836, al, { size: 21, color: '#d5def0', weight: 500 }); }
    if (b >= 48) { const a0 = smooth(S(48.1, 49.2)); const lw = 840 * lerp(1.05, 1, E.out5(S(48, 50))), lh = lw * logo.height / logo.width;
      ctx.save(); ctx.globalAlpha = a0; ctx.drawImage(logo, (W - lw) / 2, 900 - lh / 2, lw, lh); ctx.restore();
      line(ctx, b, ['Tout', 'le', 'football', 'français.'], 1095, 50, 49.5, 0.25, 99, { shadow: false }); line(ctx, b, ['Une', 'seule', ['destination.', '#6fa8ff']], 1160, 50, 50.5, 0.25, 99, { shadow: false });
      const ap = smooth(S(51.5, 52.6)); if (ap > 0) { const pw = 560, ph = 92, px = (W - pw) / 2, py = 1290; ctx.save(); ctx.globalAlpha = ap; ctx.fillStyle = '#c8f53a'; ctx.beginPath(); ctx.roundRect(px, py, pw, ph, 46); ctx.fill(); ctx.restore();
        txt(ctx, 'TÉLÉCHARGER L’APPLICATION', W / 2, py + 58, { size: 27, weight: 800, stretch: 112, track: 2, align: 'center', color: '#06101f', alpha: ap }); }
      small(ctx, 'hexagoal-tv.pages.dev', 1450, smooth(S(52.5, 53.6)), { size: 32, color: '#dbe4f5' });
      small(ctx, 'Ligue 1  ·  Ligue 2  ·  Ligue 3', 1730, smooth(S(53, 54)), { size: 26, color: '#8793ad', track: 3 }); }
  }
  const blur = (t) => { const b = (t - T0) / P; if (b >= 48) return 1; const f = b % 4; return (b < 8 && f < 1.2) || (b >= 7.2 && b < 9.6) || (b >= 16 && b < 32 && (f < 1.3 || f > 3.5)) || (b >= 32 && b < 35.6) || (b >= 36 && b < 37.6) || b > 46.6 ? 6 : 1; };
  return { update, text, blur, duration: DURATION };
}
