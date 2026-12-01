#!/usr/bin/env python3
"""
Post-traitement « appareil photo » des rendus nocturnes :
halo (bloom) des projecteurs, aberration chromatique légère, vignettage,
grain de capteur et accentuation — ce qui distingue une photo d'une image de synthèse.

  python3 scripts/postfx.py in.png out.jpg
"""
import sys

import numpy as np
from PIL import Image, ImageFilter


def _blur(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255


def postfx(im, seed=0, bloom=0.32, grain=0.018, vignette=0.28, ca=1.6, vibrance=0.22):
    a = np.asarray(im.convert("RGB"), np.float32) / 255
    h, w, _ = a.shape
    s = w / 1600

    # 0. Vibrance : rehausse les couleurs peu saturées (pelouse, maillots) sans brûler les couleurs vives
    lum = (a @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    sat = (a.max(-1, keepdims=True) - a.min(-1, keepdims=True))
    a = np.clip(lum + (a - lum) * (1 + vibrance * np.clip(1 - sat * 1.6, 0, 1)), 0, 1)
    # légère courbe en S (noirs plus profonds, hautes lumières douces)
    a = a + 0.06 * np.sin(np.pi * (a - 0.5)) * (1 - np.abs(2 * a - 1))

    # 1. Halo : seules les zones très lumineuses (têtes de projecteurs, LED) diffusent
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    hi = a * np.clip((lum - 0.82) / 0.18, 0, 1)[..., None]
    glow = sum(_blur(hi, r * s) * k for r, k in ((4, 0.5), (14, 0.35), (40, 0.25), (110, 0.2)))
    glow *= np.array([1.0, 0.95, 0.88], np.float32)  # halo légèrement chaud
    a = 1 - (1 - a) * (1 - np.clip(glow * bloom * 2.2, 0, 1))  # écran : pas d'écrêtage dur

    # 2. Aberration chromatique latérale (rouge/bleu décalés vers les bords)
    if ca:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        cx, cy = (w - 1) / 2, (h - 1) / 2
        for ch, k in ((0, ca), (2, -ca)):
            f = 1 + k * s / (w / 2)
            sx = np.clip(cx + (xx - cx) / f, 0, w - 1).astype(np.int32)
            sy = np.clip(cy + (yy - cy) / f, 0, h - 1).astype(np.int32)
            a[..., ch] = a[sy, sx, ch]

    # 3. Vignettage optique
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r2 = ((xx - w / 2) / (w / 2)) ** 2 * 0.75 + ((yy - h / 2) / (h / 2)) ** 2 * 0.6
    a *= (1 - vignette * np.clip(r2, 0, 1.6) ** 1.4 / 1.6 ** 1.4 * 1.2)[..., None]

    # 4. Accentuation (compense le lissage du débruitage)
    im2 = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    im2 = im2.filter(ImageFilter.UnsharpMask(radius=1.2 * s, percent=55, threshold=2))
    a = np.asarray(im2, np.float32) / 255

    # 5. Grain de capteur, plus visible dans les ombres (ISO élevé de nuit), légèrement coloré
    rng = np.random.default_rng(seed)
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    amp = grain * (0.55 + 0.9 * np.clip(1 - lum, 0, 1))[..., None]
    n = rng.normal(0, 1, (h, w, 1)).astype(np.float32) * 0.8 + rng.normal(0, 1, (h, w, 3)).astype(np.float32) * 0.35
    a = a + n * amp
    return Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    postfx(Image.open(sys.argv[1])).save(sys.argv[2], quality=90)
