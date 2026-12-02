// FILM A — « L'HEXAGONE S'ALLUME » (film de marque, 30 s, 25 i/s)
import * as THREE from 'three';
import { Line2 } from 'three/addons/lines/Line2.js';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { LineGeometry } from 'three/addons/lines/LineGeometry.js';
import { W, H, RES, E, seg, clamp, lerp, smooth, rng, txt, measure, io, loadTex, makeSprites, studioEnv, hexCells, LEAGUE_RGB, LEAGUE_CSS } from './common.js';
import { buildEndcard } from './endcard.js';

// Version longue (46,5 s) : index.html?film=A&long=1 — musique prise au début du morceau, 39 temps d'images de matchs.
const LONG = new URLSearchParams(location.search).has('long');
const EXT = LONG ? 11 : 0;                 // secondes de film ajoutées à la séquence d'images réelles
export const DURATION = LONG ? 57.4 : 30;   // durée réelle
export const MUSIC_BPM = LONG ? 134 : 137; // tempo de la musique : version longue sur « Run Boy Run » (134), version 30 s sur « Storm II » (137) ; 120 = aucun recalage
const SEQ = LONG ? 'sequence_A_longue' : 'sequence_A', SEQ_N = LONG ? Math.round(36 * 60 / MUSIC_BPM * 25) : 175;
const SEQ_RATE = LONG ? 25 * 120 / MUSIC_BPM : 25;   // version longue : séquence montée à vitesse réelle (une image de film = une image source)
// Repères temporels (s) — partagés avec la bande-son (07_production/audio/synth.py)
export const CUE = { lamps: [0.5, 1.0, 1.5, 2.0, 2.5], flash1: 3.0, l1: 3.5, l2: 5.5, l3: 7.5, all: 9.5, dive: 10.3, plates: [11, 12.5, 13.5, 14.5, 15.5, 16.25, 17, 17.5], asm: 18, impact: 22.5 };
const IGN_STEP = LONG ? 1 / 12 : 0.125;   // version longue : un demi-temps de la musique (la carte y avance à 6 temps par seconde de film)
const IGN_LEAD = LONG ? 1 / 3 : 0;         // version longue : les allumages commencent un temps après l'arrivée du championnat, quand les colonnes sont en place
const IGN_SLOT = (k) => (k < 16 ? k : k === 16 ? 13 : 15); // 18 lumières sur 16 pas

export async function build(stage) {
  const r = stage.renderer;
  const data = await (await fetch('./data/france.json')).json();
  // séquence d'images réelles (11–18 s) : une image par photogramme, chargée à la demande
  const seqTex = new THREE.Texture(); seqTex.colorSpace = THREE.SRGBColorSpace; seqTex.minFilter = THREE.LinearFilter; seqTex.generateMipmaps = false;
  let seqIdx = -1;
  async function prepare(t) {
    if (t < CUE.plates[0]) return;
    if (t >= CUE.asm + EXT) return;
    const i = Math.min(SEQ_N - 1, Math.max(0, Math.round((t - CUE.plates[0]) * SEQ_RATE))); if (i === seqIdx) return;
    const img = new Image(); img.src = `${RES}images_reelles/${SEQ}/${String(i).padStart(4, '0')}.jpg`; await img.decode();
    seqTex.image = img; seqTex.needsUpdate = true; seqIdx = i;
  }
  const end = await buildEndcard();
  // logos : 18 clubs par championnat (couleurs d'origine, ordre alphabétique) et logo de chaque championnat, tel que fourni
  const loadImg = (u) => new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = u; });
  const clubImg = await Promise.all([1, 2, 3].map((L) => Promise.all(Array.from({ length: 18 }, (_, i) => loadImg(`${RES}clubs/couleur/L${L}_${i}.png`)))));
  const alpha = await (await fetch(`${RES}clubs/ordre_alphabetique.json`)).json();   // pour chaque logo : l'index de son stade sur la carte
  const leagueImg = await Promise.all([1, 2, 3].map((L) => loadImg(`${RES}logos_ligues/sombre_ligue${L}.png`)));
  const R = rng(2026);

  // ───────── A1 : la rampe de projecteurs ─────────
  const s1 = new THREE.Scene(); const c1 = new THREE.PerspectiveCamera(35, W / H, 0.1, 400);
  const cells = hexCells(0, 4, 0.62);
  const lampItems = cells.map((c) => ({ pos: [c.x, c.y, 0], col: [1, 0.96, 0.88], t0: CUE.lamps[c.d] + (c.d ? (Math.atan2(c.y, c.x) + Math.PI) / (2 * Math.PI) * 0.16 : 0), size: 1.02, seed: R() }));
  const lamps = makeSprites(lampItems, 'plane', `uniform float uAmb; void main(){ vec2 p=vUv-.5; float r=length(p)*2.; float a=ign(uTime-vPar.x)*uGain;
      float core=smoothstep(.62,0.,r); float rim=smoothstep(1.,.86,r)*smoothstep(.62,.86,r);
      vec2 g=fract(p*7.)-.5; float led=smoothstep(.36,.08,length(g))*smoothstep(.9,.62,r);
      vec3 c=vCol*(core*core*2.0+led*1.5+rim*.3)*a;
      c+=vec3(.5,.62,.8)*uAmb*(rim*.05+smoothstep(1.,.92,r)*.012+led*.01);
      gl_FragColor=vec4(c,1.); }`, { uAmb: { value: 0 } });
  const halos = makeSprites(lampItems.map((l) => ({ ...l, size: 5.5 })), 'bill', `void main(){ float r=length(vUv-.5)*2.; float a=ign(uTime-vPar.x)*uGain; gl_FragColor=vec4(vCol*pow(max(1.-r,0.),3.2)*.04*a,1.); }`);
  const streaks = makeSprites(lampItems.filter((l, i) => cells[i].d !== 3).map((l) => ({ ...l, size: 13 })), 'bill', `void main(){ vec2 p=(vUv-.5)*2.; float a=ign(uTime-vPar.x)*uGain;
      float s=exp(-abs(p.y)*90.)*pow(max(1.-abs(p.x),0.),2.5); gl_FragColor=vec4(vec3(.45,.65,1.)*s*.28*a,1.); }`);
  // structure : mât et cadre devinés dans le contre-jour
  const frame = new THREE.Mesh(new THREE.CircleGeometry(3.25, 6), new THREE.MeshBasicMaterial({ color: 0x020305 })); frame.position.z = -0.05; frame.rotation.z = Math.PI / 6 * 0;
  const mast = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 40), new THREE.MeshBasicMaterial({ color: 0x020305 })); mast.position.set(0, -22.5, -0.1);
  const dustItems = []; for (let i = 0; i < 420; i++) dustItems.push({ pos: [(R() - 0.5) * 26, (R() - 0.5) * 18, 1 + R() * 18], size: 0.02 + R() * R() * 0.12, seed: R(), col: [0.8, 0.9, 1] });
  const dust1 = makeSprites(dustItems, 'bill', `void main(){ float h=hex((vUv-.5)*2.); float a=smoothstep(1.,.8,h); float tw=.4+.6*sin(uTime*(1.+vPar.z*2.)+vPar.z*50.); gl_FragColor=vec4(vCol*a*.5*tw*uGain,1.); }`);
  const rig = new THREE.Group(); rig.add(frame, mast, lamps, halos, streaks); rig.rotation.set(-0.12, 0.0, 0); s1.add(rig, dust1);

  // ───────── A2 : la carte ─────────
  const s2 = new THREE.Scene(); const c2 = new THREE.PerspectiveCamera(34, W / H, 0.05, 400);
  const mkShape = (pts) => { const sh = new THREE.Shape(); pts.forEach((p, i) => (i ? sh.lineTo(p[0], p[1]) : sh.moveTo(p[0], p[1]))); return sh; };
  const fillMat = new THREE.ShaderMaterial({ uniforms: { uT: { value: 0 }, uPulse: { value: -1 }, uIn: { value: 1 } },
    vertexShader: `varying vec2 vP; void main(){ vP=position.xy; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `precision highp float; uniform float uT,uPulse,uIn; varying vec2 vP;
      float hexd(vec2 p){ p=abs(p); return max(p.x*.866+p.y*.5,p.y); }
      float hexgrid(vec2 p){ vec2 s=vec2(1.,1.732); vec2 a=mod(p,s)-s*.5; vec2 b=mod(p-s*.5,s)-s*.5; vec2 g=dot(a,a)<dot(b,b)?a:b; return hexd(g.yx); }
      void main(){ float h=hexgrid(vP*3.2); float line=smoothstep(.455,.5,h);
        float d=length(vP-vec2(.2,.2)); float ring=exp(-pow((d-uPulse)/.35,2.));
        vec3 c=vec3(.006,.013,.034)+vec3(.03,.06,.14)*line*(.5+ring*5.)+vec3(.02,.05,.12)*ring*.6;
        gl_FragColor=vec4(c*uIn,1.); }`, side: THREE.DoubleSide });
  const land = new THREE.Group();
  for (const key of ['main', 'corse']) {
    const pts = data[key];
    const m = new THREE.Mesh(new THREE.ShapeGeometry(mkShape(pts)), fillMat); m.rotation.x = Math.PI / 2; land.add(m);
    const flat = []; pts.forEach((p) => flat.push(p[0], 0.01, p[1])); flat.push(pts[0][0], 0.01, pts[0][1]);
    for (const [lw, k] of [[2.0, 1.1], [7, 0.1]]) {
      const lm = new LineMaterial({ color: new THREE.Color(0.5 * k, 0.68 * k, 1.0 * k), linewidth: lw * stage.scale, transparent: true, blending: THREE.AdditiveBlending, depthTest: false });
      lm.resolution.set(stage.w, stage.h);
      const lg = new LineGeometry(); lg.setPositions(flat); const ln = new Line2(lg, lm); ln.userData.k = k; land.add(ln);
    }
  }
  s2.add(land);
  // ordre d'allumage : balayage angulaire autour du centre du pays, par championnat
  const clubs = data.clubs.map((c, i) => ({ ...c, i }));
  const t0s = new Array(54); const order = [];
  [CUE.l1, CUE.l2, CUE.l3].forEach((start, L) => {
    const list = clubs.filter((c) => c.l === L).sort((a, b) => Math.atan2(a.p[1] - 0.3, a.p[0] - 0.2 + L * 0.01) - Math.atan2(b.p[1] - 0.3, b.p[0] - 0.2));
    const rot = [5, 11, 2][L]; const lst = list.slice(rot).concat(list.slice(0, rot));
    lst.forEach((c, k) => { t0s[c.i] = start + IGN_LEAD + IGN_SLOT(k) * IGN_STEP; order.push(c.i); });
  });
  const lightItems = clubs.map((c) => ({ pos: [c.p[0], 0.02, c.p[1]], col: LEAGUE_RGB[c.l], t0: t0s[c.i], seed: R(), size: 1, h: 0.75 + R() * 0.6 }));
  const fragCore = `void main(){ float r=length(vUv-.5)*2.; float a=ign(uTime-vPar.x)*uGain; gl_FragColor=vec4((vCol*.6+.4)*(smoothstep(.42,0.,r)*3.6+pow(max(1.-r,0.),2.)*.6)*a,1.); }`;
  const cores = makeSprites(lightItems, 'bill', fragCore); cores.material.uniforms.uSize.value = 0.11;
  const glows = makeSprites(lightItems, 'ground', `void main(){ float r=length(vUv-.5)*2.; float a=ign(uTime-vPar.x)*uGain; gl_FragColor=vec4(vCol*pow(max(1.-r,0.),2.4)*.22*a,1.); }`); glows.material.uniforms.uSize.value = 1.25;
  const rings = makeSprites(lightItems, 'ground', `void main(){ float r=length(vUv-.5)*2.; float tt=uTime-vPar.x; if(tt<0.) discard; float Rr=tt*.75; float g=exp(-pow((r-Rr)/.035,2.))*exp(-tt*2.2)*step(r,1.); gl_FragColor=vec4(vCol*g*.8*uGain,1.); }`); rings.material.uniforms.uSize.value = 2.6;
  const beams = makeSprites(lightItems, 'beam', `void main(){ float x=abs(vUv.x-.5)*2.; float tt=uTime-vPar.x; float a=ign(tt)*uGain; float y=vUv.y/clamp(tt*3.5,.001,1.); if(y>1.) discard;
      gl_FragColor=vec4(vCol*exp(-x*x*7.)*pow(1.-y,1.7)*.75*a,1.); }`); beams.material.uniforms.uSize.value = 0.075; beams.material.uniforms.uH.value = 1.5;
  s2.add(glows, rings, beams, cores);
  const lens = lightItems[clubs.find((c) => c.n === 'Lens').i].pos;

  // ───────── A3 : les stades ─────────
  const s3 = new THREE.Scene(); const c3 = new THREE.OrthographicCamera(-W / H, W / H, 1, -1, -10, 10);
  const plateMat = new THREE.ShaderMaterial({ uniforms: { uMap: { value: seqTex }, uZoom: { value: 1 }, uOff: { value: new THREE.Vector2() }, uBlur: { value: 0 }, uExpo: { value: 1 }, uT: { value: 0 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `precision highp float; uniform sampler2D uMap; uniform float uZoom,uBlur,uExpo,uT; uniform vec2 uOff; varying vec2 vUv;
      vec3 smp(vec2 uv){ return texture2D(uMap,(uv-.5)/uZoom+.5+uOff).rgb; }
      void main(){ vec3 c=vec3(0.); float w=0.;
        for(int i=0;i<19;i++){ float fi=float(i); float a=fi*2.39996; float rr=sqrt(fi/18.); vec2 o=vec2(cos(a),sin(a))*rr*uBlur*vec2(.5625,1.); c+=smp(vUv+o); w+=1.; }
        c/=w;
        float l=dot(c,vec3(.2126,.7152,.0722));
        vec2 px=vec2(1./1920.,1./1080.)/uZoom; vec3 nb=(smp(vUv+vec2(px.x,0.))+smp(vUv-vec2(px.x,0.))+smp(vUv+vec2(0.,px.y))+smp(vUv-vec2(0.,px.y)))*.25;
        c=clamp(c+(c-nb)*.45*step(uBlur,.002),0.,1.);        // netteté douce, sans halo, coupée pendant la mise au point
        l=dot(c,vec3(.2126,.7152,.0722));
        c=mix(vec3(l),c,1.02);
        c=pow(max(c,0.),vec3(1.1))*1.08;
        c*=vec3(.975,1.,1.035);                             // couleurs naturelles, très légère fraîcheur pour raccorder avec le bleu du film
        vec2 p=vUv-.5; float v=smoothstep(.95,.25,length(p*vec2(1.,1.2)));
        c*=mix(.68,1.,v);
        c*=mix(.5,1.,smoothstep(.0,.3,vUv.y+(vUv.x-.35)*.1));   // léger dégradé en pied d'image, sous le titre
        gl_FragColor=vec4(c*uExpo,1.); }`, depthTest: false });
  const plateMesh = new THREE.Mesh(new THREE.PlaneGeometry(2 * W / H, 2), plateMat); s3.add(plateMesh);
  const bokehItems = []; for (let i = 0; i < 30; i++) bokehItems.push({ pos: [(R() - 0.5) * 3.9, (R() - 0.5) * 2.2, 1], size: 0.06 + R() * R() * 0.34, seed: R(), col: LEAGUE_RGB[i % 3].map((v, k) => lerp(v, [0.8, 0.9, 1][k], 0.45)) });
  const bokeh = makeSprites(bokehItems, 'plane', `void main(){ float h=hex((vUv-.5)*2.); float a=smoothstep(1.,.8,h)*(.6+.4*smoothstep(.6,1.,h));
      float tw=.55+.45*sin(uTime*(.8+vPar.z)+vPar.z*30.); gl_FragColor=vec4(vCol*a*.05*tw*uGain,1.); }`); s3.add(bokeh);
  const B_ = (beat) => 11 + beat * 0.5;   // un temps = 0,5 s de film
  // Tous les plans durent 2 ou 4 temps : chaque coupe tombe sur un temps fort, chaque texte sur un début de mesure.
  const SHOTS = LONG ? [   // un titre toutes les deux mesures (8 temps), les quatre derniers temps sans texte
    { t: B_(0), word: '54 STADES' }, { t: B_(4) }, { t: B_(6) },
    { t: B_(8), word: 'CHAQUE DERBY' }, { t: B_(10) }, { t: B_(12) }, { t: B_(14) },
    { t: B_(16), word: 'CHAQUE MONTÉE' }, { t: B_(18) }, { t: B_(20) }, { t: B_(22) },
    { t: B_(24), word: 'CHAQUE BUT' }, { t: B_(28) }, { t: B_(30) }, { t: B_(32) }, { t: B_(34) },
  ].map((s, i) => ({ word: null, z: i % 2 ? [1.06, 1.0] : [1.0, 1.06], ...s })) : [
    { t: 11, word: '54 STADES', z: [1.0, 1.06] },
    { t: 12.5, word: 'CHAQUE DERBY', z: [1.06, 1.0] },
    { t: 13.5, word: null, z: [1.0, 1.05] },
    { t: 14.5, word: 'CHAQUE MONTÉE', z: [1.05, 1.0] },
    { t: 15.5, word: 'CHAQUE BUT', z: [1.0, 1.05] },
    { t: 16.25, word: null, z: [1.05, 1.0] },
    { t: 17, word: null, z: [1.0, 1.04] },
    { t: 17.5, word: null, z: [1.04, 1.0] },
  ];
  SHOTS.forEach((s, i) => (s.end = i < SHOTS.length - 1 ? SHOTS[i + 1].t : CUE.asm + EXT));

  // ───────── A4 : 54 tuiles → l'hexagone ─────────
  const s4 = new THREE.Scene(); const c4 = new THREE.PerspectiveCamera(30, W / H, 0.1, 400);
  s4.environment = studioEnv(r);
  const hs = new THREE.Shape(); for (let i = 0; i < 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; const x = Math.cos(a) * 0.9, y = Math.sin(a) * 0.9; i ? hs.lineTo(x, y) : hs.moveTo(x, y); } hs.closePath();
  const tileGeo = new THREE.ExtrudeGeometry(hs, { depth: 0.16, bevelEnabled: true, bevelThickness: 0.06, bevelSize: 0.06, bevelSegments: 3 }); tileGeo.translate(0, 0, -0.11);
  const tileMat = new THREE.MeshStandardMaterial({ color: 0xc9d2e2, metalness: 0.95, roughness: 0.26, envMapIntensity: 1.15 });
  const key4 = new THREE.DirectionalLight(0xffffff, 1.1); const rim4 = new THREE.PointLight(0x4d93ff, 55, 0, 2); const fill4 = new THREE.PointLight(0xc8f53a, 18, 0, 2); s4.add(key4, rim4, fill4);
  const ringCells = hexCells(2, 4, 1).sort((a, b) => (a.d - b.d) || (Math.atan2(a.y, a.x) - Math.atan2(b.y, b.x)));
  const tiles = []; const tileGroup = new THREE.Group(); s4.add(tileGroup);
  ringCells.forEach((c, i) => {
    const m = new THREE.Mesh(tileGeo, tileMat); tileGroup.add(m);
    const dir = new THREE.Vector3(R() - 0.5, R() - 0.5, 0).normalize();
    const u = Math.pow(i / 53, 0.82);
    tiles.push({ m, c, start: new THREE.Vector3(c.x * 0.6 + dir.x * (16 + R() * 14), c.y * 0.6 + dir.y * (8 + R() * 9), 6 + R() * 30),
      q0: new THREE.Quaternion().setFromEuler(new THREE.Euler(R() * 9, R() * 9, R() * 9)), tArr: 18.75 + u * 3.1, dur: 1.2 + R() * 0.4, L: Math.floor(i / 18) });
  });
  const QI = new THREE.Quaternion();
  const dotItems = tiles.map((tl, i) => ({ pos: [tl.c.x, tl.c.y, 0.14], col: LEAGUE_RGB[i % 3], t0: tl.tArr, size: 1, seed: R() }));
  const dots = makeSprites(dotItems, 'plane', `void main(){ float r=length(vUv-.5)*2.; float a=ign(uTime-vPar.x)*uGain; gl_FragColor=vec4((vCol*.75+.25)*(smoothstep(.2,0.,r)*7.+pow(max(1.-r,0.),2.5)*.5)*a,1.); }`); dots.material.uniforms.uSize.value = 0.9; tileGroup.add(dots);
  const haze4 = makeSprites([{ pos: [0, 0, -6], size: 44, col: [0.12, 0.3, 0.8] }], 'plane', `void main(){ float r=length(vUv-.5)*2.; gl_FragColor=vec4(vCol*pow(max(1.-r,0.),2.5)*.035*uGain,1.); }`); s4.add(haze4);
  const d4 = []; for (let i = 0; i < 160; i++) d4.push({ pos: [(R() - 0.5) * 34, (R() - 0.5) * 20, -4 + R() * 26], size: 0.03 + R() * R() * 0.16, seed: R(), col: [0.7, 0.85, 1] });
  const dust4 = makeSprites(d4, 'bill', `void main(){ float h=hex((vUv-.5)*2.); float a=smoothstep(1.,.8,h); gl_FragColor=vec4(vCol*a*.22*uGain,1.); }`); s4.add(dust4);

  // ───────── boucle ─────────
  const v = new THREE.Vector3(), look = new THREE.Vector3();
  function camMap(t) {   // caméra de la carte à l'instant t (utilisée aussi pour situer les stades à l'écran)
    const k = E.io3(seg(t, 3, 10.4)); const dv = E.in5(seg(t, CUE.dive, 11));
    v.set(lerp(-1.6, -2.4, k), lerp(14.0, 12.4, k), lerp(10.6, 9.9, k)); look.set(lerp(-2.3, -2.2, k), 0, lerp(0.75, 0.55, k));
    const tgt = new THREE.Vector3(lens[0], 0.02, lens[2]);
    v.lerp(new THREE.Vector3(lens[0] - 0.02, 0.12, lens[2] + 0.3), dv); look.lerp(tgt, smooth(seg(t, CUE.dive - 0.3, CUE.dive + 0.45)));
    c2.position.copy(v); c2.lookAt(look); c2.updateMatrixWorld(); return dv; }
  const pv = new THREE.Vector3();
  const screenOf = (ci) => { const p = lightItems[ci].pos; pv.set(p[0], p[1], p[2]).project(c2); return [(pv.x + 1) / 2 * W, (1 - pv.y) / 2 * H]; };
  function update(t0, st) {
    const foot = t0 >= CUE.plates[0] && t0 < CUE.asm + EXT; const t = !foot && t0 >= CUE.asm + EXT ? t0 - EXT : t0;   // après les images réelles, tout est décalé de EXT
    const fx = st.fx; fx.uFade.value = 1; fx.uFlash.value = 0; fx.uExposure.value = 1; fx.uVig.value = 1; fx.uGrain.value = 0.02; fx.uCA.value = 0.006;
    st.bloom.strength = 0.45; st.bloom.radius = 0.6; st.bloom.threshold = 1.0;
    if (t < CUE.flash1) {
      st.use(s1, c1);
      const k = E.io3(seg(t, 0, 3)); const over = E.in3(seg(t, 2.55, 3.0));
      c1.position.set(lerp(0.5, 2.6, k), lerp(-1.6, -5.2, k), lerp(7.5, 25 - over * 4, k)); look.set(0, lerp(0.2, -0.4, k), 0); c1.lookAt(look); c1.rotation.z += lerp(0.05, -0.02, k);
      const lit = seg(t, 0.5, 2.7);
      for (const m of [lamps, halos, streaks]) { m.material.uniforms.uTime.value = t; m.material.uniforms.uGain.value = 1 + over * 5; }
      lamps.material.uniforms.uAmb.value = smooth(seg(t, 0.5, 1.2));
      dust1.material.uniforms.uTime.value = t; dust1.material.uniforms.uGain.value = lit * 0.5 + over; dust1.position.set(t * 0.12, t * 0.2, 0);
      st.bloom.strength = 0.5 + over * 0.9; st.bloom.radius = 0.7;
      fx.uFlash.value = Math.pow(over, 4) * 0.85; fx.uFade.value = seg(t, 0, 0.25);
    } else if (t < CUE.plates[0]) {
      st.use(s2, c2);
      const dv = camMap(t);
      const boost = 1 + 1.0 * Math.exp(-Math.max(0, t - CUE.all) * 2.2) * (t >= CUE.all ? 1 : 0);
      for (const m of [cores, glows, rings, beams]) { m.material.uniforms.uTime.value = t; m.material.uniforms.uGain.value = boost; }
      cores.material.uniforms.uSize.value = lerp(0.11, 0.02, dv);
      fillMat.uniforms.uT.value = t; fillMat.uniforms.uPulse.value = t >= CUE.all ? (t - CUE.all) * 6.5 : -9; fillMat.uniforms.uIn.value = 0.25 + 0.75 * seg(t, 3, 4.2);
      fx.uFlash.value = Math.exp(-(t - 3) * 10) * 0.8 + Math.pow(seg(t, 10.74, 11), 3) * 1.1;
      st.bloom.strength = 0.5;
    } else if (foot) {
      st.use(s3, c3);
      let i = SHOTS.length - 1; while (i > 0 && t < SHOTS[i].t) i--;
      const sh = SHOTS[i]; const lt = t - sh.t; const k = seg(t, sh.t, sh.end);
      const u = plateMat.uniforms; u.uZoom.value = lerp(sh.z[0], sh.z[1], k); u.uOff.value.set(0, 0);
      u.uBlur.value = 0.01 * Math.exp(-lt * 18); u.uExpo.value = 1 + (i === 0 ? 1.2 : 0.45) * Math.exp(-lt * 16); u.uT.value = t;
      bokeh.material.uniforms.uTime.value = t; bokeh.position.set(Math.sin(t * 0.3) * 0.06 + (t - 11) * 0.02, (t - 11) * 0.03, 0); bokeh.material.uniforms.uGain.value = 0.18;
      fx.uFlash.value = Math.exp(-(t - 11) * 12) * 0.7;
      st.bloom.strength = 0.22; fx.uGrain.value = 0.016; fx.uCA.value = 0.0;
    } else if (t < CUE.impact) {
      st.use(s4, c4);
      const k = E.io3(seg(t, 18, 22.3)); const pre = E.in3(seg(t, 22.0, 22.5));
      const ang = lerp(-0.5, 0, k);
      c4.position.set(Math.sin(ang) * 40, lerp(4, 0, k), Math.cos(ang) * lerp(42, 37, k) - pre * 3); c4.lookAt(0, -1.1 * 0 + 0, 0);
      tileGroup.position.y = 0.9;
      for (const tl of tiles) {
        const a = seg(t, tl.tArr - tl.dur, tl.tArr); const e = E.out5(a);
        tl.m.position.set(lerp(tl.start.x, tl.c.x, e), lerp(tl.start.y, tl.c.y, e), lerp(tl.start.z, 0, e) + Math.sin(clamp((t - tl.tArr) * 9, 0, Math.PI)) * -0.16);
        tl.m.quaternion.copy(tl.q0).slerp(QI, E.out3(a)); tl.m.visible = a > 0;
      }
      tileGroup.scale.setScalar(1 - pre * 0.05);
      dots.material.uniforms.uTime.value = t; dots.material.uniforms.uGain.value = 1 + pre * 5;
      haze4.material.uniforms.uGain.value = seg(t, 18, 20) + pre * 4; dust4.material.uniforms.uGain.value = 1; dust4.position.z = (t - 18) * 1.2;
      tileMat.envMapIntensity = 1.15 + pre * 3; key4.position.set(Math.sin(t * 0.9) * 14, 9, 16); rim4.position.set(-14 + (t - 18) * 5, -5, 9); fill4.position.set(12 - (t - 18) * 4, -9, 7);
      fx.uFlash.value = Math.exp(-(t - 18) * 14) * 0.35 + Math.pow(pre, 4) * 1.2;
      st.bloom.strength = 0.5 + pre * 0.9;
    } else {
      st.use(end.scene, end.cam); end.update(t - CUE.impact);
      fx.uFlash.value = Math.exp(-(t - CUE.impact) * 10) * 1.1; st.bloom.strength = 0.16; fx.uVig.value = 0.85; fx.uCA.value = 0.0; fx.uGrain.value = 0.012;   // écran final : aucun effet d'optique sur le logo
    }
  }

  function text(t0, ctx) {
    const foot = t0 >= CUE.plates[0] && t0 < CUE.asm + EXT; const t = !foot && t0 >= CUE.asm + EXT ? t0 - EXT : t0;
    const X = 150;
    if (t >= 3.2 && t < 11) {
      // compteur
      const lit = t0s.filter((x) => x <= t).length;
      const ca = seg(t, 3.4, 3.8) * (1 - seg(t, 10.3, 10.6));
      if (ca > 0) {
        txt(ctx, String(lit).padStart(2, '0'), 1770, 152, { size: 64, weight: 700, stretch: 112, align: 'right', alpha: ca, color: '#eef3ff' });
        txt(ctx, '/ 54 CLUBS', 1770, 186, { size: 18, weight: 600, stretch: 112, track: 5, align: 'right', alpha: ca * 0.75, color: '#9fb0cf' });
      }
      const L = [[CUE.l1, CUE.l2 - 0.02], [CUE.l2, CUE.l3 - 0.02], [CUE.l3, CUE.all - 0.02]];
      // Le logo du championnat domine : il arrive seul, en grand, dans un halo à sa couleur. Les 18 clubs l'encadrent en deux colonnes fines,
      // d'abord en veille ; chaque logo de club s'allume à l'instant précis où son stade s'allume sur la carte.
      // Aucun club n'est masqué ; même taille, même opacité, couleurs d'origine, ordre alphabétique.
      const COLX = [112, 592], ROW0 = 150, ROWH = 97, SZ = 62, PW = 88, CX = (COLX[0] + COLX[1]) / 2, CY = 520, HALO = ['226,232,245', '61,139,255', '200,245,58'];
      L.forEach(([a, b], i) => {
        if (t < a - 0.1 || t > b + 0.05) return;
        const out = 1 - smooth(seg(t, b - 0.35, b)), pa = smooth(seg(t, a - 0.05, a + 0.45)) * out, ca = smooth(seg(t, a - 0.02, a + 0.2)) * out;   // les colonnes sont en place avant le premier allumage ; tous les clubs restent allumés ensemble avant la sortie
        const hg = ctx.createRadialGradient(CX, CY, 20, CX, CY, 330); hg.addColorStop(0, `rgba(${HALO[i]},${0.2 * pa})`); hg.addColorStop(1, `rgba(${HALO[i]},0)`);
        ctx.fillStyle = hg; ctx.fillRect(CX - 340, CY - 340, 680, 680);
        ctx.save(); ctx.globalAlpha = ca; ctx.fillStyle = 'rgba(255,255,255,0.07)'; ctx.strokeStyle = 'rgba(255,255,255,0.14)'; ctx.lineWidth = 1.2;
        for (const x of COLX) { ctx.beginPath(); ctx.roundRect(x - PW / 2, ROW0 - 52, PW, 8 * ROWH + 104, 22); ctx.fill(); ctx.stroke(); }
        ctx.restore();
        camMap(t);
        for (let k = 0; k < 18; k++) { const col = k < 9 ? 0 : 1, row = k % 9, ci = i * 18 + alpha[i + 1][k].k - 1, ti = t0s[ci];
          if (t >= ti && t < ti + 0.55) {   // trait de lumière du logo vers son stade : rend la correspondance visible
            const [sx, sy] = screenOf(ci), x0 = COLX[col] + (col ? 38 : 38), y0 = ROW0 + row * ROWH, u = seg(t, ti, ti + 0.55), head = E.out3(seg(u, 0, 0.45)), tail = E.io3(seg(u, 0.25, 1));
            const ax = lerp(x0, sx, tail), ay = lerp(y0, sy, tail), bx = lerp(x0, sx, head), by = lerp(y0, sy, head);
            const lg = ctx.createLinearGradient(ax, ay, bx, by); lg.addColorStop(0, `rgba(${HALO[i]},0)`); lg.addColorStop(1, `rgba(${HALO[i]},${0.85 * (1 - u * u) * out})`);
            ctx.save(); ctx.strokeStyle = lg; ctx.lineWidth = 2.2; ctx.lineCap = 'round'; ctx.shadowColor = `rgba(${HALO[i]},0.8)`; ctx.shadowBlur = 10; ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke(); ctx.restore(); }
          const on = smooth(seg(t, ti, ti + 0.22)), flash = t >= ti ? Math.exp(-(t - ti) * 5) : 0, x = COLX[col], y = ROW0 + row * ROWH, sz = SZ * (1 + 0.12 * flash);
          ctx.save(); ctx.globalAlpha = ca * (lerp(0.2, 0.78, on) + 0.2 * flash); if (flash > 0.05) { ctx.shadowColor = `rgba(${HALO[i]},${0.8 * flash})`; ctx.shadowBlur = 22; }
          ctx.drawImage(clubImg[i][k], x - sz / 2, y - sz / 2, sz, sz); ctx.restore(); }
        const g = leagueImg[i], gw = Math.min(400 * g.width / g.height, 330), gH = gw * g.height / g.width;   // logo du championnat : l'élément le plus grand et le plus lumineux
        ctx.save(); ctx.globalAlpha = pa; ctx.shadowColor = 'rgba(0,0,0,0.65)'; ctx.shadowBlur = 36; ctx.drawImage(g, CX - gw / 2, CY - gH / 2, gw, gH); ctx.restore();
        txt(ctx, '18 CLUBS', CX, CY + gH / 2 + 56, { size: 26, weight: 600, stretch: 112, track: 8, align: 'center', color: '#c9d4e8', alpha: pa });
      });
      if (t >= CUE.all - 0.05) {
        const e = io(t, CUE.all - 0.04, 10.75, 0.45, 0.3);
        txt(ctx, '54 CLUBS', X, 868, { size: 104, weight: 800, stretch: 125, track: -1, ...e });
        txt(ctx, 'LIGUE 1  ·  LIGUE 2  ·  LIGUE 3', X + 6, 926, { size: 24, weight: 600, stretch: 112, track: 7, color: '#b9c6de', reveal: seg(t, CUE.all + 0.1, CUE.all + 0.6), out: e.out });
      }
    } else if (foot) {
      let i = SHOTS.length - 1; while (i > 0 && t < SHOTS[i].t) i--;
      const sh = SHOTS[i];
      // le mot tient jusqu'au prochain mot
      let wi = i; while (wi > 0 && !SHOTS[wi].word) wi--;
      const ws = SHOTS[wi]; let wEnd = CUE.asm + EXT - 0.15; for (let j = wi + 1; j < SHOTS.length; j++) if (SHOTS[j].word) { wEnd = SHOTS[j].t; break; }
      wEnd = LONG ? ws.t + 3.25 : Math.min(wEnd, ws.t + (wi === 4 ? 1.5 : 9));   // version longue : même durée d'affichage pour chaque titre
      if (t < wEnd) {   // titre discret, fixe, en pied d'image : simple fondu à l'entrée et à la sortie, aucun mouvement
        const a = smooth(seg(t, ws.t + 0.03, ws.t + 0.38)) * (1 - smooth(seg(t, wEnd - 0.3, wEnd - 0.02)));
        ctx.save(); ctx.shadowColor = 'rgba(0,0,0,0.6)'; ctx.shadowBlur = 22; ctx.shadowOffsetY = 2;
        txt(ctx, ws.word, X, 950, { size: 84, weight: 700, stretch: 112, track: 2.2, alpha: a, color: '#f4f6fb' });
        ctx.restore();
      }
    } else if (t >= CUE.asm && t < CUE.impact) {
      const e = io(t, 19.0, 22.25, 0.6, 0.25);
      txt(ctx, 'TOUT LE FOOTBALL FRANÇAIS', W / 2, 1000, { size: 40, weight: 800, stretch: 125, track: 9, align: 'center', ...e });
    } else if (t >= CUE.impact) end.text(t - CUE.impact, ctx);
  }
  const blur = (t0) => { const t = t0 >= CUE.asm + EXT ? t0 - EXT : t0 >= CUE.plates[0] ? 12 : t0; return t > 10.2 && t < 11 ? 8 : t >= 18 && t < 22.1 ? 10 : t >= 22.5 && t < 23.5 ? 6 : 1; };
  // Recalage sur « Storm II » (137 BPM) : le film, écrit à 120 BPM, est joué 137/120 fois plus vite jusqu'à l'impact,
  // puis le plan final est étiré pour retomber sur 30 s. Toutes les coupes restent sur les temps de la musique.
  const K = MUSIC_BPM / 120, IMP = CUE.impact + EXT, T1 = IMP / K, FILM_END = 30 + EXT;
  const warp30 = (t) => (t <= T1 ? t * K : IMP + (t - T1) * (FILM_END - IMP) / (DURATION - T1));
  // Version longue : le morceau part du début (« Like an empty fire », premier temps à 0,183 s). Montée lente : rampe de
  // projecteurs sur 12 temps, carte sur 26 temps ; puis raccord sur le drop (16,825 s) et tout le reste au tempo.
  // « Run Boy Run » (134 BPM) en continu à partir de sa 3e phrase de cloches. En temps de musique : projecteurs sur les cloches (0, 4, 8, 10, 12),
  // la France s'allume à l'entrée des tambours (16), un championnat toutes les 3 mesures (20, 32, 44), 54 clubs (56), plongée (60),
  // matchs sur 36 temps (64–100), assemblage sur 12 temps, logo au 112e temps : le dernier coup avant la respiration du morceau.
  const P = 60 / MUSIC_BPM, R0 = 0.1, bt = (n) => R0 + n * P, WP = [[0, 0], [R0, 0.5], [bt(4), 1.0], [bt(8), 1.5], [bt(10), 2.0], [bt(12), 2.5], [bt(16), 3], [bt(20), 3.5], [bt(56), 9.5], [bt(60), 10.3], [bt(64), 11], [bt(100), CUE.asm + EXT], [bt(112), IMP], [DURATION, FILM_END]];
  const warpLong = (t) => { let i = 0; while (i < WP.length - 2 && t >= WP[i + 1][0]) i++; const a = WP[i], b = WP[i + 1]; return a[1] + (t - a[0]) * (b[1] - a[1]) / (b[0] - a[0]); };
  const warp = LONG ? warpLong : warp30;
  return { update, text, blur, prepare, warp, duration: DURATION };
}
