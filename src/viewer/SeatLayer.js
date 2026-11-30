import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

/**
 * Tous les sièges du stade dans un seul InstancedMesh (1 draw call pour
 * ~20 000 sièges) + un public optionnel (corps / têtes) pour reproduire la
 * gêne visuelle réelle depuis une place.
 */

function chairGeometry() {
  // Repère du siège : origine = dessus du coussin, +Z = direction du regard.
  const pan = new THREE.BoxGeometry(0.44, 0.06, 0.42).translate(0, -0.03, 0.03);
  const back = new THREE.BoxGeometry(0.44, 0.42, 0.05).translate(0, 0.21, -0.19);
  back.rotateX(-0.12);
  const leg = new THREE.BoxGeometry(0.08, 0.39, 0.28).translate(0, -0.255, -0.02);
  return mergeGeometries([pan, back, leg]);
}

function bodyGeometry() {
  const torso = new THREE.BoxGeometry(0.4, 0.58, 0.24).translate(0, 0.27, -0.04);
  const legs = new THREE.BoxGeometry(0.36, 0.14, 0.4).translate(0, 0.05, 0.2);
  return mergeGeometries([torso, legs]);
}

const headGeometry = () => new THREE.IcosahedronGeometry(0.11, 1).translate(0, 0.72, -0.02);

const SHIRTS = [0x1d4ea8, 0xc8102e, 0xf2f2f2, 0x222222, 0x3b6e2f, 0x6b4c9a, 0xe0b100, 0x7a8590, 0x1b2a49, 0xa33a2a];
const SKINS = [0xf1c27d, 0xe0ac69, 0xc68642, 0x8d5524, 0xffdbac, 0x6b3e26];

function hash(i) {
  let x = (i + 1) * 2654435761;
  x ^= x >>> 13; x = Math.imul(x, 0x5bd1e995); x ^= x >>> 15;
  return (x >>> 0) / 4294967295;
}

export class SeatLayer {
  constructor(index) {
    this.index = index;
    const count = index.seats.length;
    this.material = new THREE.MeshStandardMaterial({ roughness: 0.6 });
    this.mesh = new THREE.InstancedMesh(chairGeometry(), this.material, count);
    this.mesh.name = 'Sieges';
    this.mesh.userData.kind = 'seats';
    this.mesh.receiveShadow = true;
    this.baseColors = new Float32Array(count * 3);
    this.matrices = [];

    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const s = new THREE.Vector3(1, 1, 1);
    const p = new THREE.Vector3();
    const c = new THREE.Color();
    const grey = new THREE.Color(0x777777);
    const palette = index.layout.palette ?? null;
    index.seats.forEach((seat, i) => {
      // v2 : orientation propre à chaque siège (virages courbes) ; v1 : orientation de la tribune
      const f = seat.tribuneRef.frame.facing;
      const yaw = seat.yaw ?? Math.atan2(f[0], f[2]);
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), yaw);
      p.set(...seat.p);
      m.compose(p, q, s);
      this.mesh.setMatrixAt(i, m);
      this.matrices.push(m.clone());
      c.set(palette && seat.color != null ? palette[seat.color] : (seat.tribuneRef.color ?? '#1f4fa3'));
      if (seat.status !== 'available') c.lerp(grey, 0.7);
      c.toArray(this.baseColors, i * 3);
      this.mesh.setColorAt(i, c);
    });
    this.mesh.instanceMatrix.needsUpdate = true;
    this.mesh.instanceColor.needsUpdate = true;
    this.mesh.computeBoundingSphere();
    this.mesh.computeBoundingBox();

    this.selected = -1;
    this.focusBlock = null;
    this.focusTribune = null;
    this.crowd = null;
    this.group = new THREE.Group();
    this.group.add(this.mesh);
  }

  /** Recolorie : place sélectionnée, bloc / tribune mis en avant. */
  refreshColors() {
    const c = new THREE.Color();
    const white = new THREE.Color(0xffffff);
    const dim = new THREE.Color(0x30343a);
    const hl = new THREE.Color(0xffd400);
    this.index.seats.forEach((seat, i) => {
      c.fromArray(this.baseColors, i * 3);
      if (this.focusBlock) {
        if (seat.block === this.focusBlock && seat.tribune === this.focusTribune) c.lerp(white, 0.35);
        else c.lerp(dim, 0.45);
      } else if (this.focusTribune && seat.tribune !== this.focusTribune) {
        c.lerp(dim, 0.35);
      }
      if (i === this.selected) c.copy(hl);
      this.mesh.setColorAt(i, c);
    });
    this.mesh.instanceColor.needsUpdate = true;
  }

  setFocus(tribuneId, blockId) {
    this.focusTribune = tribuneId ?? null;
    this.focusBlock = blockId ?? null;
    this.refreshColors();
  }

  select(seat) {
    const prev = this.selected;
    this.selected = seat ? seat.index : -1;
    this.refreshColors();
    if (this.crowd) {
      if (prev >= 0) this._setCrowdVisible(prev, this._occupied(prev));
      if (this.selected >= 0) this._setCrowdVisible(this.selected, false);
      this.crowd.bodies.instanceMatrix.needsUpdate = true;
      this.crowd.heads.instanceMatrix.needsUpdate = true;
    }
  }

  _occupied(i) { return hash(i) < this.crowdRate; }

  _setCrowdVisible(i, visible) {
    const m = visible ? this.matrices[i] : ZERO;
    this.crowd.bodies.setMatrixAt(i, m);
    this.crowd.heads.setMatrixAt(i, m);
  }

  /** Active / désactive le public (taux de remplissage 0..1). */
  setCrowd(enabled, rate = 0.85) {
    if (!enabled) {
      if (this.crowd) this.crowd.group.visible = false;
      return;
    }
    if (this.crowd && this.crowdRate === rate) {
      this.crowd.group.visible = true;
      return;
    }
    this.disposeCrowd();
    this.crowdRate = rate;
    const count = this.index.seats.length;
    const bodies = new THREE.InstancedMesh(bodyGeometry(), new THREE.MeshStandardMaterial({ roughness: 0.9 }), count);
    const heads = new THREE.InstancedMesh(headGeometry(), new THREE.MeshStandardMaterial({ roughness: 0.8 }), count);
    const c = new THREE.Color();
    for (let i = 0; i < count; i++) {
      const visible = this._occupied(i) && i !== this.selected;
      bodies.setMatrixAt(i, visible ? this.matrices[i] : ZERO);
      heads.setMatrixAt(i, visible ? this.matrices[i] : ZERO);
      const seat = this.index.seats[i];
      const h = hash(i * 7 + 3);
      if (h < 0.45) c.set(seat.tribuneRef.color ?? SHIRTS[0]);
      else c.setHex(SHIRTS[Math.floor(hash(i * 13) * SHIRTS.length)]);
      bodies.setColorAt(i, c);
      heads.setColorAt(i, c.setHex(SKINS[Math.floor(hash(i * 31) * SKINS.length)]));
    }
    for (const mesh of [bodies, heads]) {
      mesh.instanceMatrix.needsUpdate = true;
      mesh.instanceColor.needsUpdate = true;
      mesh.computeBoundingSphere();
      mesh.userData.kind = 'crowd';
      mesh.raycast = () => {};
    }
    const group = new THREE.Group();
    group.name = 'Public';
    group.add(bodies, heads);
    this.crowd = { group, bodies, heads };
    this.group.add(group);
  }

  disposeCrowd() {
    if (!this.crowd) return;
    for (const m of [this.crowd.bodies, this.crowd.heads]) { m.geometry.dispose(); m.material.dispose(); m.dispose(); }
    this.group.remove(this.crowd.group);
    this.crowd = null;
  }

  dispose() {
    this.disposeCrowd();
    this.mesh.geometry.dispose();
    this.material.dispose();
    this.mesh.dispose();
  }
}

const ZERO = new THREE.Matrix4().makeScale(0, 0, 0);
