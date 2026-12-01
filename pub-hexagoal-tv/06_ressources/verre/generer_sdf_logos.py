"""Champs de distance signés des logos des trois championnats, pour les mouler en verre (film B).
Entrée : 06_ressources/logos_ligues/ligue{1,2,3}.png (fournis par le client). Sortie : sdf_logos.png, 3 cases de 1024 × 1024.
Le tracé est celui du fichier fourni (rien n'est redessiné) ; 0,5 = contour, ±64 px de portée."""
import numpy as np
from PIL import Image
from scipy import ndimage as nd
C, SP = 1024, 64
def mask(n):
    im = Image.open(f'../logos_ligues/ligue{n}.png').convert('RGBA'); k = max(1, int(round(1700 / max(im.size))))
    im = im.resize((im.size[0] * k, im.size[1] * k), Image.LANCZOS); a = np.asarray(im).astype(float); r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    if n == 3: m = (r > 170) & (b < 160) & (al > 128)                 # le tracé orange (cadre, lettres, emblème)
    elif n == 2: m = (lum < 130) | ((g > r + 35) & (g > b + 35))      # le noir + le pavé vert BKT
    else: m = lum < 130
    return nd.gaussian_filter(m.astype(float), max(1.0, k * 0.55)) > 0.5   # lisse les crénelures des petits fichiers
cells = []
for n in (1, 2, 3):
    m = mask(n); ys, xs = np.where(m); m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    s = (C - 2 * SP - 24) / max(m.shape); im = Image.fromarray((m * 255).astype(np.uint8)).resize((max(1, int(m.shape[1] * s)), max(1, int(m.shape[0] * s))), Image.LANCZOS)
    cv = Image.new('L', (C, C), 0); cv.paste(im, ((C - im.size[0]) // 2, (C - im.size[1]) // 2)); mm = np.asarray(cv) > 127
    sd = nd.distance_transform_edt(mm) - nd.distance_transform_edt(~mm); cells.append(np.clip(0.5 + sd / (2 * SP), 0, 1)); print(n, im.size)
Image.fromarray((np.vstack(cells) * 255 + 0.5).astype(np.uint8), 'L').save('sdf_logos.png')
