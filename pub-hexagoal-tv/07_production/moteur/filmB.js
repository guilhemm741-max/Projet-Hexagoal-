// FILM B — « UNE SEULE DESTINATION » (film produit, 30 s, 25 i/s)
// Remplace le film de démonstration MotionLab : même interface réelle, mais mise en scène comme un objet.
import * as THREE from 'three';
import { W, H, RES, E, seg, clamp, lerp, smooth, rng, txt, measure, io, loadTex, makeSprites, studioEnv, LEAGUE_RGB, LEAGUE_CSS } from './common.js';
import { buildEndcard } from './endcard.js';

export const DURATION = 30;
export const CUE = { blips: [0.5, 1.0, 1.5], merge: 2.2, flash: 3.0, c1: 7, c2: 11, c3: 15, price: 19, impact: 22.5 };
const LEGAL = '*12,99 €/mois : offre étudiante, sur justificatif. Offre avec engagement de 12 mois : 19,99 €/mois. Voir conditions sur Hexagoal TV.';

function rrShape(w, h, r) {
  const s = new THREE.Shape(); const x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s;
}
const SCREEN_FRAG = `precision highp float; uniform sampler2D uMap,uMap2; uniform float uMix,uScroll,uScroll2,uWin,uWin2,uGain,uAspect,uRad,uSheen; varying vec2 vUv;
  void main(){ vec3 a=texture2D(uMap,vec2(vUv.x,1.-(uScroll+(1.-vUv.y)*uWin))).rgb; vec3 b=texture2D(uMap2,vec2(vUv.x,1.-(uScroll2+(1.-vUv.y)*uWin2))).rgb;
    vec3 c=min(mix(a,b,uMix),vec3(.9));
    vec2 p=(vUv-.5)*vec2(uAspect,1.); vec2 q=vec2(uAspect,1.)*.5-uRad; float d=length(max(abs(p)-q,0.))-uRad;
    c+=vec3(.5,.7,1.)*pow(max(0.,1.-abs(vUv.x*.8+vUv.y*.5-uSheen)),10.)*.07;
    c*=mix(.82,1.,smoothstep(0.,.25,vUv.y));
    gl_FragColor=vec4(c*uGain,smoothstep(.004,-.004,d)); }`;

function device(tex, w, h, rad, bezel, depth) {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.ExtrudeGeometry(rrShape(w, h, rad), { depth, bevelEnabled: true, bevelThickness: 0.012, bevelSize: 0.012, bevelSegments: 3, curveSegments: 20 }),
    new THREE.MeshStandardMaterial({ color: 0x3a4150, metalness: 1, roughness: 0.3, envMapIntensity: 2.2 }));
  body.position.z = -depth - 0.012; g.add(body);
  const face = new THREE.Mesh(new THREE.ShapeGeometry(rrShape(w - 0.01, h - 0.01, rad - 0.005), 20), new THREE.MeshBasicMaterial({ color: 0x020305 })); face.position.z = 0.001; g.add(face);
  const sw = w - bezel * 2, sh = h - bezel * 2;
  const mat = new THREE.ShaderMaterial({ uniforms: { uMap: { value: tex }, uMap2: { value: tex }, uMix: { value: 0 }, uScroll: { value: 0 }, uScroll2: { value: 0 }, uWin: { value: 1 }, uWin2: { value: 1 },
    uGain: { value: 1 }, uAspect: { value: sw / sh }, uRad: { value: Math.max(rad - bezel, 0.01) / sh }, uSheen: { value: -1 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`, fragmentShader: SCREEN_FRAG, transparent: true });
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(sw, sh), mat); scr.position.z = 0.003; g.add(scr);
  g.userData = { u: mat.uniforms, sw, sh, body };
  return g;
}
// piste de poses : chaque clé {t, d, p, r, s, g} = « à t, rejoindre cette pose en d secondes »
function pose(obj, keys, t, k) {
  let cur = keys[0];
  const out = { p: [...cur.p], r: [...cur.r], s: cur.s, g: cur.g ?? 1 };
  for (let i = 1; i < keys.length; i++) {
    const K = keys[i]; if (t < K.t) break;
    const u = (K.e || E.expo)(seg(t, K.t, K.t + K.d));
    for (let j = 0; j < 3; j++) { out.p[j] = lerp(out.p[j], K.p[j], u); out.r[j] = lerp(out.r[j], K.r[j], u); }
    out.s = lerp(out.s, K.s, u); out.g = lerp(out.g, K.g ?? 1, u);
  }
  const f = k * 1.7;
  obj.position.set(out.p[0], out.p[1] + Math.sin(t * 0.9 + f) * 0.018, out.p[2]);
  obj.rotation.set(out.r[0] + Math.sin(t * 0.7 + f) * 0.012, out.r[1] + Math.sin(t * 0.5 + f * 2) * 0.02, out.r[2]);
  obj.scale.setScalar(out.s); obj.userData.u.uGain.value = out.g; obj.visible = out.s > 0.01;
  obj.userData.u.uSheen.value = ((t * 0.22 + k * 0.3) % 2.6) - 0.6;
}

export async function build(stage) {
  const r = stage.renderer; const R = rng(1299);
  const ui = {}; for (const n of ['mob_home', 'mob_l1', 'mob_l2', 'mob_l3', 'desk_matchs', 'desk_l1']) ui[n] = await loadTex(`${RES}ui/${n}.png`);
  const end = await buildEndcard({ legal: LEGAL });
  const sc = new THREE.Scene(); const cam = new THREE.PerspectiveCamera(30, W / H, 0.1, 200);
  sc.environment = studioEnv(r);
  const key = new THREE.DirectionalLight(0xffffff, 1.2); key.position.set(-3, 5, 6); sc.add(key);

  // fond : nuit bleu, alvéoles discrètes
  const bg = new THREE.Mesh(new THREE.PlaneGeometry(40, 22), new THREE.ShaderMaterial({ uniforms: { uT: { value: 0 }, uC: { value: new THREE.Vector2(0.2, 0) }, uIn: { value: 0 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `precision highp float; uniform float uT,uIn; uniform vec2 uC; varying vec2 vUv;
      float hexd(vec2 p){ p=abs(p); return max(p.x*.866+p.y*.5,p.y); }
      float hexgrid(vec2 p){ vec2 s=vec2(1.,1.732); vec2 a=mod(p,s)-s*.5; vec2 b=mod(p-s*.5,s)-s*.5; vec2 g=dot(a,a)<dot(b,b)?a:b; return hexd(g.yx); }
      void main(){ vec2 p=(vUv-.5)*vec2(40.,22.)/11.; vec2 q=p-uC; float core=exp(-dot(q,q)*2.2);
        vec3 c=vec3(.002,.004,.011)+vec3(.007,.022,.075)*core*uIn; float h=hexgrid(p*7.+vec2(uT*.015,0.)); c+=vec3(.04,.08,.2)*smoothstep(.475,.5,h)*.12*core*uIn;
        gl_FragColor=vec4(c,1.); }`, depthWrite: false })); bg.position.z = -9; sc.add(bg);
  const dustI = []; for (let i = 0; i < 70; i++) dustI.push({ pos: [(R() - 0.5) * 9, (R() - 0.5) * 5, -3 + R() * 6.5], size: 0.008 + R() * R() * 0.06, seed: R(), col: [0.7, 0.85, 1] });
  const dust = makeSprites(dustI, 'bill', `void main(){ float h=hex((vUv-.5)*2.); float a=smoothstep(1.,.8,h); float tw=.5+.5*sin(uTime*(.7+vPar.z)+vPar.z*40.); gl_FragColor=vec4(vCol*a*.06*tw*uGain,1.); }`); sc.add(dust);

  // les trois lumières (une par championnat)
  const LP = [[-2.2, 0.76, 0], [0.33, 0.09, 0], [-1.19, -0.79, 0]];
  const lights = makeSprites(LP.map((p, i) => ({ pos: [0, 0, 0], col: LEAGUE_RGB[i], t0: CUE.blips[i], size: 1, seed: i })), 'bill',
    `void main(){ float r=length(vUv-.5)*2.; float a=ign(uTime-vPar.x)*uGain; vec2 p=(vUv-.5)*2.; float st=exp(-abs(p.y)*70.)*pow(max(1.-abs(p.x),0.),2.)*.5;
      gl_FragColor=vec4((vCol*.7+.3)*(smoothstep(.07,0.,r)*6.+pow(max(1.-r,0.),3.)*.35+st)*a,1.); }`);
  lights.material.uniforms.uSize.value = 2.6; sc.add(lights);
  const lpos = lights.geometry.attributes.iPos;

  // appareils
  const phone = () => device(ui.mob_home, 0.74, 1.56, 0.105, 0.028, 0.06);
  const pA = phone(); pA.userData.u.uWin.value = (1170 / (pA.userData.sw / pA.userData.sh)) / 7200;
  const scr = device(ui.desk_matchs, 2.96, 1.87, 0.06, 0.03, 0.045); scr.userData.u.uMap2.value = ui.desk_l1; scr.userData.u.uWin2.value = 0.5;
  const pL = ['mob_l1', 'mob_l2', 'mob_l3'].map((n) => { const p = phone(); p.userData.u.uMap.value = ui[n]; p.userData.u.uWin.value = pA.userData.u.uWin.value; return p; });
  sc.add(pA, scr, ...pL);

  // ───────── motion design v2 : cartes détachées de l'écran, appuis tactiles, pastilles ─────────
  const CARD_FRAG = `precision highp float; uniform sampler2D uMap; uniform vec4 uRect; uniform float uA,uGlow,uAspect; uniform vec3 uCol; varying vec2 vUv;
    void main(){ vec2 uv=vec2(mix(uRect.x,uRect.z,vUv.x), 1.-mix(uRect.w,uRect.y,vUv.y));
      vec3 c=min(texture2D(uMap,uv).rgb,vec3(.9))*1.1+vec3(.012,.02,.04);
      vec2 p=(vUv-.5)*vec2(uAspect,1.); float r=.16; vec2 q=vec2(uAspect,1.)*.5-r; float d=length(max(abs(p)-q,0.))-r;
      c+=uCol*smoothstep(.05,0.,abs(d+.02))*uGlow;
      gl_FragColor=vec4(c, smoothstep(.01,-.01,d)*uA); }`;
  const VS = `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`;
  function card(dev, tex, tw, th, rect, col) {      // rect = [x0,y0,x1,y1] en pixels de la capture
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: CARD_FRAG, transparent: true, depthTest: false,
      uniforms: { uMap: { value: tex }, uRect: { value: new THREE.Vector4(rect[0] / tw, rect[1] / th, rect[2] / tw, rect[3] / th) }, uA: { value: 0 }, uGlow: { value: 0 }, uAspect: { value: 1 }, uCol: { value: new THREE.Vector3(...col) } } }));
    m.renderOrder = 5; dev.add(m);
    return (a, scroll, win, lift = 0.26, dx = 0, dy = 0) => {
      const { sw, sh } = dev.userData; const w = (rect[2] - rect[0]) / tw * sw, h = (rect[3] - rect[1]) / th / win * sh;
      const cx = ((rect[0] + rect[2]) / 2 / tw - 0.5) * sw, cy = (0.5 - ((rect[1] + rect[3]) / 2 / th - scroll) / win) * sh;
      const e = E.out5(clamp(a)); const k = 1 + 0.14 * e;
      m.visible = a > 0; m.position.set(cx + dx * e, cy + dy * e, 0.006 + lift * e); m.scale.set(w * k, h * k, 1);
      m.material.uniforms.uAspect.value = w / h; m.material.uniforms.uA.value = clamp(a * 6); m.material.uniforms.uGlow.value = 0.9 * e + 1.6 * Math.exp(-Math.max(0, a - 0.05) * 9);
    };
  }
  function tap(dev) {                              // appui : point + onde
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({ vertexShader: VS, transparent: true, depthTest: false, blending: THREE.AdditiveBlending, uniforms: { uT: { value: -1 } },
      fragmentShader: `precision highp float; uniform float uT; varying vec2 vUv; void main(){ float r=length(vUv-.5)*2.; if(uT<0.) discard;
        float ring=exp(-pow((r-uT*1.6)/.05,2.))*exp(-uT*3.5); float dot=smoothstep(.16,.1,r)*exp(-uT*2.2)*smoothstep(0.,.06,uT);
        gl_FragColor=vec4(vec3(.85,.95,1.)*(ring*1.4+dot*1.1),1.); }` }));
    m.renderOrder = 6; dev.add(m);
    return (t, t0, px, py, tw, th, scroll, win, size = 0.34) => {
      const { sw, sh } = dev.userData; m.position.set((px / tw - 0.5) * sw, (0.5 - (py / th - scroll) / win) * sh, 0.012); m.scale.setScalar(size);
      m.material.uniforms.uT.value = t >= t0 && t < t0 + 1.4 ? t - t0 : -1; m.visible = t >= t0 && t < t0 + 1.4;
    };
  }
  function pill(label, css) {                      // pastille de championnat (texture dessinée)
    const c = document.createElement('canvas'); c.width = 520; c.height = 140; const x = c.getContext('2d');
    x.fillStyle = 'rgba(9,16,30,.94)'; x.beginPath(); x.roundRect(4, 4, 512, 132, 66); x.fill(); x.lineWidth = 3; x.strokeStyle = css; x.globalAlpha = 0.75; x.stroke(); x.globalAlpha = 1;
    x.fillStyle = css; x.beginPath(); x.arc(74, 70, 15, 0, 7); x.fill();
    txt(x, label, 112, 90, { size: 56, weight: 800, stretch: 125, track: 2, color: '#eef3ff' });
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.78, 0.21), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthTest: false, color: 0xe8e8e8 })); m.renderOrder = 7; m.visible = false; sc.add(m); return m;
  }
  const P_W = 1170, P_H = 7200, pWin = pA.userData.u.uWin.value;
  const cAffiche = card(pA, ui.mob_home, P_W, P_H, [37, 1909, 1132, 2377], [0.3, 0.55, 1]);
  const tapA = tap(pA);
  const rowsM = [[200, 1354, 2680, 1456], [200, 1456, 2680, 1558], [200, 1558, 2680, 1660]].map((r, i) => card(scr, ui.desk_matchs, 2880, 1800, r, LEAGUE_RGB[1]));
  const tapS = tap(scr);
  const rowsC = [[200, 2160, 1700, 2256], [200, 2254, 1700, 2350], [200, 2348, 1700, 2444]].map((r) => card(scr, ui.desk_l1, 2880, 3600, r, LEAGUE_RGB[2]));
  const pills = [pill('LIGUE 1', LEAGUE_CSS[0]), pill('LIGUE 2', LEAGUE_CSS[1]), pill('LIGUE 3', LEAGUE_CSS[2])];
  const PILL_A = [[0.62, 0.86, 0.9], [2.12, 0.42, 0.9], [0.7, -0.74, 0.8]];
  function pillPose(m, t, t0, t1, p, i) {
    const a = E.back(seg(t, t0, t0 + 0.45)) * (1 - E.in3(seg(t, t1 - 0.3, t1))); m.visible = a > 0.001;
    m.position.set(p[0] + Math.sin(t * 0.8 + i) * 0.03, p[1] + Math.sin(t * 1.1 + i * 2) * 0.03 + (1 - seg(t, t0, t0 + 0.45)) * -0.25, p[2]); m.scale.setScalar(Math.max(a, 0.0001)); m.rotation.set(0, -0.28, Math.sin(t * 0.6 + i) * 0.02);
  }
  const CAM = [[0, 0, 0, 6.0], [3, 0, 0, 6.15], [6.9, 0.16, 0.03, 5.6], [7.0, -0.1, 0, 6.2], [10.9, 0.22, -0.02, 5.55], [11.0, 0.05, 0.05, 5.95], [14.9, 0.2, -0.06, 5.45], [15.0, -0.4, 0.04, 6.1], [18.9, 0.3, 0, 5.7], [19.0, 0, 0, 6.1], [22.5, 0, 0.02, 5.75]];
  const glowI = [0, 1, 2].map((i) => ({ pos: [0, 0, 0], col: LEAGUE_RGB[i], size: 1, seed: i }));
  const glows = makeSprites(glowI, 'plane', `void main(){ vec2 p=(vUv-.5)*2.; float r=length(p*vec2(1.,2.6)); gl_FragColor=vec4(vCol*pow(max(1.-r,0.),2.2)*.5*uGain,1.); }`); glows.material.uniforms.uSize.value = 1.9; sc.add(glows);
  const gpos = glows.geometry.attributes.iPos;

  const OFF = { p: [0, -3.4, 0], r: [0.4, 0, 0], s: 1, g: 1 };
  const kA = [{ ...OFF, p: [1.3, -3.6, 0.2], r: [0.7, -3.9, 0.25], s: 1.36 },
    { t: 3.0, d: 1.3, p: [1.45, -0.03, 0.35], r: [0.04, -0.42, 0.03], s: 1.52 },
    { t: CUE.c1 - 0.3, d: 0.6, e: E.in3, p: [1.9, 4.2, 0.2], r: [-0.5, -0.9, 0.1], s: 1.52 }];
  const kS = [{ p: [5.6, 0.2, -0.5], r: [0, -1.1, 0], s: 1, g: 1 },
    { t: CUE.c1 - 0.1, d: 1.1, p: [1.78, 0.02, 0], r: [0.02, -0.36, 0.0], s: 1, g: 1.08 },
    { t: CUE.c2 - 0.1, d: 1.0, e: E.io5, p: [1.72, 0.0, 0.6], r: [0.0, -0.24, 0.0], s: 1, g: 1.08 },
    { t: CUE.c3 - 0.25, d: 0.7, e: E.in3, p: [5.9, -0.2, 0], r: [0, -1.0, 0.05], s: 1 }];
  const kL = [0, 1, 2].map((i) => [{ p: [0.25 + i * 0.95, -3.6 - i * 0.5, 0], r: [0.5, -0.9 - 6.2832, 0], s: 1.04, g: 1 },
    { t: CUE.c3 - 0.05 + i * 0.13, d: 1.15, p: [0.78 + i * 0.74, [-0.16, 0.02, -0.16][i], i * 0.1], r: [0.02, -0.3, 0], s: 0.88, g: 1.08 },
    { t: CUE.price - 0.15 + i * 0.06, d: 1.0, e: E.io5, p: [(i - 1) * 0.66, -0.6, 0], r: [0, (1 - i) * 0.16, 0], s: 0.56, g: 1.0 }]);

  function update(t, st) {
    const fx = st.fx; fx.uFade.value = 1; fx.uFlash.value = 0; fx.uExposure.value = 1; fx.uVig.value = 1; fx.uGrain.value = 0.034; fx.uCA.value = 0.012;
    st.bloom.strength = 0.42; st.bloom.radius = 0.6; st.bloom.threshold = 1.0;
    if (t >= CUE.impact) {
      st.use(end.scene, end.cam); end.update(t - CUE.impact);
      fx.uFlash.value = Math.exp(-(t - CUE.impact) * 9) * 1.6; st.bloom.strength = 0.35; fx.uVig.value = 0.8; fx.uCA.value = 0.006; return;
    }
    st.use(sc, cam);
    let ci = 0; while (ci < CAM.length - 2 && t >= CAM[ci + 1][0]) ci++;
    const ca = CAM[ci], cb = CAM[ci + 1], cu = smooth(seg(t, ca[0], cb[0]));
    cam.position.set(lerp(ca[1], cb[1], cu) + Math.sin(t * 0.21) * 0.04, lerp(ca[2], cb[2], cu) + Math.sin(t * 0.17) * 0.03, lerp(ca[3], cb[3], cu)); cam.lookAt(cam.position.x * 0.35, cam.position.y * 0.35, 0);
    // lumières : dispersées → réunies → elles deviennent les lueurs des trois téléphones
    const mg = E.in5(seg(t, CUE.merge, CUE.flash));
    for (let i = 0; i < 3; i++) lpos.setXYZ(i, lerp(LP[i][0], 0.4, mg), lerp(LP[i][1], 0, mg), 0); lpos.needsUpdate = true;
    lights.material.uniforms.uTime.value = t; lights.material.uniforms.uGain.value = (1 + mg * 3) * (t < CUE.flash ? 1 : 0); lights.material.uniforms.uSize.value = lerp(1.7, 1.2, mg);
    pose(pA, kA, t, 0); pose(scr, kS, t, 1); pL.forEach((p, i) => pose(p, kL[i], t, 2 + i));
    pA.userData.u.uScroll.value = smooth(seg(t, 4.3, 7.2)) * 0.062;
    const su = scr.userData.u; su.uMix.value = smooth(seg(t, CUE.c2 + 0.05, CUE.c2 + 0.5)); su.uScroll2.value = E.io5(seg(t, CUE.c2 + 0.7, CUE.c2 + 2.5)) * 0.33;
    pL.forEach((p, i) => { p.userData.u.uScroll.value = 0.02 + E.io3(seg(t, CUE.c3 + 1.2 + i * 0.15, CUE.price)) * 0.12; });
    // v2 — téléphone : appui sur le bouton, la carte « L'affiche » se détache, les trois pastilles sortent
    const sA = pA.userData.u.uScroll.value;
    tapA(t, 5.0, 412, 1591, P_W, P_H, sA, pWin, 0.3);
    cAffiche(seg(t, 5.35, 6.0) * (1 - seg(t, 6.55, 6.8)), sA, pWin, 0.3, -0.06, 0.04);
    pills.forEach((m, i) => { if (t < CUE.c1) pillPose(m, t, 4.15 + i * 0.16, 6.75, PILL_A[i], i); else { const p = pL[i].position; pillPose(m, t, CUE.c3 + 1.0 + i * 0.14, CUE.price - 0.05, [p.x - 0.1, p.y + 0.9, p.z + 0.2], i); m.scale.multiplyScalar(0.62); } });
    // v2 — grand écran : appui sur « Ligue 2 », trois affiches se détachent ; puis le podium du classement
    tapS(t, t < CUE.c2 ? 8.0 : 99, 590, 878, 2880, 1800, 0, 1, 0.26);
    rowsM.forEach((f, i) => f(seg(t, 8.45 + i * 0.16, 9.05 + i * 0.16) * (1 - seg(t, 10.35 + i * 0.06, 10.7 + i * 0.06)), 0, 1, 0.22 + i * 0.1, -0.1 - i * 0.03, 0.02 * (1 - i)));
    rowsC.forEach((f, i) => f(seg(t, 13.3 + i * 0.16, 13.9 + i * 0.16) * (1 - seg(t, 14.45 + i * 0.05, 14.75 + i * 0.05)), su.uScroll2.value, 0.5, 0.2 + (2 - i) * 0.1, -0.08, 0.03 * (1 - i)));
    for (let i = 0; i < 3; i++) { const p = pL[i].position; gpos.setXYZ(i, p.x, p.y - 0.95 * pL[i].scale.x, p.z - 0.3); } gpos.needsUpdate = true;
    glows.material.uniforms.uGain.value = seg(t, CUE.c3 + 0.5, CUE.c3 + 1.4); glows.material.uniforms.uSize.value = lerp(1.9, 1.0, seg(t, CUE.price, CUE.price + 0.8));
    const pre = E.in3(seg(t, 22.1, 22.5));
    bg.material.uniforms.uT.value = t; bg.material.uniforms.uIn.value = seg(t, CUE.flash, CUE.flash + 0.8) * (1 + pre * 2);
    bg.material.uniforms.uC.value.set(t < CUE.price ? 0.35 : lerp(0.35, 0, seg(t, CUE.price, CUE.price + 0.8)), 0);
    dust.material.uniforms.uTime.value = t; dust.material.uniforms.uGain.value = seg(t, 0.3, 1.5); dust.position.set(t * 0.02, t * 0.012, 0);
    fx.uFlash.value = Math.pow(seg(t, 2.7, 3.0), 4) * 1.2 * (t < 3 ? 1 : 0) + Math.exp(-Math.max(0, t - 3) * 9) * 1.3 * (t >= 3 ? 1 : 0) + Math.pow(pre, 4) * 1.6;
    fx.uFade.value = seg(t, 0, 0.25);
  }

  const HL = { size: 96, weight: 800, stretch: 125, track: -1.5 };
  function block(ctx, t, a, b, kicker, l1, l2, sub, size = 96, kcol = '#c8f53a') {
    if (t < a - 0.05 || t > b + 0.05) return;
    const X = 150, e = io(t, a, b, 0.55, 0.28), e2 = io(t, a + 0.1, b, 0.55, 0.28), e3 = io(t, a + 0.22, b, 0.55, 0.28);
    const y = l2 ? 470 : 520;
    const ka = seg(t, a, a + 0.35) * (1 - seg(t, b - 0.28, b));
    ctx.fillStyle = kcol; ctx.globalAlpha = ka; ctx.fillRect(X, y - 132, 34, 3); ctx.globalAlpha = 1;
    txt(ctx, kicker, X + 50, y - 123, { size: 21, weight: 700, stretch: 112, track: 6, color: '#dbe4f5', alpha: ka });
    txt(ctx, l1, X, y, { ...HL, size, ...e });
    if (l2) txt(ctx, l2, X, y + size * 1.08, { ...HL, size, ...e2 });
    if (sub) txt(ctx, sub, X + 3, y + (l2 ? 172 : 68), { size: 30, weight: 500, stretch: 100, family: 'Inter', color: '#aebbd4', reveal: e3.reveal, out: e3.out });
  }
  function text(t, ctx) {
    if (t >= CUE.impact) return end.text(t - CUE.impact, ctx);
    if (t < CUE.flash) {
      // l'accroche : trois ligues, trois endroits
      const P = [[300, 330, 'LIGUE 1', 'ICI.'], [1150, 555, 'LIGUE 2', 'LÀ.'], [640, 850, 'LIGUE 3…', 'OÙ ÇA ?']];
      const mg = E.in5(seg(t, CUE.merge, CUE.flash - 0.1));
      P.forEach(([x, y, a, b], i) => {
        const t0 = CUE.blips[i]; if (t < t0) return;
        const xx = lerp(x, 860, mg), yy = lerp(y, 560, mg), al = 1 - seg(t, CUE.merge + 0.25, CUE.flash - 0.15);
        const o = { size: 84, weight: 800, stretch: 125, track: -1, alpha: al, reveal: seg(t, t0, t0 + 0.4) };
        const w = txt(ctx, a, xx, yy, o);
        txt(ctx, b, xx + w + 26, yy, { ...o, color: LEAGUE_CSS[i], reveal: seg(t, t0 + 0.12, t0 + 0.5) });
      });
      return;
    }
    block(ctx, t, 3.35, CUE.c1 - 0.1, 'LIGUE 1  ·  LIGUE 2  ·  LIGUE 3', 'ENFIN', 'RÉUNIES.', 'Tout le football français. Une seule destination.');
    block(ctx, t, CUE.c1 + 0.25, CUE.c2 - 0.1, 'LES MATCHS', 'TOUTES', 'LES AFFICHES.', 'Chaque rencontre, sa propre page.');
    block(ctx, t, CUE.c2 + 0.25, CUE.c3 - 0.1, 'CLASSEMENTS ET RÉSULTATS', 'CHAQUE', 'JOURNÉE.', 'Du premier au dix-huitième, sans rien manquer.');
    block(ctx, t, CUE.c3 + 0.25, CUE.price - 0.1, 'SUR IPHONE', 'TROIS', 'CHAMPIONNATS.', 'Chacun sa page. Tous dans votre poche.', 78);
    if (t >= CUE.price) {
      const a = CUE.price + 0.3, b = CUE.impact - 0.05, cx = W / 2; const e = io(t, a, b, 0.6, 0.22), e2 = io(t, a + 0.15, b, 0.6, 0.22);
      txt(ctx, 'LES TROIS CHAMPIONNATS INCLUS', cx, 218, { size: 24, weight: 700, stretch: 112, track: 8, align: 'center', color: '#dbe4f5', alpha: seg(t, a, a + 0.4) * (1 - seg(t, b - 0.22, b)) });
      // prix : « DÈS 12,99 € /MOIS* »
      const big = { size: 190, weight: 800, stretch: 125, track: -4 }, sm = { size: 54, weight: 700, stretch: 125, track: 0 };
      const w1 = measure(ctx, '12,99 €', big), w0 = measure(ctx, 'DÈS', sm), w2 = measure(ctx, '/MOIS*', sm); const tot = w0 + 26 + w1 + 22 + w2; let x = cx - tot / 2; const y = 415;
      txt(ctx, 'DÈS', x, y - 86, { ...sm, color: '#dbe4f5', ...e }); x += w0 + 26;
      const val = (12.99 * E.out5(seg(t, a + 0.1, a + 1.15))).toFixed(2).replace('.', ',');
      txt(ctx, val + ' €', x + w1, y, { ...big, align: 'right', color: '#c8f53a', ...e2 }); x += w1 + 22;
      txt(ctx, '/MOIS*', x, y, { ...sm, color: '#dbe4f5', ...e });
      txt(ctx, LEGAL, cx, 1012, { size: 17, weight: 500, stretch: 100, family: 'Inter', align: 'center', color: '#9aa6bd', alpha: seg(t, a + 0.2, a + 0.6) });
    }
  }
  const blur = (t) => ((t > 2.2 && t < 4.2) || (t > 6.7 && t < 8.1) || (t > 10.85 && t < 12) || (t > 14.7 && t < 16.4) || (t > 18.8 && t < 20.1) ? 16 : t >= 22.5 && t < 23.5 ? 6 : 1);
  return { update, text, blur, duration: DURATION };
}
