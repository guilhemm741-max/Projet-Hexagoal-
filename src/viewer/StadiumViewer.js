import * as THREE from 'three';
import { loadStadium } from '../stadium/loadStadium.js';
import { SeatIndex } from '../stadium/seatIndex.js';
import { buildProceduralStadium, buildSurroundings, createMaterials, prepareModel } from './proceduralModel.js';
import { SeatLayer } from './SeatLayer.js';
import { CameraRig } from './CameraRig.js';

const OBSTACLE_LABELS = {
  column: 'poteau de toiture',
  roof: 'toit',
  stand: 'tribune / niveau supérieur',
  boards: 'panneaux publicitaires',
  mast: 'pylône',
};

/**
 * Visualiseur 3D de stade, intégrable dans n'importe quelle page :
 *
 *   const viewer = new StadiumViewer(container);
 *   await viewer.load(entry);              // entrée de stadiums/index.json
 *   viewer.selectSeat('S/S3/K/12');        // tribune/bloc/rang/numéro
 *   viewer.addEventListener('seat', (e) => console.log(e.detail));
 *
 * Événements : 'seat', 'tribune', 'block', 'mode', 'loading', 'loaded'.
 */
export class StadiumViewer extends EventTarget {
  constructor(container, options = {}) {
    super();
    this.container = container;
    this.options = { crowd: false, crowdRate: 0.85, ...options };

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.domElement.className = 'stadium-canvas';
    container.appendChild(renderer.domElement);
    this.renderer = renderer;

    this.scene = new THREE.Scene();
    this.scene.background = skyTexture();
    this.scene.fog = new THREE.Fog(0xc9dcec, 300, 1400);

    this.camera = new THREE.PerspectiveCamera(45, container.clientWidth / container.clientHeight, 0.05, 2000);
    this.camera.position.set(180, 140, 220);
    this.rig = new CameraRig(this.camera, renderer.domElement);
    this.rig.setOverviewFor(200);
    this.rig.addEventListener('change', () => this.requestRender());
    this.rig.addEventListener('mode', (e) => {
      if (this.marker) this.marker.visible = e.detail === 'orbit' && Boolean(this.selected);
      this.dispatchEvent(new CustomEvent('mode', { detail: e.detail }));
    });

    this._setupLights();
    this.root = new THREE.Group();
    this.scene.add(this.root);
    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
    this.selected = null;
    this.hoverTribune = null;
    this.selectedTribune = null;
    this.selectedBlock = null;
    this._needsRender = true;
    this._timer = new THREE.Timer();

    this._bindPointer();
    this._resizeObserver = new ResizeObserver(() => this.resize());
    this._resizeObserver.observe(container);
    renderer.setAnimationLoop(() => this._tick());
  }

  _setupLights() {
    const hemi = new THREE.HemisphereLight(0xe6f0ff, 0x4a5a44, 1.25);
    this.scene.add(hemi);
    const sun = new THREE.DirectionalLight(0xfff2dc, 2.4);
    sun.position.set(-120, 180, 90);
    sun.castShadow = true;
    sun.shadow.mapSize.set(4096, 4096);
    const s = 150;
    Object.assign(sun.shadow.camera, { left: -s, right: s, top: s, bottom: -s, near: 10, far: 500 });
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.04;
    this.scene.add(sun);
    this.sun = sun;
  }

  requestRender() { this._needsRender = true; }

  _tick() {
    this._timer.update();
    const dt = Math.min(this._timer.getDelta(), 0.1);
    const moved = this.rig.update(dt);
    if (moved || this._needsRender) {
      this._needsRender = false;
      this.renderer.render(this.scene, this.camera);
    }
  }

  resize() {
    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (!w || !h) return;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
    this.requestRender();
  }

  /** Charge (ou remplace) le stade affiché sans recharger la page. */
  async load(entry) {
    this.dispatchEvent(new CustomEvent('loading', { detail: entry }));
    const { layout, model } = await loadStadium(entry, {
      onProgress: (p) => this.dispatchEvent(new CustomEvent('progress', { detail: p })),
    });
    this._clear();
    this.entry = entry;
    this.layout = layout;
    this.index = new SeatIndex(layout);

    if (model) {
      prepareModel(model, layout);
      this.root.add(model);
      this.modelSource = 'glb';
      // Un GLB importé sans abords (terrain) : on complète avec le terrain procédural
      let hasPitch = false;
      model.traverse((o) => { if (o.userData.kind === 'pitch') hasPitch = true; });
      if (!hasPitch) this.root.add(buildSurroundings(layout, createMaterials()));
    } else if (layout.version === 2) {
      // Stade réel sans GLB disponible : terrain + sièges seulement (la structure vient de Blender)
      this.root.add(buildSurroundings(layout, createMaterials()));
      this.modelSource = 'seats-only';
    } else {
      this.root.add(buildProceduralStadium(layout));
      this.modelSource = 'procedural';
    }

    // Rendus photoréalistes pré-calculés (facultatifs) : stadiums/<id>/vues/manifest.json
    this.photoViews = [];
    if (entry.layout) {
      const dir = entry.layout.replace(/[^/]+$/, '');
      try {
        const res = await fetch((import.meta.env?.BASE_URL ?? '/') + dir + 'vues/manifest.json');
        if (res.ok) {
          const m = await res.json();
          this.photoViews = m.views.map((v) => ({ ...v, url: (import.meta.env?.BASE_URL ?? '/') + dir + v.file,
            thumbUrl: (import.meta.env?.BASE_URL ?? '/') + dir + v.thumb }));
        }
      } catch { /* pas de rendus pour ce stade */ }
    }

    this.seats = new SeatLayer(this.index);
    this.root.add(this.seats.group);
    if (this.options.crowd) this.seats.setCrowd(true, this.options.crowdRate);

    this.marker = createMarker();
    this.marker.visible = false;
    this.root.add(this.marker);

    this.root.updateMatrixWorld(true);
    this.obstacles = [];
    this.tribuneGroups = new Map();
    this.root.traverse((o) => {
      if (o.userData.kind === 'tribune' && o.userData.tribune) this.tribuneGroups.set(o.userData.tribune, o);
      if ((o.isMesh || o.isInstancedMesh) && OBSTACLE_LABELS[o.userData.kind]) this.obstacles.push(o);
    });

    // Cadrage de la vue générale sur l'emprise des places
    const box = this.seats.mesh.boundingBox.clone().union(new THREE.Box3(
      new THREE.Vector3(-layout.pitch.length / 2, 0, -layout.pitch.width / 2),
      new THREE.Vector3(layout.pitch.length / 2, 0, layout.pitch.width / 2)));
    const radius = THREE.MathUtils.clamp(box.getSize(new THREE.Vector3()).length() * 0.62, 70, 260);
    this.rig.setOverviewFor(radius);
    this.rig.savedOrbit = null;
    this.rig.overview(this.rig.mode === 'seat' ? 1.2 : 0.01);
    this.requestRender();
    this.dispatchEvent(new CustomEvent('loaded', { detail: { layout, source: this.modelSource } }));
    return layout;
  }

  _clear() {
    this.selected = null;
    this.selectedTribune = null;
    this.selectedBlock = null;
    this.hoverTribune = null;
    this.seats?.dispose();
    this.root.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
      mats.forEach((m) => { m.map?.dispose(); m.dispose(); });
    });
    this.root.clear();
  }

  // --- Sélection -----------------------------------------------------------

  selectTribune(id, { frame = true } = {}) {
    const t = this.index?.tribune(id);
    if (!t) return;
    this.selectedTribune = id;
    this.selectedBlock = null;
    this.seats.setFocus(id, null);
    this._highlightTribunes();
    if (frame) this._frameSeats(this.index.seats.filter((s) => s.tribune === id), t, 1.0);
    this.dispatchEvent(new CustomEvent('tribune', { detail: t }));
    this.requestRender();
  }

  selectBlock(tribuneId, blockId, { frame = true } = {}) {
    const b = this.index?.block(tribuneId, blockId);
    if (!b) return;
    this.selectedTribune = tribuneId;
    this.selectedBlock = blockId;
    this.seats.setFocus(tribuneId, blockId);
    this._highlightTribunes();
    const t = this.index.tribune(tribuneId);
    if (frame) this._frameSeats(this.index.seats.filter((s) => s.tribune === tribuneId && s.block === blockId), t, 0.55);
    this.dispatchEvent(new CustomEvent('block', { detail: { tribune: t, block: b } }));
    this.requestRender();
  }

  _frameSeats(seats, t, scale) {
    if (!seats.length) return;
    const box = new THREE.Box3();
    seats.forEach((s) => box.expandByPoint(new THREE.Vector3(...s.p)));
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3()).length();
    const dist = Math.max(25, size * 1.1 * scale + 20);
    this.rig.frame(center.toArray(), t.frame.facing, dist, dist * 0.35);
  }

  /**
   * Sélectionne une place et place la caméra à la hauteur des yeux du
   * spectateur, orientée vers le terrain.
   * @param {string|{tribune,block,row,seat}} ref
   */
  selectSeat(ref, { view = true } = {}) {
    if (!this.index) return null;
    const seat = typeof ref === 'string' ? this.index.get(ref) : (ref?.key ? this.index.get(ref.key) : this.index.find(ref));
    if (!seat) return null;
    this.selected = seat;
    this.selectedTribune = seat.tribune;
    this.selectedBlock = seat.block;
    this.seats.focusTribune = seat.tribune;
    this.seats.focusBlock = seat.block;
    this.seats.select(seat);
    this._highlightTribunes();
    this.marker.position.set(...seat.p);
    this.marker.visible = !view && this.rig.mode === 'orbit';
    if (view) this.rig.toSeat(this.index.eye(seat), this.lookTargetFor(seat));
    const info = this.seatInfo(seat);
    this.dispatchEvent(new CustomEvent('seat', { detail: info }));
    // Analyse des obstacles juste après (laisse l'interface se mettre à jour)
    clearTimeout(this._analysisTimer);
    this._analysisTimer = setTimeout(() => {
      if (this.selected !== seat) return;
      this.lastAnalysis = this.analyseView(seat);
      this.dispatchEvent(new CustomEvent('analysis', { detail: this.lastAnalysis }));
    }, 30);
    this.requestRender();
    return info;
  }

  /** Rendu photoréaliste pris depuis la place la plus proche de `seat` (ou null). */
  nearestPhoto(seat) {
    if (!this.photoViews?.length) return null;
    const e = this.index.eye(seat);
    let best = null;
    for (const v of this.photoViews) {
      const d = Math.hypot(v.eye[0] - e[0], v.eye[1] - e[1], v.eye[2] - e[2]);
      if (!best || d < best.distance) best = { ...v, distance: d };
    }
    return best;
  }

  /**
   * Point regardé depuis une place — même règle que les rendus Blender (blender/seat_cameras.py) :
   * centre du terrain ramené vers la place, regard relevé de 5° (terrain dans les 2/3 bas de l'image).
   */
  lookTargetFor(seat) {
    const e = this.index.eye(seat);
    const { length: L, width: W } = this.layout.pitch;
    const clamp = (v, m) => Math.max(-m, Math.min(m, v));
    const t = [clamp(e[0] * 0.3, L * 0.3), 0, clamp(e[2] * 0.15, W * 0.2)];
    const d = Math.hypot(t[0] - e[0], t[2] - e[2]);
    const pitch = Math.atan2(t[1] - e[1], d) + 5 * Math.PI / 180;
    t[1] = e[1] + Math.tan(pitch) * d;
    return t;
  }

  seatInfo(seat) {
    const eye = this.index.eye(seat);
    const { length: L, width: W } = this.layout.pitch;
    const dCenter = Math.hypot(eye[0], eye[2]);
    const dx = Math.max(0, Math.abs(eye[0]) - L / 2);
    const dz = Math.max(0, Math.abs(eye[2]) - W / 2);
    const dPitch = Math.hypot(dx, dz);
    const angle = Math.atan2(eye[1], dCenter) * 180 / Math.PI;
    const t = seat.tribuneRef;
    return {
      key: seat.key,
      tribune: { id: t.id, name: t.name },
      block: seat.block,
      tier: t.tiers?.[seat.blockRef.tier]?.name ?? null,
      row: seat.row,
      seat: seat.n,
      status: seat.status,
      position: seat.p,
      eye,
      distanceToCenter: dCenter,
      distanceToPitch: dPitch,
      eyeHeight: eye[1],
      viewAngle: angle,
      photo: this.nearestPhoto(seat),
    };
  }

  /**
   * Analyse des obstacles : lance des rayons depuis l'œil vers une grille
   * de points du terrain et mesure la part visible.
   */
  analyseView(seat) {
    const eye = new THREE.Vector3(...this.index.eye(seat));
    const { length: L, width: W } = this.layout.pitch;
    const nx = 13;
    const nz = 9;
    let visible = 0;
    const blockers = new Map();
    const target = new THREE.Vector3();
    const dir = new THREE.Vector3();
    for (let i = 0; i < nx; i++) {
      for (let j = 0; j < nz; j++) {
        target.set(-L / 2 + (L * i) / (nx - 1), 0.3, -W / 2 + (W * j) / (nz - 1));
        dir.subVectors(target, eye);
        const dist = dir.length();
        this.raycaster.set(eye, dir.normalize());
        this.raycaster.far = dist;
        const hit = this.raycaster.intersectObjects(this.obstacles, false).find((h) => h.distance > 0.35);
        if (!hit) visible++;
        else {
          const kind = hit.object.userData.kind;
          blockers.set(kind, (blockers.get(kind) ?? 0) + 1);
        }
      }
    }
    this.raycaster.far = Infinity;
    const total = nx * nz;
    const list = [...blockers.entries()].sort((a, b) => b[1] - a[1])
      .map(([kind, n]) => ({ kind, label: OBSTACLE_LABELS[kind] ?? kind, share: n / total }));
    return { key: seat.key, visibleShare: visible / total, obstacles: list };
  }

  overview() {
    this.rig.overview();
    if (this.marker && this.selected) {
      this.marker.position.set(...this.selected.p);
      this.marker.visible = true;
    }
    this.requestRender();
  }

  clearSelection() {
    this.selected = null;
    this.selectedTribune = null;
    this.selectedBlock = null;
    this.seats?.select(null);
    this.seats?.setFocus(null, null);
    if (this.marker) this.marker.visible = false;
    this._highlightTribunes();
    this.requestRender();
  }

  setCrowd(enabled) {
    this.options.crowd = enabled;
    this.seats?.setCrowd(enabled, this.options.crowdRate);
    this.requestRender();
  }

  setSeatFov(fov) { this.rig.setSeatFov(fov); }

  _highlightTribunes() {
    for (const [id, g] of this.tribuneGroups ?? []) {
      const on = id === this.selectedTribune;
      const hover = id === this.hoverTribune;
      for (const m of g.userData.highlightMaterials ?? []) {
        m.emissive?.setHex(on ? 0x2a3f66 : hover ? 0x3a3a22 : 0x000000);
      }
    }
  }

  // --- Interaction directe sur le modèle ----------------------------------

  _bindPointer() {
    const dom = this.renderer.domElement;
    let down = null;
    let lastHover = 0;
    dom.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY }; });
    dom.addEventListener('pointerup', (e) => {
      if (!down) return;
      const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
      down = null;
      if (moved > 5 || this.rig.animating || !this.index) return;
      this._click(e);
    });
    dom.addEventListener('pointermove', (e) => {
      if (this.rig.mode !== 'orbit' || down || !this.index) return;
      const now = performance.now();
      if (now - lastHover < 60) return;
      lastHover = now;
      const hit = this._pickStructure(e);
      const id = hit?.object.userData.tribune ?? null;
      if (id !== this.hoverTribune) {
        this.hoverTribune = id;
        dom.style.cursor = id ? 'pointer' : '';
        this._highlightTribunes();
        this.requestRender();
      }
    });
  }

  _setPointer(e) {
    const r = this.renderer.domElement.getBoundingClientRect();
    this.pointer.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    this.raycaster.setFromCamera(this.pointer, this.camera);
  }

  _pickStructure(e) {
    this._setPointer(e);
    const groups = [...(this.tribuneGroups?.values() ?? [])];
    return this.raycaster.intersectObjects(groups, true).find((h) => h.object.userData.tribune) ?? null;
  }

  _click(e) {
    this._setPointer(e);
    const seatHit = this.raycaster.intersectObject(this.seats.mesh, false)[0];
    const structHit = this._pickStructure(e);
    const seatFirst = seatHit && (!structHit || seatHit.distance <= structHit.distance + 0.3);
    if (seatFirst) {
      const seat = this.index.seats[seatHit.instanceId];
      // En vue générale lointaine, un clic sur les sièges sélectionne d'abord la tribune
      const far = this.rig.mode === 'orbit' && seatHit.distance > 90 && this.selectedTribune !== seat.tribune;
      if (far) this.selectTribune(seat.tribune);
      else this.selectSeat(seat.key);
      return;
    }
    if (structHit && this.rig.mode === 'orbit') this.selectTribune(structHit.object.userData.tribune);
  }

  dispose() {
    this.renderer.setAnimationLoop(null);
    this._resizeObserver.disconnect();
    this._clear();
    this.rig.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}

function createMarker() {
  const g = new THREE.Group();
  g.name = 'Repere_place';
  const mat = new THREE.MeshBasicMaterial({ color: 0xffd400, depthTest: false, transparent: true });
  const cone = new THREE.Mesh(new THREE.ConeGeometry(0.9, 2.2, 16), mat);
  cone.rotation.x = Math.PI;
  cone.position.y = 3.2;
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.45, 0.7, 24), mat);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.05;
  g.add(cone, ring);
  g.renderOrder = 10;
  g.traverse((o) => { o.renderOrder = 10; o.raycast = () => {}; });
  return g;
}

function skyTexture() {
  const c = document.createElement('canvas');
  c.width = 4; c.height = 256;
  const g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, '#6f9fd1');
  grad.addColorStop(0.55, '#bcd5ea');
  grad.addColorStop(1, '#e6eef4');
  g.fillStyle = grad;
  g.fillRect(0, 0, 4, 256);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
