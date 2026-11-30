import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { Vector3 } from 'three';
import { computeLayout, seatKey } from './layout.js';

const base = () => (import.meta.env?.BASE_URL ?? '/');
const url = (p) => (/^(https?:)?\//.test(p) ? p : base() + p);

export async function fetchJSON(path) {
  const res = await fetch(url(path));
  if (!res.ok) throw new Error(`${path} : HTTP ${res.status}`);
  return res.json();
}

export async function loadIndex(path = 'stadiums/index.json') {
  const idx = await fetchJSON(path);
  return idx.stadiums ?? idx;
}

let gltfLoader;
function loader() {
  if (!gltfLoader) {
    gltfLoader = new GLTFLoader();
    gltfLoader.setMeshoptDecoder(MeshoptDecoder);
  }
  return gltfLoader;
}

/**
 * Charge un stade : layout (coordonnées des places) + modèle GLB s'il existe.
 * Ordre de priorité pour les places :
 *   1. layout.json pré-calculé ;
 *   2. config → calcul du layout dans le navigateur ;
 *   3. places portées par le GLB (nœuds avec extras { seat | tribune, block, row, n }).
 * Si le GLB contient des nœuds de places, leurs coordonnées font foi.
 */
export async function loadStadium(entry, { onProgress } = {}) {
  let layout = null;
  if (entry.layout) layout = await fetchJSON(entry.layout).catch(() => null);
  if (!layout && entry.config) layout = computeLayout(await fetchJSON(entry.config));

  let gltf = null;
  if (entry.model) {
    gltf = await loader().loadAsync(url(entry.model), (e) => {
      if (e.lengthComputable && onProgress) onProgress(e.loaded / e.total);
    }).catch((err) => {
      console.info(`[stade] modèle ${entry.model} indisponible, modèle procédural utilisé.`, err?.message ?? '');
      return null;
    });
  }

  if (gltf) {
    const seatNodes = collectSeatNodes(gltf.scene);
    if (!layout && seatNodes.length) layout = layoutFromSeatNodes(entry, seatNodes);
    else if (layout && seatNodes.length) applySeatNodes(layout, seatNodes);
  }
  if (!layout) throw new Error(`Aucune donnée de places pour le stade ${entry.id}`);
  return { layout, model: gltf?.scene ?? null };
}

/** Récupère les places définies dans le GLB (extras exportés depuis Blender). */
function collectSeatNodes(scene) {
  scene.updateMatrixWorld(true);
  const out = [];
  const v = new Vector3();
  scene.traverse((o) => {
    const d = o.userData ?? {};
    let parts = null;
    if (typeof d.seat === 'string') parts = d.seat.split('/');
    else if (d.tribune && d.block && d.row != null && d.n != null) parts = [d.tribune, d.block, String(d.row), String(d.n)];
    if (!parts || parts.length !== 4) return;
    o.getWorldPosition(v);
    out.push({ tribune: parts[0], block: parts[1], row: parts[2], n: Number(parts[3]), p: [v.x, v.y, v.z], node: o });
  });
  out.forEach((s) => { s.node.visible = false; });
  return out;
}

function applySeatNodes(layout, nodes) {
  const map = new Map(nodes.map((s) => [seatKey(s.tribune, s.block, s.row, s.n), s.p]));
  for (const t of layout.tribunes) for (const b of t.blocks) for (const r of b.rows) for (const s of r.seats) {
    const p = map.get(seatKey(t.id, b.id, r.label, s.n));
    if (p) s.p = p;
  }
}

/** Construit un layout minimal à partir des seules places d'un GLB existant. */
export function layoutFromSeatNodes(entry, nodes) {
  const tribunes = new Map();
  for (const s of nodes) {
    if (!tribunes.has(s.tribune)) tribunes.set(s.tribune, { id: s.tribune, name: `Tribune ${s.tribune}`, blocks: new Map(), sum: [0, 0], count: 0 });
    const t = tribunes.get(s.tribune);
    t.sum[0] += s.p[0]; t.sum[1] += s.p[2]; t.count++;
    if (!t.blocks.has(s.block)) t.blocks.set(s.block, new Map());
    const rows = t.blocks.get(s.block);
    if (!rows.has(s.row)) rows.set(s.row, []);
    rows.get(s.row).push({ n: s.n, p: s.p });
  }
  const natural = (a, b) => String(a).localeCompare(String(b), 'fr', { numeric: true });
  let seatCount = 0;
  const out = [...tribunes.values()].map((t) => {
    const c = [t.sum[0] / t.count, 0, t.sum[1] / t.count];
    const len = Math.hypot(c[0], c[2]) || 1;
    const facing = [-c[0] / len, 0, -c[2] / len];
    return {
      id: t.id,
      name: t.name,
      color: '#1f4fa3',
      frame: { origin: c, n: [-facing[0], 0, -facing[2]], t: [-facing[2], 0, facing[0]], facing },
      tiers: [],
      roof: null,
      blocks: [...t.blocks.entries()].sort((a, b) => natural(a[0], b[0])).map(([id, rows]) => ({
        id,
        name: `Bloc ${id}`,
        tier: 0,
        rows: [...rows.entries()].sort((a, b) => natural(a[0], b[0])).map(([label, seats]) => {
          seatCount += seats.length;
          return { label, seats: seats.sort((a, b) => a.n - b.n) };
        }),
      })),
    };
  });
  return {
    format: 'hexagoal-stadium-layout', version: 1, id: entry.id, name: entry.name,
    pitch: { length: 105, width: 68, runoff: { ends: 8, sides: 7 } },
    eye: { seatHeight: 0.45, eyeAboveSeat: 0.75 }, seatCount, tribunes: out, fromModel: true,
  };
}
