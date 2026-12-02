"""Prépare les logos des 54 clubs pour l'introduction du film A, SANS en changer les couleurs.
- clubs/originaux/L{1,2,3}_NN.png : logos tels que téléchargés (adresses référencées par le site Hexagoal TV — ESPN pour L1/L2, TheSportsDB en pleine définition pour L3).
- clubs/couleur/L{n}_{k}.png : mêmes logos, détourés, centrés dans 200 × 200 px, classés par ordre alphabétique dans chaque championnat.
Les logos des championnats (logos_ligues/ligue{n}.png) sont utilisés tels quels, posés sur une carte blanche."""
import json, os, unicodedata
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); os.makedirs(os.path.join(H, 'couleur'), exist_ok=True)
key = lambda s: unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()
ordre = json.load(open(os.path.join(H, 'ordre.json'))); noms = {}
for L in (1, 2, 3):
    clubs = sorted([(n, k) for l, k, n in ordre if l == L], key=lambda x: key(x[0])); noms[L] = [{'nom': c[0], 'k': c[1]} for c in clubs]   # k : rang dans les données du site (= index du stade sur la carte)
    for i, (n, k) in enumerate(clubs):
        im = Image.open(os.path.join(H, 'originaux', f'L{L}_{k:02d}.png')).convert('RGBA'); im = im.crop(im.split()[3].getbbox())
        s = 200 / max(im.size); im = im.resize((max(1, round(im.size[0] * s)), max(1, round(im.size[1] * s))), Image.LANCZOS)
        cv = Image.new('RGBA', (200, 200), (0, 0, 0, 0)); cv.paste(im, ((200 - im.size[0]) // 2, (200 - im.size[1]) // 2)); cv.save(os.path.join(H, 'couleur', f'L{L}_{i}.png'))
json.dump(noms, open(os.path.join(H, 'ordre_alphabetique.json'), 'w'), ensure_ascii=False, indent=1)
print({k: len(v) for k, v in noms.items()})
# Logos des championnats, sans fond, pour fond sombre : le fond blanc du fichier est retiré ; l'encre noire des logos Ligue 1 et Ligue 2
# passe en blanc (version monochrome pour fond foncé) ; le pavé vert BKT et le logo Ligue 3 gardent leurs couleurs.
import numpy as np
from scipy import ndimage as nd
LG = os.path.join(H, '../logos_ligues')
for n in (1, 2):
    im = Image.open(os.path.join(LG, f'ligue{n}.png')).convert('RGB'); im = im.resize((im.size[0] * 6, im.size[1] * 6), Image.LANCZOS); a = np.asarray(im).astype(np.float64) / 255
    green = ((a[..., 1] > a[..., 0] + 0.15) & (a[..., 1] > a[..., 2] + 0.15)); box = np.zeros(green.shape)
    if green.sum() > 50:
        ys, xs = np.where(green); box[ys.min():ys.max() + 1, xs.min():xs.max() + 1] = 1
    gmask = nd.gaussian_filter(nd.binary_fill_holes(nd.binary_closing(green, iterations=3)).astype(float) * box, 1.2)
    ink = np.clip((0.62 - a.max(2)) / 0.3, 0, 1)
    rgb = np.ones_like(a) * (1 - gmask[..., None]) + a * gmask[..., None]; alpha = np.clip(np.maximum(ink * (1 - gmask), gmask), 0, 1)
    o = Image.fromarray((np.dstack([rgb, alpha]) * 255 + 0.5).astype(np.uint8), 'RGBA'); o.crop(o.split()[3].getbbox()).save(os.path.join(LG, f'sombre_ligue{n}.png'))
im = Image.open(os.path.join(LG, 'ligue3.png')).convert('RGBA'); im.crop(im.split()[3].getbbox()).save(os.path.join(LG, 'sombre_ligue3.png'))
