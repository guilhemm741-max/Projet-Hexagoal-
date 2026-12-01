// Plan final commun aux deux films : logo officiel, signature, championnats, appel à l'action.
import * as THREE from 'three';
import { W, H, RES, E, seg, clamp, lerp, txt, measure, loadTex, makeSprites, rng, LEAGUE_CSS } from './common.js';

export async function buildEndcard(opts = {}) {
  const scene = new THREE.Scene();
  const cam = new THREE.OrthographicCamera(-W / 2, W / 2, H / 2, -H / 2, -100, 100);
  const logoTex = await loadTex(`${RES}logo/logo-hexagoal-tv.png`);
  logoTex.generateMipmaps = false; logoTex.minFilter = THREE.LinearFilter;

  const bg = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.ShaderMaterial({
    uniforms: { uT: { value: 0 }, uIn: { value: 1 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `precision highp float; uniform float uT,uIn; varying vec2 vUv;
      float hexd(vec2 p){ p=abs(p); return max(p.x*.866+p.y*.5,p.y); }
      float hexgrid(vec2 p){ vec2 s=vec2(1.,1.732); vec2 a=mod(p,s)-s*.5; vec2 b=mod(p-s*.5,s)-s*.5; vec2 g=dot(a,a)<dot(b,b)?a:b; return hexd(g.yx); }
      void main(){
        vec2 p=(vUv-.5)*vec2(1.7778,1.);
        // projecteur zénithal, comme sur la fiche App Store
        vec2 q=p-vec2(0.,.62); float ang=abs(q.x)/max(-q.y,.001); float cone=smoothstep(.62,.0,ang)*smoothstep(1.5,.0,-q.y)*step(q.y,0.);
        float core=exp(-dot(p-vec2(0.,.12),p-vec2(0.,.12))*3.2);
        vec3 c=vec3(.002,.004,.012);
        c+=vec3(.012,.035,.11)*core*core*uIn;
        c+=vec3(.05,.1,.22)*cone*cone*.5*uIn;
        float h=hexgrid(p*9.+vec2(0.,uT*.02)); float line=smoothstep(.47,.5,h);
        float m=exp(-dot(p,p)*1.6);
        c+=vec3(.05,.09,.2)*line*.22*m*uIn;
        gl_FragColor=vec4(c,1.);
      }`, depthTest: false, depthWrite: false }));
  bg.renderOrder = 0; scene.add(bg);

  const LW = opts.logoWidth || 900, LH = LW * 246 / 880;
  const logo = new THREE.Mesh(new THREE.PlaneGeometry(LW, LH), new THREE.ShaderMaterial({
    uniforms: { uMap: { value: logoTex }, uWipe: { value: 0 }, uGlint: { value: -1 }, uGain: { value: 1 }, uEmb: { value: 1 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `precision highp float; uniform sampler2D uMap; uniform float uWipe,uGlint,uGain,uEmb; varying vec2 vUv;
      void main(){ vec4 t=texture2D(uMap,vUv);
        float sx=vUv.x-(vUv.y-.5)*.085;                    // axe incliné comme l'italique du logotype
        float emb=(1.-smoothstep(.205,.22,sx))*uEmb;
        float edge=mix(.2,1.12,uWipe);
        float word=1.-smoothstep(edge-.035,edge,sx);
        float m=max(emb,word*step(.2,sx+.02));
        float lead=exp(-pow((sx-edge+.02)/.03,2.))*step(.001,uWipe)*step(uWipe,.999);
        float gl=exp(-pow((sx-uGlint)/.06,2.));
        vec3 c=t.rgb*uGain*(1.+gl*1.6+lead*2.5);
        gl_FragColor=vec4(c,t.a*m*smoothstep(.9985,.994,vUv.x)*smoothstep(.0015,.006,vUv.x));
      }`, transparent: true, depthTest: false, depthWrite: false }));
  logo.renderOrder = 2; scene.add(logo);

  // poussières dans le faisceau
  const R = rng(77); const dust = [];
  for (let i = 0; i < 70; i++) dust.push({ pos: [(R() - 0.5) * 1500, (R() - 0.5) * 1000, 0], size: 3 + R() * R() * 22, seed: R(), col: [0.5, 0.7, 1] });
  const dustM = makeSprites(dust, 'plane', `void main(){ float h=hex((vUv-.5)*2.); float a=smoothstep(1.,.86,h)*(.35+.65*smoothstep(.55,1.,h));
      float tw=.5+.5*sin(uTime*(.6+vPar.z*1.3)+vPar.z*40.); gl_FragColor=vec4(vCol*a*.05*tw*uGain,1.); }`);
  dustM.renderOrder = 1; scene.add(dustM);

  const embLocalX = (-0.5 + 0.108) * LW;
  const LOGO_Y = opts.logoY ?? 150;

  function update(t) { // t = temps local depuis l'impact
    const k = E.expo(seg(t, 0.0, 0.9));
    const s = lerp(3.3, 1, k) * (1 + 0.025 * seg(t, 0.9, 8));
    logo.scale.setScalar(s);
    logo.position.set(-embLocalX * s * (1 - k), lerp(0, LOGO_Y, k), 0);
    const u = logo.material.uniforms;
    u.uWipe.value = E.io3(seg(t, 0.35, 1.15));
    u.uGlint.value = t < 4.5 ? lerp(-0.2, 1.3, E.io3(seg(t, 1.9, 2.9))) : lerp(-0.2, 1.3, E.io3(seg(t, 5.2, 6.3)));
    u.uGain.value = 1 + 1.2 * Math.exp(-t * 5);
    bg.material.uniforms.uT.value = t; bg.material.uniforms.uIn.value = 0.35 + 0.65 * seg(t, 0, 1.2);
    dustM.material.uniforms.uTime.value = t; dustM.material.uniforms.uGain.value = seg(t, 0.2, 1.5);
    dustM.position.y = t * 6;
  }

  function text(t, ctx) {
    const cx = W / 2;
    const y1 = opts.tagY ?? 628;
    txt(ctx, 'Tout le football français.', cx, y1, { size: 58, weight: 700, stretch: 100, align: 'center', track: -0.5, reveal: seg(t, 1.45, 2.05) });
    const g = ctx.createLinearGradient(cx - 330, 0, cx + 330, 0); g.addColorStop(0, '#e9f1ff'); g.addColorStop(0.45, '#8db6ff'); g.addColorStop(1, '#3d8bff');
    txt(ctx, 'Une seule destination.', cx, y1 + 70, { size: 58, weight: 700, stretch: 100, align: 'center', track: -0.5, color: g, reveal: seg(t, 1.7, 2.3) });
    // championnats
    const a = E.out3(seg(t, 2.5, 3.1)); const yl = y1 + 152;
    if (a > 0) {
      const o = { size: 22, weight: 600, stretch: 112, track: 7 };
      const labels = ['LIGUE 1', 'LIGUE 2', 'LIGUE 3']; const ws = labels.map((s) => measure(ctx, s, o)); const gap = 74;
      let x = cx - (ws.reduce((p, c) => p + c, 0) + gap * 2 + 3 * 22) / 2;
      labels.forEach((s, i) => {
        const ai = E.out3(seg(t, 2.5 + i * 0.12, 3.0 + i * 0.12));
        ctx.save(); ctx.globalAlpha = ai; ctx.fillStyle = LEAGUE_CSS[i]; ctx.beginPath(); ctx.arc(x + 5, yl - 8, 5, 0, 7); ctx.fill(); ctx.restore();
        txt(ctx, s, x + 22, yl, { ...o, color: '#c9d3e6', alpha: ai }); x += 22 + ws[i] + gap;
      });
    }
    // appel à l'action
    const c = E.out5(seg(t, 3.2, 3.9)); const yc = y1 + 232;
    if (c > 0) {
      const label = opts.cta || 'TÉLÉCHARGEZ L’APPLICATION'; const o = { size: 21, weight: 800, stretch: 112, track: 3.5 };
      const tw = measure(ctx, label, o); const pw = tw + 84, ph = 62;
      ctx.save(); ctx.globalAlpha = c; ctx.translate(cx, yc + (1 - c) * 18);
      ctx.fillStyle = '#c8f53a'; ctx.beginPath(); ctx.roundRect(-pw / 2, -ph / 2, pw, ph, ph / 2); ctx.fill(); ctx.restore();
      txt(ctx, label, cx + 1.5, yc + 7.5 + (1 - c) * 18, { ...o, align: 'center', color: '#06101f', alpha: c });
    }
    if (opts.legal) txt(ctx, opts.legal, cx, 1012, { size: 17, weight: 500, stretch: 100, family: 'Inter', align: 'center', color: '#8f9bb3', alpha: seg(t, 3.4, 4) });
  }
  return { scene, cam, update, text };
}
