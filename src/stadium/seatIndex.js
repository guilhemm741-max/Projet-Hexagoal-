import { seatKey, eyePosition } from './layout.js';

/**
 * Index à plat de toutes les places d'un layout :
 *   - accès O(1) par clé "Tribune/Bloc/Rang/Numéro" ;
 *   - navigation (place voisine, rang devant / derrière) ;
 *   - correspondance index d'instance <-> place.
 */
export class SeatIndex {
  constructor(layout) {
    this.layout = layout;
    this.seats = [];
    this.byKey = new Map();
    this.tribunes = new Map();
    for (const t of layout.tribunes) {
      this.tribunes.set(t.id, t);
      for (const b of t.blocks) {
        b.rows.forEach((row, ri) => {
          row.seats.forEach((s, si) => {
            const seat = {
              index: this.seats.length,
              key: seatKey(t.id, b.id, row.label, s.n),
              tribune: t.id,
              block: b.id,
              row: row.label,
              rowIndex: ri,
              seatIndexInRow: si,
              n: s.n,
              p: s.p,
              status: s.s ?? 'available',
              yaw: s.y ?? null,
              color: s.c ?? null,
              tribuneRef: t,
              blockRef: b,
            };
            this.seats.push(seat);
            this.byKey.set(seat.key, seat);
          });
        });
      }
    }
  }

  get(key) { return this.byKey.get(key) ?? null; }

  find({ tribune, block, row, seat }) {
    return this.get(seatKey(tribune, block, row, seat));
  }

  eye(seat) { return eyePosition(this.layout, seat); }

  tribune(id) { return this.tribunes.get(id) ?? null; }

  block(tribuneId, blockId) {
    return this.tribune(tribuneId)?.blocks.find((b) => b.id === blockId) ?? null;
  }

  /** Place voisine dans le même rang (dir = ±1), en passant au bloc voisin si besoin. */
  neighbour(seat, dir) {
    const row = seat.blockRef.rows[seat.rowIndex];
    const next = row.seats[seat.seatIndexInRow + dir];
    if (next) return this.get(seatKey(seat.tribune, seat.block, row.label, next.n));
    const blocks = seat.tribuneRef.blocks.filter((b) => b.tier === seat.blockRef.tier);
    const bi = blocks.indexOf(seat.blockRef) + dir;
    const nb = blocks[bi];
    if (!nb) return null;
    const nr = nb.rows.find((r) => r.label === row.label) ?? nb.rows[Math.min(seat.rowIndex, nb.rows.length - 1)];
    const s = dir > 0 ? nr.seats[0] : nr.seats[nr.seats.length - 1];
    return this.get(seatKey(seat.tribune, nb.id, nr.label, s.n));
  }

  /** Place la plus proche dans le rang devant (dir = -1) ou derrière (dir = +1). */
  rowStep(seat, dir) {
    const rows = seat.blockRef.rows;
    const target = rows[seat.rowIndex + dir];
    if (!target) return null;
    let best = null;
    let bestD = Infinity;
    for (const s of target.seats) {
      const d = (s.p[0] - seat.p[0]) ** 2 + (s.p[2] - seat.p[2]) ** 2;
      if (d < bestD) { bestD = d; best = s; }
    }
    return best ? this.get(seatKey(seat.tribune, seat.block, target.label, best.n)) : null;
  }
}
