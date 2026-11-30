/**
 * Moteur de disposition des stades — source de vérité unique des coordonnées.
 *
 * À partir d'une configuration (tribunes, niveaux, blocs, rangs) ce module
 * calcule de façon déterministe :
 *   - la géométrie de chaque gradin (profil marche par marche) ;
 *   - la position exacte de chaque siège (coussin) et de l'œil du spectateur ;
 *   - les allées / escaliers, les vomitoires, le toit et ses poteaux.
 *
 * Le même résultat (layout.json) est consommé par :
 *   - le visualiseur web (Three.js) ;
 *   - le script Blender (blender/build_stadium.py) qui remodélise le stade.
 * Ainsi la caméra web est toujours exactement à l'endroit où se trouve le
 * siège dans le modèle 3D.
 *
 * Repère (identique à glTF) : Y vers le haut, unités en mètres,
 * centre du terrain à l'origine, longueur du terrain selon X, largeur selon Z.
 */

/** Hauteur du coussin de siège au-dessus de la marche (m). */
export const SEAT_HEIGHT = 0.45;
/** Hauteur des yeux d'un spectateur assis au-dessus de la marche (m). */
export const SEATED_EYE_HEIGHT = 1.2;
/** Hauteur des yeux au-dessus du coussin. */
export const EYE_ABOVE_SEAT = SEATED_EYE_HEIGHT - SEAT_HEIGHT;
/** Position du siège dans la profondeur de la marche (fraction depuis le nez de marche). */
export const SEAT_DEPTH_RATIO = 0.55;

import { computeBowlLayout } from './bowl.js';

const SIDES = {
  north: [0, 0, -1],
  south: [0, 0, 1],
  east: [1, 0, 0],
  west: [-1, 0, 0],
};

const round = (x, step = 0.001) => Math.round(x / step) * step;
const r3 = (x) => Math.round(x * 1000) / 1000;

export function rowLabel(index, style = 'letters') {
  if (style === 'numbers') return String(index + 1);
  // A..Z, AA..AZ, BA..
  let n = index;
  let s = '';
  do {
    s = String.fromCharCode(65 + (n % 26)) + s;
    n = Math.floor(n / 26) - 1;
  } while (n >= 0);
  return s;
}

/** Repère local d'une tribune : u le long de la tribune, v en s'éloignant du terrain, h vers le haut. */
export function tribuneFrame(side, pitch) {
  const n = SIDES[side];
  if (!n) throw new Error(`Côté de tribune inconnu : ${side}`);
  const longSide = side === 'north' || side === 'south';
  const touch = longSide ? pitch.width / 2 : pitch.length / 2;
  const runoff = longSide ? pitch.runoff.sides : pitch.runoff.ends;
  const half = touch + runoff;
  const origin = [n[0] * half, 0, n[2] * half];
  // Le spectateur regarde vers -n ; sa droite = avant × haut.
  const f = [-n[0], 0, -n[2]];
  const t = [-f[2], 0, f[0]];
  return { origin, n, t, facing: f, runoff, touch };
}

export function toWorld(frame, u, v, h) {
  const { origin, n, t } = frame;
  return [
    origin[0] + t[0] * u + n[0] * v,
    origin[1] + h,
    origin[2] + t[2] * u + n[2] * v,
  ];
}

/** Hauteur de la marche (plancher) à la profondeur v pour une liste de rangs. */
export function floorAt(rows, v) {
  let h = null;
  for (const r of rows) {
    if (v >= r.vFront - 1e-6) h = r.floor;
  }
  return h;
}

/**
 * Calcule les rangs d'un niveau en respectant une valeur C (ligne de vue) :
 * chaque spectateur voit le point focal (ligne de touche) au-dessus de la tête
 * du spectateur placé devant lui, avec une marge C.
 *   N(r+1) = (N(r) + C) · D(r+1) / D(r)
 */
function computeRows(tier, v0, floor0, focalV) {
  const rows = [];
  const tread = tier.tread;
  const C = tier.cValue ?? 0.09;
  const minRiser = tier.minRiser ?? 0.15;
  const maxRiser = tier.maxRiser ?? tread * Math.tan((tier.maxRakeDeg ?? 35) * Math.PI / 180);
  let vFront = v0;
  let floor = floor0;
  for (let r = 0; r < tier.rows; r++) {
    const eyeV = vFront + tread * SEAT_DEPTH_RATIO;
    if (r > 0) {
      const prev = rows[r - 1];
      const D0 = prev.eyeV - focalV;
      const N0 = prev.floor + SEATED_EYE_HEIGHT;
      const D1 = eyeV - focalV;
      const N1 = (N0 + C) * D1 / D0;
      let riser = N1 - SEATED_EYE_HEIGHT - prev.floor;
      riser = Math.min(Math.max(riser, minRiser), maxRiser);
      floor = round(prev.floor + riser, 0.005);
    }
    rows.push({
      index: r,
      label: rowLabel(r + (tier.rowOffset ?? 0), tier.rowLabels),
      vFront: r3(vFront),
      tread,
      floor: r3(floor),
      eyeV: r3(eyeV),
    });
    vFront += tread;
  }
  return rows;
}

function computeBlocks(tier, length) {
  const count = tier.blocks;
  const a = tier.aisleWidth ?? 1.2;
  const seatW = tier.seatWidth ?? 0.5;
  const blockLen = (length - (count + 1) * a) / count;
  if (blockLen <= seatW) throw new Error('Tribune trop courte pour le nombre de blocs');
  const seatsPerRow = Math.floor(blockLen / seatW);
  const blocks = [];
  const aisles = [];
  for (let k = 0; k <= count; k++) {
    const u0 = -length / 2 + k * (blockLen + a);
    aisles.push([r3(u0), r3(u0 + a)]);
  }
  for (let k = 0; k < count; k++) {
    const uStart = -length / 2 + a + k * (blockLen + a);
    const margin = (blockLen - seatsPerRow * seatW) / 2;
    blocks.push({ k, uStart: r3(uStart), uEnd: r3(uStart + blockLen), seatsPerRow, firstU: uStart + margin + seatW / 2, seatW });
  }
  return { blocks, aisles };
}

function buildTribune(cfg, pitch, defaults) {
  const frame = tribuneFrame(cfg.side, pitch);
  const length = cfg.length;
  const focalV = -frame.runoff; // ligne de touche / de but
  const tiers = [];
  const blocks = [];

  cfg.tiers.forEach((tierCfg, ti) => {
    const tier = { ...defaults.tier, ...tierCfg };
    let v0;
    let floor0;
    const prev = tiers[ti - 1];
    if (!prev) {
      v0 = tier.setback ?? 0;
      floor0 = tier.firstRowHeight ?? 1.0;
    } else {
      const prevBackV = prev.rows[prev.rows.length - 1].vFront + prev.rows[prev.rows.length - 1].tread;
      v0 = prevBackV - (tier.overhang ?? 0) + (tier.gap ?? 0);
      const under = floorAt(prev.rows, Math.min(v0, prevBackV - 1e-3)) ?? prev.rows[prev.rows.length - 1].floor;
      floor0 = under + (tier.clearance ?? 4.5);
      if (v0 >= prevBackV) floor0 = Math.max(floor0, prev.rows[prev.rows.length - 1].floor + (tier.clearance ?? 4.5));
    }
    const rows = computeRows(tier, v0, floor0, focalV);
    const last = rows[rows.length - 1];
    const tierLength = tier.length ?? length;
    const { blocks: tierBlocks, aisles } = computeBlocks(tier, tierLength);

    // Vomitoires : ouvertures au centre de certains blocs, sur quelques rangs.
    const vomitories = [];
    const vom = tier.vomitory;
    if (vom) {
      const every = vom.everyBlocks ?? 1;
      tierBlocks.forEach((b) => {
        if (b.k % every !== 0) return;
        const c = (b.uStart + b.uEnd) / 2;
        vomitories.push({
          u0: r3(c - vom.width / 2),
          u1: r3(c + vom.width / 2),
          fromRow: vom.fromRow,
          toRow: Math.min(vom.fromRow + vom.rows - 1, rows.length - 1),
        });
      });
    }

    const tierOut = {
      index: ti,
      name: tier.name ?? (ti === 0 ? 'Niveau bas' : `Niveau ${ti + 1}`),
      upper: ti > 0,
      length: tierLength,
      v0: r3(v0),
      vBack: r3(last.vFront + last.tread),
      rows: rows.map(({ index, label, vFront, tread: tr, floor }) => ({ index, label, vFront, tread: tr, floor })),
      aisles,
      vomitories,
      parapet: tier.parapet ?? 1.1,
      fasciaDepth: tier.fasciaDepth ?? 1.2,
      slabThickness: tier.slabThickness ?? 0.6,
      boxes: Boolean(tier.boxes),
    };
    tiers.push({ ...tierOut, rows });

    // Sièges
    tierBlocks.forEach((b) => {
      const blockId = `${tier.blockPrefix ?? cfg.id}${b.k + 1 + (tier.blockOffset ?? 0)}`;
      const block = {
        id: blockId,
        name: `Bloc ${blockId}`,
        tier: ti,
        uStart: b.uStart,
        uEnd: b.uEnd,
        rows: [],
      };
      rows.forEach((row) => {
        const seats = [];
        let num = 1;
        for (let s = 0; s < b.seatsPerRow; s++) {
          const u = b.firstU + s * b.seatW;
          const inVom = vomitories.some((vo) => row.index >= vo.fromRow && row.index <= vo.toRow
            && u + b.seatW / 2 > vo.u0 - 0.05 && u - b.seatW / 2 < vo.u1 + 0.05);
          if (inVom) continue;
          const vSeat = row.vFront + row.tread * SEAT_DEPTH_RATIO;
          const p = toWorld(frame, u, vSeat, row.floor + SEAT_HEIGHT).map(r3);
          seats.push({ n: num++, p });
        }
        if (seats.length) block.rows.push({ label: row.label, floor: row.floor, seats });
      });
      blocks.push(block);
    });
  });

  // Toit
  let roof = null;
  if (cfg.roof) {
    const topTier = tiers[tiers.length - 1];
    const topRow = topTier.rows[topTier.rows.length - 1];
    const backV = topTier.vBack + 0.3;
    const backH = topRow.floor + SEATED_EYE_HEIGHT + (cfg.roof.clearance ?? 4.0);
    const frontV = cfg.roof.frontV ?? 0;
    const frontH = backH + (cfg.roof.rise ?? 2.5);
    const columns = [];
    const spacing = cfg.roof.columnSpacing ?? 15;
    const n = Math.max(1, Math.round(length / spacing));
    const roofH = (v) => backH + (frontH - backH) * (backV - v) / (backV - frontV);
    for (let i = 0; i <= n; i++) {
      const u = r3(-length / 2 + (i * length) / n);
      columns.push({ u, v: r3(backV + 0.3), h0: 0, h1: r3(backH) });
      if (cfg.roof.frontColumns) {
        const v = frontV + 0.4;
        // Poteau posé sur la marche du niveau le plus haut qui le contient
        let h0 = 0;
        for (const t of tiers) {
          if (v >= t.v0 && v <= t.vBack) h0 = floorAt(t.rows, v) ?? h0;
        }
        columns.push({ u, v: r3(v), h0: r3(h0), h1: r3(roofH(v)), front: true });
      }
    }
    roof = {
      backV: r3(backV),
      backH: r3(backH),
      frontV: r3(frontV),
      frontH: r3(frontH),
      thickness: cfg.roof.thickness ?? 0.6,
      length,
      columns,
      columnRadius: cfg.roof.columnRadius ?? 0.25,
    };
  }

  return {
    id: cfg.id,
    name: cfg.name,
    side: cfg.side,
    color: cfg.color ?? '#1f4fa3',
    length,
    frame: { origin: frame.origin, n: frame.n, t: frame.t, facing: frame.facing },
    tiers: tiers.map(({ rows, ...rest }) => ({ ...rest, rows: rows.map(({ eyeV, ...r }) => r) })),
    roof,
    blocks,
  };
}

/** Calcule le layout complet d'un stade (v2 = stade réel, voir bowl.js). */
export function computeLayout(config) {
  if (config.version === 2) return computeBowlLayout(config);
  const pitch = {
    length: config.pitch?.length ?? 105,
    width: config.pitch?.width ?? 68,
    runoff: {
      ends: config.pitch?.runoff?.ends ?? 8,
      sides: config.pitch?.runoff?.sides ?? 7,
    },
  };
  const defaults = { tier: config.defaults?.tier ?? {} };
  const tribunes = config.tribunes.map((t) => buildTribune(t, pitch, defaults));
  let seatCount = 0;
  tribunes.forEach((t) => t.blocks.forEach((b) => b.rows.forEach((r) => { seatCount += r.seats.length; })));
  return {
    format: 'hexagoal-stadium-layout',
    version: 1,
    id: config.id,
    name: config.name,
    city: config.city ?? null,
    pitch,
    eye: { seatHeight: SEAT_HEIGHT, eyeAboveSeat: EYE_ABOVE_SEAT },
    floodlights: config.floodlights ?? true,
    boards: config.boards ?? true,
    seatCount,
    tribunes,
  };
}

/** Identifiant canonique d'une place. */
export const seatKey = (tribuneId, blockId, rowLabel, seatNumber) => `${tribuneId}/${blockId}/${rowLabel}/${seatNumber}`;

/** Position de l'œil du spectateur pour un siège. */
export function eyePosition(layout, seat) {
  const e = layout.eye?.eyeAboveSeat ?? EYE_ABOVE_SEAT;
  return [seat.p[0], seat.p[1] + e, seat.p[2]];
}
