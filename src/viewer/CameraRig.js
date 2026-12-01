import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

/**
 * Caméra à deux modes :
 *   - 'orbit' : tour du stade, zoom, panoramique (OrbitControls) ;
 *   - 'seat'  : caméra à hauteur des yeux du spectateur, orientée vers le
 *               terrain ; glisser = tourner la tête, molette = jumelles (FOV).
 * Les transitions sont animées (position + cible + champ de vision).
 */
export class CameraRig extends EventTarget {
  constructor(camera, dom) {
    super();
    this.camera = camera;
    this.dom = dom;
    this.mode = 'orbit';
    this.controls = new OrbitControls(camera, dom);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.minDistance = 8;
    this.controls.maxDistance = 420;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.controls.screenSpacePanning = false;
    this.anim = null;
    this.seatFov = 46; // = objectif 24 mm plein format en 16:9, comme les rendus « vue depuis la place »
    this.orbitFov = 45;
    this.look = { yaw: 0, pitch: 0, baseYaw: 0, basePitch: 0, eye: new THREE.Vector3() };
    this.savedOrbit = null;
    this._bindLook();
  }

  setOverviewFor(radius) {
    this.overviewPos = new THREE.Vector3(radius * 0.95, radius * 0.75, radius * 1.15);
    this.overviewTarget = new THREE.Vector3(0, 0, 0);
  }

  /** Vue générale du stade. */
  overview(duration = 1.2) {
    const pos = this.savedOrbit?.pos ?? this.overviewPos;
    const target = this.savedOrbit?.target ?? this.overviewTarget;
    this.savedOrbit = null;
    this._toOrbit(pos, target, duration);
  }

  /** Cadre une zone (tribune / bloc) depuis le terrain. */
  frame(center, facing, distance = 60, height = 25, duration = 1.1) {
    const c = new THREE.Vector3(...center);
    const f = new THREE.Vector3(...facing).normalize();
    const pos = c.clone().addScaledVector(f, distance).add(new THREE.Vector3(0, height, 0));
    this.savedOrbit = null;
    this._toOrbit(pos, c, duration);
  }

  _toOrbit(pos, target, duration) {
    const fromLook = this._currentTarget();
    this._setMode('orbit');
    this.controls.enabled = false;
    this._animate({
      fromPos: this.camera.position.clone(), toPos: pos.clone(),
      fromTarget: fromLook, toTarget: target.clone(),
      fromFov: this.camera.fov, toFov: this.orbitFov, duration,
      done: () => {
        this.controls.target.copy(target);
        this.controls.enabled = true;
        this.controls.update();
      },
    });
  }

  /**
   * Place la caméra à l'œil du spectateur, orientée vers `lookAt`
   * (centre du terrain par défaut).
   */
  toSeat(eye, lookAt = [0, 0, 0], duration = 1.4) {
    const e = new THREE.Vector3(...eye);
    const target = new THREE.Vector3(...lookAt);
    if (this.mode === 'orbit' && !this.anim) {
      this.savedOrbit = { pos: this.camera.position.clone(), target: this.controls.target.clone() };
    }
    const dir = target.clone().sub(e).normalize();
    this.look.baseYaw = Math.atan2(dir.x, dir.z);
    this.look.basePitch = Math.asin(THREE.MathUtils.clamp(dir.y, -1, 1));
    this.look.yaw = 0;
    this.look.pitch = 0;
    this.look.eye.copy(e);
    const fromTarget = this._currentTarget();
    const wasSeat = this.mode === 'seat';
    this.controls.enabled = false;
    this._setMode('seat');
    // Depuis la vue générale : on passe d'abord au-dessus du terrain pour éviter
    // de traverser les tribunes, puis on « s'assoit ».
    const toTarget = e.clone().add(dir);
    this._animate({
      fromPos: this.camera.position.clone(), toPos: e,
      fromTarget, toTarget,
      fromFov: this.camera.fov, toFov: this.seatFov,
      duration: wasSeat ? Math.min(duration, 0.9) : duration,
      arc: wasSeat ? 0.15 : 0.35,
    });
  }

  _currentTarget() {
    if (this.mode === 'orbit') return this.controls.target.clone();
    const d = new THREE.Vector3();
    this.camera.getWorldDirection(d);
    return this.camera.position.clone().add(d.multiplyScalar(10));
  }

  _setMode(mode) {
    if (this.mode === mode) return;
    this.mode = mode;
    this.dom.style.cursor = mode === 'seat' ? 'grab' : '';
    this.dispatchEvent(new CustomEvent('mode', { detail: mode }));
  }

  _animate(a) {
    a.t = 0;
    this.anim = a;
  }

  get animating() { return Boolean(this.anim); }

  setSeatFov(fov) {
    this.seatFov = THREE.MathUtils.clamp(fov, 15, 85);
    if (this.mode === 'seat' && !this.anim) {
      this.camera.fov = this.seatFov;
      this.camera.updateProjectionMatrix();
    }
    this.dispatchEvent(new CustomEvent('change'));
    this.dispatchEvent(new CustomEvent('fov', { detail: this.seatFov }));
  }

  /** Avance l'animation ; renvoie true si un rendu est nécessaire. */
  update(dt) {
    if (this.anim) {
      const a = this.anim;
      a.t = Math.min(1, a.t + dt / a.duration);
      const k = ease(a.t);
      const pos = a.fromPos.clone().lerp(a.toPos, k);
      if (a.arc) {
        const dist = a.fromPos.distanceTo(a.toPos);
        pos.y += Math.sin(Math.PI * k) * dist * a.arc;
      }
      this.camera.position.copy(pos);
      this.camera.lookAt(a.fromTarget.clone().lerp(a.toTarget, k));
      this.camera.fov = THREE.MathUtils.lerp(a.fromFov, a.toFov, k);
      this.camera.updateProjectionMatrix();
      if (a.t >= 1) {
        this.anim = null;
        a.done?.();
        if (this.mode === 'seat') this._applyLook();
        this.dispatchEvent(new CustomEvent('arrived', { detail: this.mode }));
      }
      return true;
    }
    if (this.mode === 'orbit') return this.controls.update();
    return false;
  }

  _applyLook() {
    const l = this.look;
    const yaw = l.baseYaw + l.yaw;
    const pitch = THREE.MathUtils.clamp(l.basePitch + l.pitch, -1.35, 1.0);
    const dir = new THREE.Vector3(Math.cos(pitch) * Math.sin(yaw), Math.sin(pitch), Math.cos(pitch) * Math.cos(yaw));
    this.camera.position.copy(l.eye);
    this.camera.lookAt(l.eye.clone().add(dir));
  }

  resetLook() {
    this.look.yaw = 0;
    this.look.pitch = 0;
    if (this.mode === 'seat' && !this.anim) this._applyLook();
    this.dispatchEvent(new CustomEvent('change'));
  }

  _bindLook() {
    let drag = null;
    this._onDown = (e) => {
      if (this.mode !== 'seat' || this.anim) return;
      drag = { x: e.clientX, y: e.clientY, yaw: this.look.yaw, pitch: this.look.pitch };
      this.dom.setPointerCapture?.(e.pointerId);
      this.dom.style.cursor = 'grabbing';
    };
    this._onMove = (e) => {
      if (!drag) return;
      const k = (this.camera.fov * Math.PI / 180) / this.dom.clientHeight;
      this.look.yaw = THREE.MathUtils.clamp(drag.yaw + (e.clientX - drag.x) * k, -2.0, 2.0);
      this.look.pitch = THREE.MathUtils.clamp(drag.pitch + (e.clientY - drag.y) * k, -1.0, 0.9);
      this._applyLook();
      this.dispatchEvent(new CustomEvent('change'));
    };
    this._onUp = () => {
      if (!drag) return;
      drag = null;
      this.dom.style.cursor = this.mode === 'seat' ? 'grab' : '';
    };
    this._onWheel = (e) => {
      if (this.mode !== 'seat') return;
      e.preventDefault();
      this.setSeatFov(this.seatFov * (1 + Math.sign(e.deltaY) * 0.08));
    };
    this.dom.addEventListener('pointerdown', this._onDown);
    window.addEventListener('pointermove', this._onMove);
    window.addEventListener('pointerup', this._onUp);
    this.dom.addEventListener('wheel', this._onWheel, { passive: false });
    this.controls.addEventListener('change', () => this.dispatchEvent(new CustomEvent('change')));
  }

  dispose() {
    this.controls.dispose();
    this.dom.removeEventListener('pointerdown', this._onDown);
    window.removeEventListener('pointermove', this._onMove);
    window.removeEventListener('pointerup', this._onUp);
    this.dom.removeEventListener('wheel', this._onWheel);
  }
}
