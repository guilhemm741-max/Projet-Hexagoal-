#!/usr/bin/env node
// Calcule public/stadiums/<id>/layout.json depuis stadium.config.json et affiche le bilan.
import { readFileSync, writeFileSync } from 'node:fs';
import { computeLayout } from '../src/stadium/layout.js';
for (const id of process.argv.slice(2)) {
  const c = JSON.parse(readFileSync(`public/stadiums/${id}/stadium.config.json`, 'utf8'));
  const l = computeLayout(c);
  writeFileSync(`public/stadiums/${id}/layout.json`, JSON.stringify(l));
  const per = l.tribunes.map((t) => { let n = 0; t.blocks.forEach((b) => b.rows.forEach((r) => { n += r.seats.length; })); return `${t.id}:${n}`; });
  const top = Math.max(...l.tribunes.flatMap((t) => t.tiers.map((x) => x.rows.at(-1).floor)));
  console.log(`${id}: ${l.seatCount} places (réel ${c.capacity}, écart ${((l.seatCount / c.capacity - 1) * 100).toFixed(1)} %) — ${per.join(' ')} — dernier rang à ${top.toFixed(1)} m`);
}
