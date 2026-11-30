#!/usr/bin/env python3
"""
Analyse de l'image satellite d'un stade :
  1. détection de la pelouse (segmentation des pixels verts, composante centrale) ;
  2. orientation, centre et dimensions du terrain (rectangle d'aire minimale) ;
  3. image redressée dans le repère du terrain (axe long horizontal) avec une
     grille de 10 m et le rectangle réglementaire, pour mesurer les tribunes.

  python3 scripts/research/analyze_sat.py <dossier> <id> [--angle A] [--center X Y]
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def green_mask(img):
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = a.max(-1)
    mn = a.min(-1)
    sat = (mx - mn) / (mx + 1e-6)
    return (g >= r * 1.05) & (g >= b * 1.02) & (sat > 0.18) & (mx > 0.07)


def component_at(mask, seed):
    h, w = mask.shape
    lab = np.zeros_like(mask, dtype=bool)
    sy, sx = seed
    if not mask[sy, sx]:
        ys, xs = np.nonzero(mask)
        d = (ys - sy) ** 2 + (xs - sx) ** 2
        k = np.argmin(d)
        sy, sx = ys[k], xs[k]
    stack = [(sy, sx)]
    lab[sy, sx] = True
    while stack:
        y, x = stack.pop()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not lab[ny, nx]:
                lab[ny, nx] = True
                stack.append((ny, nx))
    return lab


def close(mask, it=3):
    m = mask.copy()
    for _ in range(it):
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    for _ in range(it):
        m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    return m


def min_rect(xs, ys):
    best = None
    for d10 in range(0, 1800, 2):
        a = math.radians(d10 / 10)
        c, s = math.cos(a), math.sin(a)
        u = xs * c + ys * s
        v = -xs * s + ys * c
        # bornes robustes (percentiles) pour ignorer les débords
        u0, u1 = np.percentile(u, [0.5, 99.5])
        v0, v1 = np.percentile(v, [0.5, 99.5])
        area = (u1 - u0) * (v1 - v0)
        if best is None or area < best[0]:
            best = (area, a, u0, u1, v0, v1)
    _, a, u0, u1, v0, v1 = best
    if (v1 - v0) > (u1 - u0):
        a += math.pi / 2
        c, s = math.cos(a), math.sin(a)
        u = xs * c + ys * s
        v = -xs * s + ys * c
        u0, u1 = np.percentile(u, [0.5, 99.5])
        v0, v1 = np.percentile(v, [0.5, 99.5])
    c, s = math.cos(a), math.sin(a)
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    cx, cy = cu * c - cv * s, cu * s + cv * c
    return a, (cx, cy), (u1 - u0, v1 - v0)


def main(folder, sid, angle=None, center=None, span=300, offset=None):
    meta = json.load(open(os.path.join(folder, "research.json")))[sid]
    mpp = meta["sat"]["m_per_px"]
    img = Image.open(os.path.join(folder, f"{sid}.sat.jpg")).convert("RGB")
    W, H = img.size
    cx0, cy0 = meta["sat"]["center_px"]
    if angle is None or center is None:
        m = close(green_mask(img), 2)
        comp = component_at(m, (int(cy0), int(cx0)))
        ys, xs = np.nonzero(comp)
        a, (cx, cy), (lu, lv) = min_rect(xs.astype(float), ys.astype(float))
        det = {"angle_img_deg": round(math.degrees(a), 2), "center_px": [round(cx, 1), round(cy, 1)],
               "green_len_m": round(lu * mpp, 1), "green_wid_m": round(lv * mpp, 1)}
    else:
        a = math.radians(angle)
        cx, cy = center
        det = {"angle_img_deg": angle, "center_px": list(center)}
    if angle is not None:
        a = math.radians(angle)
    if center is not None:
        cx, cy = center
    if offset is not None:
        # décalage (mètres, repère redressé) -> pixels de l'image d'origine
        ox, oy = offset[0] / mpp, offset[1] / mpp
        cx += ox * math.cos(a) - oy * math.sin(a)
        cy += ox * math.sin(a) + oy * math.cos(a)
        det["center_px"] = [round(cx, 1), round(cy, 1)]
    # Redressement : rotation de l'image de -a autour du centre du terrain
    rot = img.rotate(math.degrees(a), resample=Image.BICUBIC, center=(cx, cy), translate=(W / 2 - cx, H / 2 - cy))
    half = int(span / mpp / 2)
    crop = rot.crop((W // 2 - half, H // 2 - half, W // 2 + half, H // 2 + half))
    scale = 2
    crop = crop.resize((crop.width * scale, crop.height * scale), Image.BICUBIC)
    d = ImageDraw.Draw(crop, "RGBA")
    ppm = scale / mpp
    c = crop.width / 2
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    for k in range(-15, 16):
        x = c + k * 10 * ppm
        col = (255, 255, 0, 150) if k % 5 == 0 else (255, 255, 255, 60)
        d.line([(x, 0), (x, crop.height)], fill=col, width=1)
        d.line([(0, x), (crop.width, x)], fill=col, width=1)
        if k % 5 == 0:
            d.text((x + 3, 3), f"{k * 10}", fill=(255, 255, 0, 255), font=font)
            d.text((3, x + 3), f"{k * 10}", fill=(255, 255, 0, 255), font=font)
    L, Wp = 105 * ppm, 68 * ppm
    d.rectangle([c - L / 2, c - Wp / 2, c + L / 2, c + Wp / 2], outline=(255, 0, 255, 220), width=2)
    out = os.path.join(folder, f"{sid}.aligned.jpg")
    crop.save(out, quality=90)
    # Cap du grand axe (+X de l'image redressée), en degrés depuis le nord, sens horaire
    bearing = (90 + math.degrees(a)) % 360
    det["bearing_plusX_deg"] = round(bearing, 1)
    det["aligned_image"] = out
    det["m_per_px_aligned"] = round(mpp / scale, 4)
    print(json.dumps(det))
    return det


if __name__ == "__main__":
    args = sys.argv[1:]
    folder, sid = args[0], args[1]
    angle = center = None
    if "--angle" in args:
        angle = float(args[args.index("--angle") + 1])
    if "--center" in args:
        i = args.index("--center")
        center = (float(args[i + 1]), float(args[i + 2]))
    offset = None
    if "--offset" in args:
        i = args.index("--offset")
        offset = (float(args[i + 1]), float(args[i + 2]))
    span = float(args[args.index("--span") + 1]) if "--span" in args else 300
    main(folder, sid, angle, center, span, offset)
