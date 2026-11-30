#!/usr/bin/env node
/**
 * Génère public/stadiums/<id>/layout.json pour chaque stade de l'index :
 * coordonnées exactes de chaque siège + géométrie des gradins.
 * Ce fichier est la donnée partagée entre le site web et Blender.
 *
 *   node scripts/build-layout.mjs            # tous les stades
 *   node scripts/build-layout.mjs gabarit-a  # un seul stade
 */
import { readFile, writeFile, access } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { computeLayout } from '../src/stadium/layout.js';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const pub = join(root, 'public');
const index = JSON.parse(await readFile(join(pub, 'stadiums/index.json'), 'utf8'));
const only = process.argv[2];

for (const entry of index.stadiums) {
  if (only && entry.id !== only) continue;
  if (!entry.config || !entry.layout) continue;
  const cfgPath = join(pub, entry.config);
  try { await access(cfgPath); } catch { console.warn(`! ${entry.id}: pas de config, ignoré`); continue; }
  const config = JSON.parse(await readFile(cfgPath, 'utf8'));
  const layout = computeLayout(config);
  await writeFile(join(pub, entry.layout), JSON.stringify(layout));
  const blocks = layout.tribunes.reduce((s, t) => s + t.blocks.length, 0);
  console.log(`✓ ${entry.id}: ${layout.tribunes.length} tribunes, ${blocks} blocs, ${layout.seatCount} sièges → ${entry.layout}`);
}
