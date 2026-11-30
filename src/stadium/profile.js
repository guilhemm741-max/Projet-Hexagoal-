/**
 * Profils 2D (v = profondeur, h = hauteur) des éléments d'une tribune.
 * Partagés par le modèle procédural web ; blender/build_stadium.py
 * implémente exactement les mêmes profils en Python.
 */

export const REAR_WALL = 0.3;

/** Profil fermé d'un niveau de gradins (marche par marche). */
export function tierProfile(tier) {
  const rows = tier.rows;
  const first = rows[0];
  const last = rows[rows.length - 1];
  const vBack = last.vFront + last.tread;
  const pts = [];
  if (tier.upper) pts.push([first.vFront, first.floor - tier.fasciaDepth]);
  else pts.push([first.vFront, 0]);
  rows.forEach((r, i) => {
    pts.push([r.vFront, r.floor]);
    pts.push([r.vFront + r.tread, r.floor]);
    const next = rows[i + 1];
    if (next) pts.push([r.vFront + r.tread, next.floor]);
  });
  // Parapet arrière
  pts.push([vBack, last.floor + tier.parapet]);
  pts.push([vBack + REAR_WALL, last.floor + tier.parapet]);
  if (tier.upper) {
    // Sous-face en escalier adoucie (dalle), de l'arrière vers l'avant
    pts.push([vBack + REAR_WALL, last.floor - tier.slabThickness]);
    for (let i = rows.length - 2; i >= 0; i--) {
      const r = rows[i];
      pts.push([r.vFront + r.tread, r.floor - tier.slabThickness]);
    }
  } else {
    pts.push([vBack + REAR_WALL, 0]);
  }
  return dedupe(pts);
}

/** Hauteur de la sous-face d'un niveau supérieur à la profondeur v. */
export function undersideAt(tier, v) {
  const rows = tier.rows;
  if (v <= rows[0].vFront) return rows[0].floor - tier.fasciaDepth;
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    if (v <= r.vFront + r.tread) {
      const prevH = i === 0 ? r.floor - tier.fasciaDepth : rows[i - 1].floor - tier.slabThickness;
      const prevV = r.vFront;
      const h = r.floor - tier.slabThickness;
      const t = (v - prevV) / r.tread;
      return prevH + (h - prevH) * t;
    }
  }
  return rows[rows.length - 1].floor - tier.slabThickness;
}

/** Profil du toit (poutre de rive avant + couverture). */
export function roofProfile(roof) {
  const { frontV, frontH, backV, backH, thickness } = roof;
  return [
    [frontV, frontH - 1.4],
    [frontV, frontH + 0.25],
    [backV, backH + 0.25],
    [backV, backH - thickness],
    [frontV + 0.8, frontH - thickness],
    [frontV + 0.8, frontH - 1.4],
  ];
}

function dedupe(pts) {
  const out = [];
  for (const p of pts) {
    const q = out[out.length - 1];
    if (!q || Math.abs(q[0] - p[0]) > 1e-6 || Math.abs(q[1] - p[1]) > 1e-6) out.push(p);
  }
  return out;
}
