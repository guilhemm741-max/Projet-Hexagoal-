/**
 * Moteur de disposition « bol » (version 2) pour reconstituer des stades réels.
 *
 * La ligne avant des tribunes est un rectangle à coins arrondis autour du
 * terrain : chaque côté a sa propre distance au terrain (asymétries) et chaque
 * angle son propre rayon (0 = angle vif). Une tribune couvre une suite de
 * « pièces » de ce contour (côtés droits ou virages en arc), éventuellement
 * tronquées. Les rangs sont des décalages parallèles de la ligne avant, si bien
 * qu'un virage arrondi garde des rangs concentriques comme dans la réalité.
 *
 * Repère : Y haut, centre du terrain à l'origine, longueur selon X (est = +X),
 * sud = +Z. Les angles des arcs sont en degrés, direction (cos θ, 0, sin θ) :
 * est = 0°, sud = 90°, ouest = 180°, nord = 270°.
 */
import { rowLabel, SEAT_HEIGHT, EYE_ABOVE_SEAT, SEATED_EYE_HEIGHT, SEAT_DEPTH_RATIO } from './layout.js';

const r3 = (x) => Math.round(x * 1000) / 1000;
const rad = (d) => (d * Math.PI) / 180;
const round = (x, s) => Math.round(x / s) * s;

const SIDE_NORMALS = { south: [0, 1], north: [0, -1], east: [1, 0], west: [-1, 0] };

/** Contour avant : distances et rayons d'angles. */
export function frontOutline(cfg) {
  const L = cfg.pitch.length;
  const W = cfg.pitch.width;
  const f = { north: 7, south: 7, east: 8, west: 8, ...(cfg.front ?? {}) };
  const rect = { xE: L / 2 + f.east, xW: -(L / 2 + f.west), zS: W / 2 + f.south, zN: -(W / 2 + f.north) };
  const corners = {};
  for (const k of ['ne', 'nw', 'se', 'sw']) corners[k] = Math.max(0, cfg.corners?.[k]?.r ?? cfg.corners?.[k] ?? 0);
  return { rect, corners, front: f };
}

/**
 * Pièce du contour, parcourue de la gauche vers la droite d'un spectateur
 * tourné vers le terrain.
 *   line : { a:[x,z], b:[x,z], n:[nx,nz] }
 *   arc  : { c:[x,z], r, from: θ départ, to: θ arrivée }  (θ décroissant)
 */
export function basePiece(name, outline) {
  const { rect: R, corners: C } = outline;
  switch (name) {
    case 'south': return { type: 'line', name, a: [R.xW + C.sw, R.zS], b: [R.xE - C.se, R.zS], n: [0, 1] };
    case 'north': return { type: 'line', name, a: [R.xE - C.ne, R.zN], b: [R.xW + C.nw, R.zN], n: [0, -1] };
    case 'east': return { type: 'line', name, a: [R.xE, R.zS - C.se], b: [R.xE, R.zN + C.ne], n: [1, 0] };
    case 'west': return { type: 'line', name, a: [R.xW, R.zN + C.nw], b: [R.xW, R.zS - C.sw], n: [-1, 0] };
    case 'corner:se': return { type: 'arc', name, c: [R.xE - C.se, R.zS - C.se], r: C.se, from: 90, to: 0 };
    case 'corner:sw': return { type: 'arc', name, c: [R.xW + C.sw, R.zS - C.sw], r: C.sw, from: 180, to: 90 };
    case 'corner:nw': return { type: 'arc', name, c: [R.xW + C.nw, R.zN + C.nw], r: C.nw, from: 270, to: 180 };
    case 'corner:ne': return { type: 'arc', name, c: [R.xE - C.ne, R.zN + C.ne], r: C.ne, from: 360, to: 270 };
    default: throw new Error(`Pièce de contour inconnue : ${name}`);
  }
}

/**
 * Pièce tronquée. Pour un côté, from/to sont en mètres depuis le milieu du
 * côté (gauche négatif). Pour un virage, from/to sont des fractions 0..1.
 */
export function makePiece(spec, outline) {
  const s = typeof spec === 'string' ? { piece: spec } : spec;
  const p = { ...basePiece(s.piece, outline), blocks: s.blocks, id: s.id };
  if (p.type === 'line') {
    const dir = [p.b[0] - p.a[0], p.b[1] - p.a[1]];
    const len = Math.hypot(dir[0], dir[1]);
    const u = [dir[0] / len, dir[1] / len];
    // milieu du côté = projection de l'origine (axe du terrain)
    const mid = [p.a[0] + u[0] * (-(p.a[0] * u[0] + p.a[1] * u[1])), p.a[1] + u[1] * (-(p.a[0] * u[0] + p.a[1] * u[1]))];
    const ta = (p.a[0] - mid[0]) * u[0] + (p.a[1] - mid[1]) * u[1];
    const tb = (p.b[0] - mid[0]) * u[0] + (p.b[1] - mid[1]) * u[1];
    const from = s.from ?? ta;
    const to = s.to ?? tb;
    p.a = [r3(mid[0] + u[0] * from), r3(mid[1] + u[1] * from)];
    p.b = [r3(mid[0] + u[0] * to), r3(mid[1] + u[1] * to)];
  } else {
    const f0 = s.from ?? 0;
    const f1 = s.to ?? 1;
    const span = p.to - p.from;
    [p.from, p.to] = [p.from + span * f0, p.from + span * f1];
  }
  return p;
}

/** Point et normale sur une pièce, t ∈ [0,1], à la profondeur v. */
export function pieceAt(p, t, v) {
  if (p.type === 'line') {
    return {
      x: p.a[0] + (p.b[0] - p.a[0]) * t + p.n[0] * v,
      z: p.a[1] + (p.b[1] - p.a[1]) * t + p.n[1] * v,
      n: p.n,
    };
  }
  const th = rad(p.from + (p.to - p.from) * t);
  const d = [Math.cos(th), Math.sin(th)];
  const rr = Math.max(0, p.r + v);
  return { x: p.c[0] + d[0] * rr, z: p.c[1] + d[1] * rr, n: d };
}

export function pieceLength(p, v) {
  if (p.type === 'line') return Math.hypot(p.b[0] - p.a[0], p.b[1] - p.a[1]);
  return Math.abs(rad(p.to - p.from)) * Math.max(0, p.r + v);
}

/** Rangs d'un niveau (valeur C), identique au moteur v1. */
function computeRows(tier, v0, floor0, focalDist) {
  const rows = [];
  const tread = tier.tread ?? 0.8;
  const C = tier.cValue ?? 0.09;
  const minRiser = tier.minRiser ?? 0.15;
  const maxRiser = tier.maxRiser ?? tread * Math.tan(rad(tier.maxRakeDeg ?? 35));
  const focalV = -focalDist;
  let vFront = v0;
  for (let r = 0; r < tier.rows; r++) {
    const eyeV = vFront + tread * SEAT_DEPTH_RATIO;
    let floor = floor0;
    if (r > 0) {
      const prev = rows[r - 1];
      if (tier.riser) floor = prev.floor + tier.riser;
      else {
        const D0 = prev.eyeV - focalV;
        const N0 = prev.floor + SEATED_EYE_HEIGHT;
        const N1 = (N0 + C) * (eyeV - focalV) / D0;
        const riser = Math.min(Math.max(N1 - SEATED_EYE_HEIGHT - prev.floor, minRiser), maxRiser);
        floor = round(prev.floor + riser, 0.005);
      }
    }
    rows.push({ index: r, label: rowLabel(r + (tier.rowOffset ?? 0), tier.rowLabels), vFront: r3(vFront), tread, floor: r3(floor), eyeV });
    vFront += tread;
  }
  return rows;
}

function floorAt(rows, v) {
  let h = null;
  for (const r of rows) if (v >= r.vFront - 1e-6) h = r.floor;
  return h;
}

const FONT5x7 = {"A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"], "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"], "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"], "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"], "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"], "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"], "G": ["01111", "10000", "10000", "10011", "10001", "10001", "01111"], "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"], "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"], "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"], "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"], "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"], "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"], "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"], "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"], "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"], "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"], "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"], "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"], "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"], "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"], "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"], "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"], "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"], "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"], "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"], "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"], "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"], "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"], "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"], "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"], " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"]};

/** Lettrage en sièges : le texte est dessiné, centré, sur la pièce droite de la tribune. */
function letterPixel(seats, ctx) {
  const L = seats.lettering;
  if (!L || ctx.pieceType !== 'line' || ctx.tier !== (L.tier ?? ctx.nTiers - 1)) return false;
  const text = String(L.text).toUpperCase();
  const px = L.pixel ?? 1.0; // largeur d'un pixel de police (m)
  const glyphs = [...text].map((c) => FONT5x7[c] ?? FONT5x7[' ']);
  const totalW = glyphs.reduce((a, g) => a + g[0].length + 1, -1) * px;
  let x = (ctx.t - 0.5) * ctx.len + totalW / 2;
  if (x < 0 || x >= totalW) return false;
  const rowsN = ctx.nRows;
  const top = L.fromTop ?? Math.max(1, Math.round((rowsN - 7 * (L.rowsPerPixel ?? 1)) / 2));
  const yy = Math.floor((rowsN - 1 - ctx.row - top) / (L.rowsPerPixel ?? 1)); // rang 0 = haut de la lettre
  if (yy < 0 || yy > 6) return false;
  for (const g of glyphs) {
    const w = (g[0].length + 1) * px;
    if (x < w) {
      const col = Math.floor(x / px);
      return col < g[0].length && g[yy][col] === '1';
    }
    x -= w;
  }
  return false;
}

/** Couleur d'un siège selon le motif de la tribune. */
function seatColorIndex(seats, ctx, hash) {
  const n = seats.colors.length;
  if (seats.lettering) {
    if (letterPixel(seats, ctx)) return seats.lettering.color ?? 1;
    if (seats.pattern !== 'mix') return 0;
  }
  switch (seats.pattern ?? 'solid') {
    case 'mix': {
      const w = seats.tierWeights?.[ctx.tier] ?? seats.weights ?? seats.colors.map(() => 1);
      const tot = w.reduce((a, b) => a + b, 0);
      let x = hash * tot;
      for (let i = 0; i < n; i++) { x -= w[i]; if (x <= 0) return i; }
      return n - 1;
    }
    case 'tiers': return ctx.tier % n;
    case 'blocks': return ctx.block % n;
    case 'rows': return Math.floor(ctx.row / (seats.band ?? 1)) % n;
    default: return 0;
  }
}

function hash32(i) {
  let x = (i + 0x9e3779b9) | 0;
  x ^= x >>> 16; x = Math.imul(x, 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); x ^= x >>> 16;
  return (x >>> 0) / 4294967295;
}

function buildStand(st, outline, cfg, palette, standIndex) {
  const pieces = st.pieces.map((ps) => makePiece(ps, outline));
  const side = pieces.find((p) => p.type === 'line')?.name ?? 'south';
  const focal = st.focal ?? (outline.front[side] ?? 7);
  const tiers = [];
  const blocks = [];
  let seatSerial = standIndex * 1e6;
  const paletteIdx = (st.seats?.colors ?? ['#1f4fa3']).map((c) => {
    let i = palette.indexOf(c);
    if (i < 0) { palette.push(c); i = palette.length - 1; }
    return i;
  });
  const seatsCfg = { colors: st.seats?.colors ?? ['#1f4fa3'], ...st.seats };
  let blockCounter = 0;

  st.tiers.forEach((tierCfg, ti) => {
    const tier = { ...(cfg.defaults?.tier ?? {}), ...tierCfg };
    let v0 = tier.v0;
    let floor0 = tier.floor0;
    const prev = tiers[ti - 1];
    if (v0 == null) {
      if (!prev) v0 = tier.setback ?? 0;
      else {
        const last = prev.rows[prev.rows.length - 1];
        v0 = last.vFront + last.tread - (tier.overhang ?? 0) + (tier.gap ?? 0);
      }
    }
    if (floor0 == null) {
      if (!prev) floor0 = tier.firstRowHeight ?? 1.0;
      else {
        const last = prev.rows[prev.rows.length - 1];
        const under = floorAt(prev.rows, Math.min(v0, last.vFront + last.tread - 1e-3)) ?? last.floor;
        floor0 = under + (tier.clearance ?? 4.5);
      }
    }
    const rows = computeRows(tier, v0, floor0, focal);
    const last = rows[rows.length - 1];
    const aisle = tier.aisleWidth ?? 1.2;
    const seatW = tier.seatWidth ?? 0.5;
    const tierPieces = tier.pieces ? tier.pieces.map((i) => pieces[i]) : pieces;
    const vom = tier.vomitory;
    const vomitories = [];

    tierPieces.forEach((p, pi) => {
      const v0len = pieceLength(p, v0 + (last.vFront - v0) / 2);
      const nBlocks = Math.max(1, (p.type === 'line' ? tier.blocksPerSide : tier.blocksPerCorner) ?? p.blocks ?? Math.round(v0len / (tier.blockLength ?? 16)));
      for (let k = 0; k < nBlocks; k++) {
        const t0 = k / nBlocks;
        const t1 = (k + 1) / nBlocks;
        blockCounter++;
        const blockId = `${tier.blockPrefix ?? st.id}${blockCounter + (tier.blockOffset ?? 0)}`;
        const block = { id: blockId, name: `Bloc ${blockId}`, tier: ti, piece: p.name, rows: [] };
        const hasVom = vom && (k % (vom.everyBlocks ?? 1) === 0);
        if (hasVom) vomitories.push({ piece: pi, t: (t0 + t1) / 2, width: vom.width ?? 2.4, fromRow: vom.fromRow, toRow: Math.min(vom.fromRow + vom.rows - 1, rows.length - 1) });
        rows.forEach((row, ri) => {
          const vSeat = row.vFront + row.tread * SEAT_DEPTH_RATIO;
          const len = pieceLength(p, vSeat);
          const segLen = len * (t1 - t0);
          const usable = segLen - aisle;
          const n = Math.floor(usable / seatW);
          if (n <= 0) return;
          const margin = (segLen - n * seatW) / 2;
          const seats = [];
          let num = 1;
          for (let s = 0; s < n; s++) {
            const d = margin + seatW / 2 + s * seatW; // distance depuis le début du bloc
            if (hasVom && ri >= vom.fromRow && ri < vom.fromRow + vom.rows
              && Math.abs(d - segLen / 2) < (vom.width ?? 2.4) / 2 + seatW / 2) continue;
            const t = t0 + (d / segLen) * (t1 - t0);
            const q = pieceAt(p, t, vSeat);
            const facing = [-q.n[0], -q.n[1]];
            const ci = seatColorIndex(seatsCfg, { tier: ti, block: blockCounter - 1, row: ri, t, len, pieceType: p.type, nRows: tier.rows, nTiers: st.tiers.length }, hash32(seatSerial++));
            seats.push({ n: num++, p: [r3(q.x), r3(row.floor + SEAT_HEIGHT), r3(q.z)], y: r3(Math.atan2(facing[0], facing[1])), c: paletteIdx[ci] });
          }
          if (seats.length) block.rows.push({ label: row.label, floor: row.floor, seats });
        });
        blocks.push(block);
      }
    });

    tiers.push({
      index: ti,
      name: tier.name ?? (ti === 0 ? 'Niveau bas' : `Niveau ${ti + 1}`),
      upper: ti > 0 || floor0 > 3,
      pieces: tierPieces.map((p) => pieces.indexOf(p)),
      v0: r3(v0),
      vBack: r3(last.vFront + last.tread),
      rows: rows.map(({ eyeV, ...r }) => r),
      aisleWidth: aisle,
      blocks: blocks.filter((b) => b.tier === ti).length,
      vomitories,
      parapet: tier.parapet ?? 1.1,
      fasciaDepth: tier.fasciaDepth ?? 1.2,
      slabThickness: tier.slabThickness ?? 0.6,
      boxes: tier.boxes ?? null,
      fasciaColor: tier.fasciaColor ?? null,
    });
  });

  // Toit
  let roof = null;
  if (st.roof && st.roof.type !== 'none') {
    const top = tiers[tiers.length - 1];
    const topRow = top.rows[top.rows.length - 1];
    const backV = st.roof.backV ?? top.vBack + 0.3;
    const backH = st.roof.backH ?? topRow.floor + SEATED_EYE_HEIGHT + (st.roof.clearance ?? 4);
    const frontV = st.roof.frontV ?? 0;
    const frontH = st.roof.frontH ?? backH + (st.roof.rise ?? 2);
    const columns = [];
    if (st.roof.type === 'columns') {
      const spacing = st.roof.columnSpacing ?? 15;
      pieces.forEach((p, pi) => {
        const len = pieceLength(p, frontV + 0.4);
        const n = Math.max(1, Math.round(len / spacing));
        for (let i = p.type === 'line' ? 0 : 1; i <= n; i++) {
          const v = frontV + 0.4;
          let h0 = 0;
          for (const t of tiers) if (v >= t.v0 && v <= t.vBack) h0 = floorAt(t.rows, v) ?? h0;
          const hTop = backH + (frontH - backH) * (backV - v) / (backV - frontV);
          columns.push({ piece: pi, t: r3(i / n), v: r3(v), h0: r3(h0), h1: r3(hTop) });
        }
      });
    }
    roof = {
      type: st.roof.type ?? 'cantilever',
      frontV: r3(frontV), frontH: r3(frontH), backV: r3(backV), backH: r3(backH),
      thickness: st.roof.thickness ?? 0.6,
      fascia: st.roof.fascia ?? 1.4,
      undulation: st.roof.undulation ?? null,
      color: st.roof.color ?? '#e4e7ea',
      translucent: Boolean(st.roof.translucent),
      underside: st.roof.underside ?? null,
      columns,
      columnRadius: st.roof.columnRadius ?? 0.3,
      backColumns: st.roof.backColumns ?? true,
      truss: st.roof.truss ?? null,
      hips: st.roof.hips ?? null,
      structure: st.roof.structure ?? null,
      ring: st.roof.ring ?? null,
      ribs: st.roof.ribs ?? true,
      opening: st.roof.opening ?? null,
      skirt: st.roof.skirt ?? false,
      spots: st.roof.spots ?? null,
    };
  }

  // Repère « moyen » de la tribune (pour la sélection / le cadrage)
  const mids = pieces.map((p) => pieceAt(p, 0.5, 0));
  const mainPiece = pieces.find((p) => p.type === 'line') ?? pieces[Math.floor(pieces.length / 2)];
  const mp = pieceAt(mainPiece, 0.5, 0);
  const facing = [-mp.n[0], 0, -mp.n[1]];
  const ox = mids.reduce((s, q) => s + q.x, 0) / mids.length;
  const oz = mids.reduce((s, q) => s + q.z, 0) / mids.length;

  return {
    id: st.id,
    name: st.name,
    color: st.seats?.colors?.[0] ?? '#1f4fa3',
    frame: { origin: [r3(ox), 0, r3(oz)], n: [-facing[0], 0, -facing[2]], t: [-facing[2], 0, facing[0]], facing },
    pieces,
    tiers,
    roof,
    facade: { color: '#6b7178', material: 'concrete', ...(st.facade ?? {}) },
    blocks,
    standing: st.standing ?? null,
    cornerPier: st.cornerPier ?? null,
    geometryV2: true,
  };
}

/** Layout complet d'un stade réel (configuration version 2). */
export function computeBowlLayout(cfg) {
  const outline = frontOutline(cfg);
  const palette = [];
  const tribunes = cfg.stands.map((st, i) => buildStand(st, outline, cfg, palette, i));
  let seatCount = 0;
  tribunes.forEach((t) => t.blocks.forEach((b) => b.rows.forEach((r) => { seatCount += r.seats.length; })));
  return {
    format: 'hexagoal-stadium-layout',
    version: 2,
    id: cfg.id,
    name: cfg.name,
    city: cfg.city ?? null,
    club: cfg.club ?? null,
    capacity: cfg.capacity ?? null,
    bearing: cfg.bearing ?? 0,
    location: cfg.location ?? null,
    pitch: {
      length: cfg.pitch.length,
      width: cfg.pitch.width,
      runoff: { ends: Math.min(outline.front.east, outline.front.west), sides: Math.min(outline.front.north, outline.front.south) },
    },
    outline,
    eye: { seatHeight: SEAT_HEIGHT, eyeAboveSeat: EYE_ABOVE_SEAT },
    palette,
    clubColors: cfg.clubColors ?? null,
    kit: cfg.kit ?? null,
    crowd: cfg.crowd ?? null,
    boards: cfg.boards ?? true,
    floodlights: cfg.floodlights ?? false,
    field: cfg.field ?? {},
    screens: cfg.screens ?? [],
    exterior: cfg.exterior ?? {},
    sources: cfg.sources ?? [],
    notes: cfg.notes ?? null,
    seatCount,
    tribunes,
  };
}
