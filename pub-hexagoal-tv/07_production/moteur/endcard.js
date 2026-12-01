// Écran final commun aux films : logo, signature, championnats, prix, bouton.
// Le logo vient de la reconstruction à 4× (06_ressources/logo/reconstruction_logo.py) et n'est jamais recomposé.
import * as THREE from 'three';
import { W, H, RES, E, seg, clamp, lerp, smooth, txt, measure, loadTex, makeSprites, rng, LEAGUE_CSS } from './common.js';

// Prix : repris du site (« S'abonner dès 12,99 €/mois »). À VALIDER — modifiable ici ou par opts.price.
const PRICE = { lead: 'DÈS', amount: '12,99 €', unit: '/ MOIS*', note: '*Offre étudiante, sur justificatif. Offre standard : 19,99 €/mois avec engagement de 12 mois. Voir conditions sur Hexagoal TV.' };

export async function buildEndcard(opts = {}) {
  const scene = new THREE.Scene();
  const cam = new THREE.OrthographicCamera(-W / 2, W / 2, H / 2, -H / 2, -100, 100);
  const logoTex = await loadTex(`${RES}logo/logo-hexagoal-tv_4x.png`);   // mipmaps + filtrage anisotrope : bords nets à toutes les tailles
  const price = { ...PRICE, ...(opts.price || {}) };

  const bg = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.ShaderMaterial({
    uniforms: { uT: { value: 0 }, uIn: { value: 1 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `precision highp float; uniform float uT,uIn; varying vec2 vUv;
      float hexd(vec2 p){ p=abs(p); return max(p.x*.866+p.y*.5,p.y); }
      float hexgrid(vec2 p){ vec2 s=vec2(1.,1.732); vec2 a=mod(p,s)-s*.5; vec2 b=mod(p-s*.5,s)-s*.5; vec2 g=dot(a,a)<dot(b,b)?a:b; return hexd(g.yx); }
      void main(){
        vec2 p=(vUv-.5)*vec2(1.7778,1.);
        vec2 q=p-vec2(0.,.66); float ang=abs(q.x)/max(-q.y,.001); float cone=smoothstep(.5,.0,ang)*smoothstep(1.1,.0,-q.y)*step(q.y,0.);
        vec2 lc=(p-vec2(0.,.25))*vec2(.8,1.25); float core=exp(-dot(lc,lc)*3.6);   // lumière posée sur le logo
        vec3 c=vec3(.0015,.003,.009);
        c+=vec3(.007,.021,.070)*core*uIn;
        c+=vec3(.045,.09,.2)*cone*cone*.42*uIn;
        float h=hexgrid(p*9.+vec2(0.,uT*.015)); float line=smoothstep(.478,.5,h);
        c+=vec3(.05,.09,.2)*line*.13*exp(-dot(p,p)*2.2)*uIn;
        gl_FragColor=vec4(c,1.);
      }`, depthTest: false, depthWrite: false }));
  bg.renderOrder = 0; scene.add(bg);

  const LW = opts.logoWidth || 960, LH = LW * 246 / 880;
  const logo = new THREE.Mesh(new THREE.PlaneGeometry(LW, LH), new THREE.ShaderMaterial({
    uniforms: { uMap: { value: logoTex }, uWipe: { value: 0 }, uGlint: { value: -1 }, uGain: { value: 1 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `precision highp float; uniform sampler2D uMap; uniform float uWipe,uGlint,uGain; varying vec2 vUv;
      void main(){ vec4 t=texture2D(uMap,vUv);
        float sx=vUv.x-(vUv.y-.5)*.085;                    // axe incliné comme l'italique du logotype
        float emb=1.-smoothstep(.205,.22,sx);
        float edge=mix(.2,1.12,uWipe);
        float word=1.-smoothstep(edge-.03,edge,sx);
        float m=max(emb,word*step(.2,sx+.02));
        float gl=exp(-pow((sx-uGlint)/.045,2.));            // reflet fin qui traverse le logo
        vec3 c=t.rgb*uGain*(1.+gl*.55);
        gl_FragColor=vec4(c,t.a*m);
      }`, transparent: true, depthTest: false, depthWrite: false }));
  logo.renderOrder = 2; scene.add(logo);

  const R = rng(77); const dust = [];
  for (let i = 0; i < 46; i++) dust.push({ pos: [(R() - 0.5) * 1500, (R() - 0.5) * 1000, 0], size: 3 + R() * R() * 18, seed: R(), col: [0.5, 0.7, 1] });
  const dustM = makeSprites(dust, 'plane', `void main(){ float h=hex((vUv-.5)*2.); float a=smoothstep(1.,.86,h)*(.35+.65*smoothstep(.55,1.,h));
      float tw=.5+.5*sin(uTime*(.6+vPar.z*1.3)+vPar.z*40.); gl_FragColor=vec4(vCol*a*.03*tw*uGain,1.); }`);
  dustM.renderOrder = 1; scene.add(dustM);

  const embLocalX = (-0.5 + 0.108) * LW;
  const LOGO_Y = opts.logoY ?? 278;   // centre du logo à 262 px du haut

  function update(t) { // t = temps local depuis l'impact
    const k = E.expo(seg(t, 0.0, 0.95));
    const s = lerp(3.0, 1, k) * (1 + 0.018 * smooth(seg(t, 0.95, 8)));
    logo.scale.setScalar(s);
    logo.position.set(-embLocalX * s * (1 - k), lerp(0, LOGO_Y, k), 0);
    const u = logo.material.uniforms;
    u.uWipe.value = E.io3(seg(t, 0.4, 1.25));
    u.uGlint.value = t < 4.6 ? lerp(-0.2, 1.3, E.io3(seg(t, 1.7, 2.9))) : lerp(-0.2, 1.3, E.io3(seg(t, 5.6, 6.9)));
    u.uGain.value = 1 + 0.5 * Math.exp(-t * 6);
    bg.material.uniforms.uT.value = t; bg.material.uniforms.uIn.value = 0.3 + 0.7 * smooth(seg(t, 0, 1.4));
    dustM.material.uniforms.uTime.value = t; dustM.material.uniforms.uGain.value = seg(t, 0.2, 1.5);
    dustM.position.y = t * 5;
  }

  // apparition douce : fondu + légère montée (même langage que les titres des séquences de football)
  const soft = (t, t0, d = 0.55) => { const a = E.out3(seg(t, t0, t0 + d)); return { alpha: a, dy: (1 - a) * 14 }; };

  function text(t, ctx) {
    const cx = W / 2;
    let a = soft(t, 1.35); txt(ctx, 'Tout le football français.', cx, 500 + a.dy, { size: 50, weight: 700, stretch: 100, align: 'center', track: -0.3, alpha: a.alpha });
    a = soft(t, 1.6);
    const g = ctx.createLinearGradient(cx - 290, 0, cx + 290, 0); g.addColorStop(0, '#e9f1ff'); g.addColorStop(0.45, '#8db6ff'); g.addColorStop(1, '#3d8bff');
    txt(ctx, 'Une seule destination.', cx, 562 + a.dy, { size: 50, weight: 700, stretch: 100, align: 'center', track: -0.3, color: g, alpha: a.alpha });
    {
      const o = { size: 18, weight: 600, stretch: 112, track: 6 }; const labels = ['LIGUE 1', 'LIGUE 2', 'LIGUE 3']; const ws = labels.map((s) => measure(ctx, s, o)); const gap = 60;
      let x = cx - (ws.reduce((p, c) => p + c, 0) + gap * 2 + 3 * 18) / 2;
      labels.forEach((s, i) => { const b = soft(t, 2.3 + i * 0.1, 0.5);
        ctx.save(); ctx.globalAlpha = b.alpha; ctx.fillStyle = LEAGUE_CSS[i]; ctx.beginPath(); ctx.arc(x + 4, 622 - 6.5, 4, 0, 7); ctx.fill(); ctx.restore();
        txt(ctx, s, x + 18, 622, { ...o, color: '#aab6cf', alpha: b.alpha }); x += 18 + ws[i] + gap; });
    }
    a = soft(t, 2.75, 0.6); ctx.save(); ctx.globalAlpha = a.alpha * 0.5; ctx.fillStyle = '#5d6f92'; const lw = 220 * E.out5(seg(t, 2.75, 3.5)); ctx.fillRect(cx - lw / 2, 668, lw, 1.5); ctx.restore();
    // prix : lisible d'emblée, sans concurrencer le logo
    a = soft(t, 2.9, 0.6);
    {
      const big = { size: 78, weight: 800, stretch: 125, track: -1.5 }, sm = { size: 25, weight: 700, stretch: 112, track: 4 };
      const w0 = measure(ctx, price.lead, sm), w1 = measure(ctx, price.amount, big), w2 = measure(ctx, price.unit, sm); const tot = w0 + 20 + w1 + 16 + w2; let x = cx - tot / 2; const y = 770 + a.dy;
      txt(ctx, price.lead, x, y - 30, { ...sm, color: '#c3cde0', alpha: a.alpha }); x += w0 + 20;
      txt(ctx, price.amount, x, y, { ...big, color: '#ffffff', alpha: a.alpha }); x += w1 + 16;
      txt(ctx, price.unit, x, y, { ...sm, color: '#c3cde0', alpha: a.alpha });
    }
    // bouton
    a = soft(t, 3.35, 0.6);
    if (a.alpha > 0) {
      const label = opts.cta || 'TÉLÉCHARGER L’APPLICATION'; const o = { size: 21, weight: 800, stretch: 112, track: 3.2 };
      const tw = measure(ctx, label, o); const ic = 34, pw = tw + ic + 86, ph = 66, yc = 872 + a.dy;
      ctx.save(); ctx.globalAlpha = a.alpha; ctx.translate(cx, yc);
      ctx.shadowColor = 'rgba(200,245,58,0.32)'; ctx.shadowBlur = 34; ctx.fillStyle = '#c8f53a'; ctx.beginPath(); ctx.roundRect(-pw / 2, -ph / 2, pw, ph, ph / 2); ctx.fill();
      ctx.shadowColor = 'transparent'; const gr = ctx.createLinearGradient(0, -ph / 2, 0, ph / 2); gr.addColorStop(0, 'rgba(255,255,255,0.22)'); gr.addColorStop(0.5, 'rgba(255,255,255,0)'); ctx.fillStyle = gr; ctx.beginPath(); ctx.roundRect(-pw / 2, -ph / 2, pw, ph, ph / 2); ctx.fill();
      const ix = -pw / 2 + 46; ctx.strokeStyle = '#06101f'; ctx.lineWidth = 3; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.beginPath(); ctx.moveTo(ix, -11); ctx.lineTo(ix, 6); ctx.moveTo(ix - 7, -1); ctx.lineTo(ix, 6); ctx.lineTo(ix + 7, -1); ctx.moveTo(ix - 10, 12); ctx.lineTo(ix + 10, 12); ctx.stroke();
      ctx.restore();
      txt(ctx, label, cx - pw / 2 + 46 + ic - 6, yc + 7.5, { ...o, color: '#06101f', alpha: a.alpha });
    }
    const note = opts.legal || price.note;
    if (note) txt(ctx, note, cx, 1012, { size: 19, weight: 500, stretch: 100, family: 'Inter', align: 'center', color: '#8793ad', alpha: E.out3(seg(t, 3.7, 4.4)) });
  }
  return { scene, cam, update, text };
}
