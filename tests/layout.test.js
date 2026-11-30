import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { computeLayout, rowLabel, tribuneFrame, SEATED_EYE_HEIGHT, SEAT_DEPTH_RATIO } from '../src/stadium/layout.js';
import { SeatIndex } from '../src/stadium/seatIndex.js';
import { tierProfile } from '../src/stadium/profile.js';

const config = JSON.parse(readFileSync(new URL('../public/stadiums/gabarit-a/stadium.config.json', import.meta.url), 'utf8'));
const layout = computeLayout(config);
const index = new SeatIndex(layout);

describe('layout', () => {
  it('libellés de rangs', () => {
    expect(rowLabel(0)).toBe('A');
    expect(rowLabel(25)).toBe('Z');
    expect(rowLabel(26)).toBe('AA');
    expect(rowLabel(4, 'numbers')).toBe('5');
  });

  it('chaque place a une clé unique', () => {
    expect(index.seats.length).toBe(layout.seatCount);
    expect(index.byKey.size).toBe(layout.seatCount);
  });

  it('les spectateurs regardent vers le terrain', () => {
    for (const side of ['north', 'south', 'east', 'west']) {
      const f = tribuneFrame(side, layout.pitch);
      // facing pointe de la tribune vers le centre
      expect(f.facing[0] * f.origin[0] + f.facing[2] * f.origin[2]).toBeLessThan(0);
    }
  });

  it('les sièges sont hors du terrain et à hauteur de leur marche', () => {
    const { length: L, width: W } = layout.pitch;
    for (const s of index.seats) {
      const out = Math.abs(s.p[0]) > L / 2 || Math.abs(s.p[2]) > W / 2;
      expect(out).toBe(true);
      const row = s.blockRef.rows[s.rowIndex];
      expect(s.p[1]).toBeCloseTo(row.floor + 0.45, 3);
    }
  });

  it('ligne de vue : la valeur C est respectée (hors plafonnement de pente)', () => {
    for (const t of layout.tribunes) {
      const tier = t.tiers[0];
      const focal = -(t.side === 'north' || t.side === 'south' ? layout.pitch.runoff.sides : layout.pitch.runoff.ends);
      for (let i = 1; i < tier.rows.length; i++) {
        const a = tier.rows[i - 1];
        const b = tier.rows[i];
        const eyeA = { v: a.vFront + a.tread * SEAT_DEPTH_RATIO, h: a.floor + SEATED_EYE_HEIGHT };
        const eyeB = { v: b.vFront + b.tread * SEAT_DEPTH_RATIO, h: b.floor + SEATED_EYE_HEIGHT };
        // hauteur de la ligne de vue de B au droit de A
        const sight = eyeB.h * (eyeA.v - focal) / (eyeB.v - focal);
        expect(sight - eyeA.h).toBeGreaterThanOrEqual(0.09 - 0.006);
        expect(b.floor).toBeGreaterThan(a.floor);
      }
    }
  });

  it('les vomitoires retirent des sièges', () => {
    const b = layout.tribunes[0].blocks[0];
    const full = b.rows[0].seats.length;
    expect(b.rows[9].seats.length).toBeLessThan(full);
  });

  it('profil de gradins fermé et cohérent', () => {
    for (const t of layout.tribunes) for (const tier of t.tiers) {
      const pts = tierProfile(tier);
      expect(pts.length).toBeGreaterThan(tier.rows.length * 2);
      // aire non nulle (formule du lacet)
      let area = 0;
      pts.forEach((p, i) => { const q = pts[(i + 1) % pts.length]; area += p[0] * q[1] - q[0] * p[1]; });
      expect(Math.abs(area)).toBeGreaterThan(10);
    }
  });

  it('le niveau supérieur surplombe le niveau bas', () => {
    const s = layout.tribunes.find((t) => t.id === 'S');
    const [low, up] = s.tiers;
    expect(up.v0).toBeLessThan(low.vBack);
    expect(up.rows[0].floor).toBeGreaterThan(low.rows[low.rows.length - 1].floor);
  });
});

describe('navigation entre places', () => {
  it('voisin de droite / gauche', () => {
    const s = index.get('S/S3/K/1');
    expect(index.neighbour(s, 1).key).toBe('S/S3/K/2');
    expect(index.neighbour(s, -1).block).toBe('S2');
  });

  it('rang devant / derrière', () => {
    const s = index.get('E/E2/M/5');
    expect(index.rowStep(s, -1).row).toBe('L');
    expect(index.rowStep(s, 1).row).toBe('N');
  });

  it("position de l'œil", () => {
    const s = index.get('N/N1/A/1');
    const e = index.eye(s);
    expect(e[1] - s.p[1]).toBeCloseTo(0.75, 5);
  });
});
