import * as THREE from 'three';
import { tierProfile, roofProfile, undersideAt, REAR_WALL } from '../stadium/profile.js';

/**
 * Modèle 3D procédural construit à partir du layout. Sert de repli lorsque
 * le GLB remodélisé (Blender) n'est pas disponible, et produit exactement la
 * même géométrie que blender/build_stadium.py.
 *
 * Chaque maillage porte userData.tribune (id) et userData.kind
 * ('stand' | 'roof' | 'column' | 'glass' | 'boards' | 'pitch' | ...)
 * pour la sélection et l'analyse des obstacles visuels.
 */

const UP = new THREE.Vector3(0, 1, 0);

export function createMaterials() {
  return {
    concrete: new THREE.MeshStandardMaterial({ color: 0xb8b5ad, roughness: 0.92 }),
    concreteDark: new THREE.MeshStandardMaterial({ color: 0x8e8b84, roughness: 0.95 }),
    stairs: new THREE.MeshStandardMaterial({ color: 0xd6d2c4, roughness: 0.9 }),
    vomitory: new THREE.MeshStandardMaterial({ color: 0x1b1c1f, roughness: 1 }),
    roof: new THREE.MeshStandardMaterial({ color: 0xe4e7ea, roughness: 0.55, metalness: 0.35, side: THREE.DoubleSide }),
    steel: new THREE.MeshStandardMaterial({ color: 0xd0d4d8, roughness: 0.4, metalness: 0.6 }),
    glass: new THREE.MeshStandardMaterial({ color: 0x9fc3d8, roughness: 0.05, metalness: 0.1, transparent: true, opacity: 0.28, depthWrite: false, side: THREE.DoubleSide }),
    facade: new THREE.MeshStandardMaterial({ color: 0x5c6670, roughness: 0.8 }),
    ground: new THREE.MeshStandardMaterial({ color: 0x3d4a3a, roughness: 1 }),
    white: new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.4 }),
  };
}

function frameMatrix(frame) {
  const n = new THREE.Vector3(...frame.n);
  const w = new THREE.Vector3().crossVectors(n, UP);
  return new THREE.Matrix4().makeBasis(n, UP, w).setPosition(...frame.origin);
}

/** Extrude un profil (v,h) sur la longueur de la tribune (u de -L/2 à +L/2). */
function extrudeProfile(points, length, frame) {
  const shape = new THREE.Shape(points.map(([v, h]) => new THREE.Vector2(v, h)));
  const geo = new THREE.ExtrudeGeometry(shape, { depth: length, bevelEnabled: false, curveSegments: 1 });
  geo.translate(0, 0, -length / 2);
  geo.applyMatrix4(frameMatrix(frame));
  geo.computeVertexNormals();
  return geo;
}

/** Boîte définie en coordonnées locales de tribune (u, v, h). */
function localBox(frame, u0, u1, v0, v1, h0, h1) {
  const m = frameMatrix(frame);
  // Dans la base (n, up, w) : x = v, y = h, z = -u * (w·t)
  const t = new THREE.Vector3(...frame.t);
  const w = new THREE.Vector3().crossVectors(new THREE.Vector3(...frame.n), UP);
  const sign = Math.sign(w.dot(t)) || 1;
  const cz = sign * (u0 + u1) / 2;
  const box = new THREE.Matrix4().compose(
    new THREE.Vector3((v0 + v1) / 2, (h0 + h1) / 2, cz),
    new THREE.Quaternion(),
    new THREE.Vector3(Math.max(v1 - v0, 0.01), Math.max(h1 - h0, 0.01), Math.max(Math.abs(u1 - u0), 0.01)),
  );
  return m.multiply(box);
}

function tag(obj, data) {
  obj.userData = { ...obj.userData, ...data };
  return obj;
}

function instancedBoxes(matrices, material, data) {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), material, matrices.length);
  matrices.forEach((m, i) => mesh.setMatrixAt(i, m));
  mesh.instanceMatrix.needsUpdate = true;
  mesh.computeBoundingSphere();
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return tag(mesh, data);
}

export function buildTribune(t, mats) {
  const group = tag(new THREE.Group(), { tribune: t.id, kind: 'tribune' });
  group.name = `Tribune_${t.id}`;
  // Matériau propre à la tribune (surbrillance au survol / sélection)
  const standMat = mats.concrete.clone();
  group.userData.highlightMaterials = [standMat];

  const stairs = [];
  const vomBoxes = [];
  const vomWalls = [];
  let maxBack = 0;
  let topH = 0;

  t.tiers.forEach((tier, ti) => {
    const geo = extrudeProfile(tierProfile(tier), tier.length, t.frame);
    const mesh = tag(new THREE.Mesh(geo, standMat), { tribune: t.id, kind: 'stand', tier: ti });
    mesh.name = `Gradins_${t.id}_${ti}`;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    group.add(mesh);
    const last = tier.rows[tier.rows.length - 1];
    maxBack = Math.max(maxBack, tier.vBack + REAR_WALL);
    topH = Math.max(topH, last.floor + tier.parapet);

    // Escaliers d'allée : une demi-marche intermédiaire par rang
    for (const [a0, a1] of tier.aisles) {
      tier.rows.forEach((r, i) => {
        const next = tier.rows[i + 1];
        if (!next) return;
        const mid = r.floor + (next.floor - r.floor) / 2;
        stairs.push(localBox(t.frame, a0 + 0.05, a1 - 0.05, r.vFront + r.tread / 2, r.vFront + r.tread, r.floor, mid));
      });
    }

    // Vomitoires : ouverture sombre + murets latéraux
    for (const vo of tier.vomitories) {
      const rf = tier.rows[vo.fromRow];
      const rt = tier.rows[vo.toRow];
      const v0 = rf.vFront;
      const v1 = rt.vFront + rt.tread;
      vomBoxes.push(localBox(t.frame, vo.u0, vo.u1, v0, v1, rf.floor - 0.3, rt.floor + 0.04));
      // Murets latéraux qui suivent la pente des gradins (garde-corps 0,9 m)
      for (let ri = vo.fromRow; ri <= vo.toRow; ri++) {
        const r = tier.rows[ri];
        const top = r.floor + 0.9;
        vomWalls.push(localBox(t.frame, vo.u0 - 0.15, vo.u0, r.vFront, r.vFront + r.tread, rf.floor - 0.3, top));
        vomWalls.push(localBox(t.frame, vo.u1, vo.u1 + 0.15, r.vFront, r.vFront + r.tread, rf.floor - 0.3, top));
      }
      vomWalls.push(localBox(t.frame, vo.u0 - 0.15, vo.u1 + 0.15, v1 - 0.2, v1, rt.floor + 0.04, rt.floor + 0.9));
    }

    // Garde-corps vitré à l'avant des niveaux supérieurs
    if (tier.upper) {
      const f = tier.rows[0];
      const glass = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), mats.glass);
      glass.applyMatrix4(localBox(t.frame, -tier.length / 2, tier.length / 2, f.vFront - 0.03, f.vFront + 0.03, f.floor, f.floor + 1.05));
      tag(glass, { tribune: t.id, kind: 'glass' });
      group.add(glass);
    }

    // Loges vitrées entre le haut du niveau bas et la sous-face du niveau supérieur
    const above = t.tiers[ti + 1];
    if (tier.boxes && above) {
      const v = tier.vBack + REAR_WALL;
      const h0 = last.floor + tier.parapet;
      const h1 = undersideAt(above, v);
      if (h1 - h0 > 1) {
        const glass = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), mats.glass);
        glass.applyMatrix4(localBox(t.frame, -tier.length / 2, tier.length / 2, v, v + 0.1, h0, h1));
        tag(glass, { tribune: t.id, kind: 'glass' });
        group.add(glass);
        const back = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), mats.facade);
        back.applyMatrix4(localBox(t.frame, -tier.length / 2, tier.length / 2, v + 4, v + 4.2, h0 - 0.2, h1));
        tag(back, { tribune: t.id, kind: 'stand' });
        group.add(back);
      }
    }
  });

  if (stairs.length) group.add(instancedBoxes(stairs, mats.stairs, { tribune: t.id, kind: 'stand' }));
  if (vomBoxes.length) group.add(instancedBoxes(vomBoxes, mats.vomitory, { tribune: t.id, kind: 'stand' }));
  if (vomWalls.length) group.add(instancedBoxes(vomWalls, standMat, { tribune: t.id, kind: 'stand' }));

  // Toit, façade arrière et poteaux
  const length = t.length ?? t.tiers[0]?.length ?? 50;
  if (t.roof) {
    const roof = tag(new THREE.Mesh(extrudeProfile(roofProfile(t.roof), length + 1, t.frame), mats.roof), { tribune: t.id, kind: 'roof' });
    roof.name = `Toit_${t.id}`;
    roof.castShadow = true;
    roof.receiveShadow = true;
    group.add(roof);
    topH = Math.max(topH, t.roof.backH);
    const colGeo = new THREE.CylinderGeometry(1, 1, 1, 12);
    const cols = new THREE.InstancedMesh(colGeo, mats.steel, t.roof.columns.length);
    const cr = t.roof.columnRadius;
    t.roof.columns.forEach((c, i) => {
      const m = localBox(t.frame, c.u - cr, c.u + cr, c.v - cr, c.v + cr, c.h0, c.h1);
      // Le cylindre unitaire a un rayon 1 et une hauteur 1 : on corrige l'échelle XZ
      m.multiply(new THREE.Matrix4().makeScale(0.5, 1, 0.5));
      cols.setMatrixAt(i, m);
    });
    cols.instanceMatrix.needsUpdate = true;
    cols.computeBoundingSphere();
    cols.castShadow = true;
    tag(cols, { tribune: t.id, kind: 'column' });
    cols.name = `Poteaux_${t.id}`;
    group.add(cols);
    maxBack = Math.max(maxBack, t.roof.backV);
  }
  const facade = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), mats.facade);
  facade.applyMatrix4(localBox(t.frame, -length / 2, length / 2, maxBack + 0.3, maxBack + 0.7, 0, topH + 0.3));
  facade.castShadow = true;
  tag(facade, { tribune: t.id, kind: 'stand' });
  group.add(facade);
  // Pignons latéraux (fermeture des extrémités, sous le toit)
  return group;
}

function pitchTexture(layout) {
  const { length: L, width: W, runoff } = layout.pitch;
  const TL = L + 2 * runoff.ends;
  const TW = W + 2 * runoff.sides;
  const ppm = 16;
  const c = document.createElement('canvas');
  c.width = Math.round(TL * ppm);
  c.height = Math.round(TW * ppm);
  const g = c.getContext('2d');
  // Bandes de tonte
  const stripes = 18;
  const x0 = runoff.ends * ppm;
  const y0 = runoff.sides * ppm;
  g.fillStyle = '#2f7a35';
  g.fillRect(0, 0, c.width, c.height);
  for (let i = 0; i < stripes; i++) {
    g.fillStyle = i % 2 ? '#2f7d36' : '#3a8c3f';
    g.fillRect(x0 + (i * L * ppm) / stripes, 0, (L * ppm) / stripes + 1, c.height);
  }
  g.strokeStyle = 'rgba(255,255,255,0.95)';
  g.lineWidth = 0.12 * ppm;
  const X = (m) => x0 + m * ppm;
  const Y = (m) => y0 + m * ppm;
  g.strokeRect(X(0), Y(0), L * ppm, W * ppm);
  g.beginPath(); g.moveTo(X(L / 2), Y(0)); g.lineTo(X(L / 2), Y(W)); g.stroke();
  g.beginPath(); g.arc(X(L / 2), Y(W / 2), 9.15 * ppm, 0, Math.PI * 2); g.stroke();
  const dot = (x, y) => { g.beginPath(); g.arc(X(x), Y(y), 0.2 * ppm, 0, Math.PI * 2); g.fillStyle = '#fff'; g.fill(); };
  dot(L / 2, W / 2);
  for (const side of [0, 1]) {
    const dir = side ? -1 : 1;
    const gx = side ? L : 0;
    g.strokeRect(X(side ? L - 16.5 : 0), Y(W / 2 - 20.16), 16.5 * ppm, 40.32 * ppm);
    g.strokeRect(X(side ? L - 5.5 : 0), Y(W / 2 - 9.16), 5.5 * ppm, 18.32 * ppm);
    dot(gx + dir * 11, W / 2);
    const a = Math.acos(5.5 / 9.15);
    g.beginPath();
    if (side) g.arc(X(L - 11), Y(W / 2), 9.15 * ppm, Math.PI - a, Math.PI + a);
    else g.arc(X(11), Y(W / 2), 9.15 * ppm, -a, a);
    g.stroke();
  }
  for (const [cx, cy, s, e] of [[0, 0, 0, 0.5], [L, 0, 0.5, 1], [L, W, 1, 1.5], [0, W, 1.5, 2]]) {
    g.beginPath(); g.arc(X(cx), Y(cy), 1 * ppm, s * Math.PI, e * Math.PI); g.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return { tex, TL, TW };
}

function boardsTexture(text = 'HEXAGOAL', colors = ['#0b3d91', '#d7263d', '#111', '#0a7a3d']) {
  const c = document.createElement('canvas');
  c.width = 1024; c.height = 64;
  const g = c.getContext('2d');
  for (let i = 0; i < 4; i++) {
    const bg = new THREE.Color(colors[i % colors.length]);
    g.fillStyle = colors[i % colors.length];
    g.fillRect(i * 256, 0, 256, 64);
    g.fillStyle = bg.r * 0.3 + bg.g * 0.59 + bg.b * 0.11 > 0.6 ? '#111' : '#fff';
    g.font = `bold ${text.length > 14 ? 24 : 34}px system-ui, sans-serif`;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(text, i * 256 + 128, 34, 240);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  return tex;
}

/** Terrain, panneaux publicitaires, buts, pylônes d'éclairage, sol. */
export function buildSurroundings(layout, mats) {
  const group = new THREE.Group();
  group.name = 'Abords';
  const { length: L, width: W, runoff } = layout.pitch;
  const { tex, TL, TW } = pitchTexture(layout);
  const pitch = new THREE.Mesh(new THREE.PlaneGeometry(TL, TW), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95 }));
  pitch.rotation.x = -Math.PI / 2;
  pitch.receiveShadow = true;
  tag(pitch, { kind: 'pitch' });
  pitch.name = 'Pelouse';
  group.add(pitch);

  const ground = new THREE.Mesh(new THREE.CircleGeometry(1500, 64), mats.ground);
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -0.15;
  ground.receiveShadow = true;
  tag(ground, { kind: 'ground' });
  group.add(ground);

  if (layout.boards !== false) {
    const btex = boardsTexture();
    const mk = (len, x, z, rotY) => {
      const t = btex.clone();
      t.needsUpdate = true;
      t.repeat.set(len / 24, 1);
      const m = new THREE.Mesh(new THREE.BoxGeometry(len, 0.9, 0.15), [
        mats.concreteDark, mats.concreteDark, mats.concreteDark, mats.concreteDark,
        new THREE.MeshStandardMaterial({ map: t, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: 0.35 }),
        mats.concreteDark,
      ]);
      m.position.set(x, 0.45, z);
      m.rotation.y = rotY;
      m.castShadow = true;
      tag(m, { kind: 'boards' });
      group.add(m);
    };
    const dz = W / 2 + Math.min(4, runoff.sides - 1.5);
    const dx = L / 2 + Math.min(4.5, runoff.ends - 1.5);
    mk(L * 0.9, 0, dz, Math.PI);
    mk(L * 0.9, 0, -dz, 0);
    mk(W * 0.7, dx, 0, -Math.PI / 2);
    mk(W * 0.7, -dx, 0, Math.PI / 2);
  }

  // Buts
  for (const s of [-1, 1]) {
    const goal = new THREE.Group();
    const post = new THREE.CylinderGeometry(0.06, 0.06, 2.44, 10);
    for (const z of [-3.66, 3.66]) {
      const p = new THREE.Mesh(post, mats.white);
      p.position.set(0, 1.22, z);
      goal.add(p);
    }
    const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 7.44, 10), mats.white);
    bar.rotation.x = Math.PI / 2;
    bar.position.y = 2.44;
    goal.add(bar);
    const net = new THREE.Mesh(new THREE.BoxGeometry(2, 2.44, 7.32), new THREE.MeshStandardMaterial({ color: 0xffffff, transparent: true, opacity: 0.18, depthWrite: false }));
    net.position.set(s * 1, 1.22, 0);
    goal.add(net);
    goal.position.x = s * L / 2;
    goal.traverse((o) => { o.castShadow = true; tag(o, { kind: 'goal' }); });
    group.add(goal);
  }

  // Pylônes d'éclairage dans les angles
  if (layout.floodlights !== false) {
    const mastGeo = new THREE.CylinderGeometry(0.5, 0.9, 1, 10);
    const headMat = new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xfff6d8, emissiveIntensity: 0.8 });
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      const x = sx * (L / 2 + runoff.ends + 24);
      const z = sz * (W / 2 + runoff.sides + 24);
      const h = 48;
      const mast = new THREE.Mesh(mastGeo, mats.steel);
      mast.scale.y = h;
      mast.position.set(x, h / 2, z);
      mast.castShadow = true;
      tag(mast, { kind: 'mast' });
      const head = new THREE.Mesh(new THREE.BoxGeometry(8, 5, 1), headMat);
      head.position.set(x, h + 2, z);
      head.lookAt(0, 0, 0);
      tag(head, { kind: 'mast' });
      group.add(mast, head);
    }
  }
  return group;
}

/** Construit le stade complet. */
export function buildProceduralStadium(layout) {
  const mats = createMaterials();
  const root = new THREE.Group();
  root.name = `Stade_${layout.id}`;
  root.add(buildSurroundings(layout, mats));
  for (const t of layout.tribunes) {
    if (t.tiers?.length) root.add(buildTribune(t, mats));
  }
  return root;
}

/** UV des panneaux : u le long du panneau (1 motif = 24 m), v sur la hauteur. */
function boardUVs(geo, pitchWidth) {
  const pos = geo.attributes.position;
  const uv = new Float32Array(pos.count * 2);
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const z = pos.getZ(i);
    // u croît vers la droite d'un spectateur qui regarde le panneau depuis la tribune opposée
    const u = Math.abs(z) > pitchWidth / 2 ? -Math.sign(z) * x : Math.sign(x) * z;
    uv[i * 2] = u / 24;
    uv[i * 2 + 1] = pos.getY(i) / 0.9;
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
}

/**
 * Prépare un modèle GLB (Blender) : ombres, tags tribune/kind depuis les extras,
 * matériaux de surbrillance par tribune.
 */
export function prepareModel(scene, layout) {
  const known = new Set(layout.tribunes.map((t) => t.id));
  scene.traverse((o) => {
    // Hérite des extras du parent (tribune, kind)
    const parent = o.parent?.userData ?? {};
    if (!o.userData.tribune && parent.tribune) o.userData.tribune = parent.tribune;
    if (!o.userData.kind && parent.kind && parent.kind !== 'tribune') o.userData.kind = parent.kind;
    const m = /^Tribune[_.]([^_.]+)$/.exec(o.name);
    if (m && known.has(m[1])) { o.userData.tribune = m[1]; o.userData.kind = 'tribune'; }
    if (o.isMesh) {
      o.castShadow = !['pitch', 'ground'].includes(o.userData.kind);
      o.receiveShadow = true;
      if (o.userData.kind === 'boards') {
        // Panneaux LED animés côté web (texture générée), quel que soit le matériau Blender
        const cc = layout.clubColors ?? [];
        const t = boardsTexture(layout.field?.boardText ?? layout.club ?? 'HEXAGOAL', [cc[0] ?? '#0b3d91', '#111', cc[1] ?? '#d7263d', '#111']);
        o.material = new THREE.MeshStandardMaterial({ map: t, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: 0.35 });
        boardUVs(o.geometry, layout.pitch.width);
      }
      const mat = Array.isArray(o.material) ? o.material[0] : o.material;
      if (mat?.transparent) mat.depthWrite = false;
    }
  });
  // Un matériau "béton" cloné par tribune pour la surbrillance
  scene.traverse((o) => {
    if (o.userData.kind !== 'tribune') return;
    const clones = new Map();
    o.userData.highlightMaterials = [];
    o.traverse((c) => {
      if (!c.isMesh || c.userData.kind !== 'stand' || Array.isArray(c.material)) return;
      if (!clones.has(c.material)) {
        const cl = c.material.clone();
        clones.set(c.material, cl);
        o.userData.highlightMaterials.push(cl);
      }
      c.material = clones.get(c.material);
    });
  });
  return scene;
}
