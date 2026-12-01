"""Champs de distance signés (SDF) des mots moulés en verre dans le film B.
Une ligne de l'atlas par mot : 2048 × 512 px, 0,5 = contour, ±96 px de portée. Police : Archivo ExtraBold Expanded (OFL)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
WORDS = ['LIGUE 1', 'LIGUE 2', 'LIGUE 3', '12,99 €']
Wd, Hd, SP = 2048, 512, 96
font = ImageFont.truetype('../fonts/Archivo-ExtraBoldExpanded.ttf', 300)
rows = []; meta = []
for w in WORDS:
    im = Image.new('L', (Wd * 2, Hd * 2), 0); d = ImageDraw.Draw(im); f2 = ImageFont.truetype('../fonts/Archivo-ExtraBoldExpanded.ttf', 600)
    l, t, r, b = d.textbbox((0, 0), w, font=f2); tw, th = r - l, b - t
    s = min(1.0, (Wd * 2 - 4 * SP - 40) / tw)
    if s < 1: f2 = ImageFont.truetype('../fonts/Archivo-ExtraBoldExpanded.ttf', int(600 * s)); l, t, r, b = d.textbbox((0, 0), w, font=f2); tw, th = r - l, b - t
    d.text(((Wd * 2 - tw) / 2 - l, (Hd * 2 - th) / 2 - t), w, 255, font=f2)
    m = np.asarray(im) > 127
    sd = nd.distance_transform_edt(m) - nd.distance_transform_edt(~m)          # > 0 à l'intérieur, en pixels (×2)
    sd = sd[::2, ::2] / 2                                                        # retour à 2048 × 512
    rows.append(np.clip(0.5 + sd / (2 * SP), 0, 1)); meta.append((w, tw / 2 / Wd, th / 2 / Hd))
atlas = np.vstack(rows); Image.fromarray((atlas * 255 + 0.5).astype(np.uint8), 'L').save('sdf_mots.png')
print(atlas.shape, meta)
