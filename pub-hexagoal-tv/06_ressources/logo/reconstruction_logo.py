"""Reconstruction fidèle du logo à 4× (3520 × 984) à partir du PNG officiel 880 × 246.
On ne redessine rien : les formes sont celles du fichier d'origine (iso-contour à 50 % de l'opacité),
on redéfinit seulement des bords nets et on retire le bruit de compression et la ligne parasite du bord droit.
À remplacer par le fichier vectoriel de la marque dès qu'il est disponible."""
import numpy as np
from PIL import Image
from scipy import ndimage as nd
K = 4
im = Image.open('logo-hexagoal-tv.png').convert('RGBA'); A = np.asarray(im).astype(np.float64) / 255
A[:, 874:, 3] = 0                                                   # ligne violette parasite (bord droit du fichier)
a = A[..., 3]; pm = A[..., :3] * a[..., None]
up = lambda x: np.asarray(Image.fromarray(x.astype(np.float32), 'F').resize((x.shape[1] * K, x.shape[0] * K), Image.LANCZOS)).astype(np.float64)
aU = np.clip(up(a), 0, 1); pU = np.stack([up(pm[..., c]) for c in range(3)], -1)
# couleur : dé-prémultipliée, puis prolongée hors du logo (évite les franges sombres au bord)
col = pU / np.maximum(aU, 1e-3)[..., None]; valid = aU > 0.6
idx = nd.distance_transform_edt(~valid, return_distances=False, return_indices=True); col = col[idx[0], idx[1]]
col = np.clip(col, 0, 1)
# débruitage léger puis accentuation bornée (aucun dépassement : pas de halo)
sm = np.stack([nd.gaussian_filter(col[..., c], 1.3) for c in range(3)], -1)
bl = np.stack([nd.gaussian_filter(sm[..., c], 3.2) for c in range(3)], -1)
sh = sm + 1.6 * (sm - bl)
lo = np.stack([nd.minimum_filter(sm[..., c], 9) for c in range(3)], -1); hi = np.stack([nd.maximum_filter(sm[..., c], 9) for c in range(3)], -1)
col = np.clip(sh, lo, hi)
# opacité : lissage des dentelures, puis bord net (≈ 1,2 px à 4×) sur l'iso-contour d'origine
aS = nd.gaussian_filter(aU, 2.3); w = 0.10
t = np.clip((aS - (0.5 - w)) / (2 * w), 0, 1); aN = t * t * (3 - 2 * t)
out = np.dstack([col, aN]); Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save('logo-hexagoal-tv_4x.png')
print('ok', out.shape)
