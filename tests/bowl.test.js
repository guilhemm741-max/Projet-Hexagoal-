import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { computeLayout } from '../src/stadium/layout.js';
import { SeatIndex } from '../src/stadium/seatIndex.js';

const dir = new URL('../public/stadiums/', import.meta.url);
const ids = readdirSync(dir).filter((d) => existsSync(new URL(`${d}/stadium.config.json`, dir)));
const real = ids.filter((id) => JSON.parse(readFileSync(new URL(`${id}/stadium.config.json`, dir), 'utf8')).version === 2);

describe('stades réels (moteur v2)', () => {
  it('18 stades de Ligue 1 configurés', () => {
    expect(real.length).toBe(18);
  });

  for (const id of real) {
    const cfg = JSON.parse(readFileSync(new URL(`${id}/stadium.config.json`, dir), 'utf8'));
    const layout = computeLayout(cfg);
    const index = new SeatIndex(layout);

    it(`${id} : capacité à ±10 % de la capacité réelle`, () => {
      expect(Math.abs(layout.seatCount / cfg.capacity - 1)).toBeLessThan(0.1);
    });

    it(`${id} : clés uniques, sièges hors du terrain, tournés vers le terrain`, () => {
      expect(index.byKey.size).toBe(layout.seatCount);
      const { length: L, width: W } = layout.pitch;
      for (const s of index.seats) {
        expect(Math.abs(s.p[0]) > L / 2 || Math.abs(s.p[2]) > W / 2).toBe(true);
        // le regard (yaw) pointe vers l'intérieur : produit scalaire avec la direction du centre > 0
        const f = [Math.sin(s.yaw), Math.cos(s.yaw)];
        expect(f[0] * -s.p[0] + f[1] * -s.p[2]).toBeGreaterThan(0);
      }
    });
  }
});
