"""Edit TikTok « Ilyes Housni » — 1080 × 1920, 30 i/s, 30 s, un seul tempo : 140 BPM (temps = 0,4286 s), premier temps à 0,01 s.
Sources : clips officiels Ligue 2 BKT (TikTok), son « Solace » (Txmy), extrait TikTok de 30 s.  usage : python3 edit.py sortie.mp4 [--stills t1,t2,…]"""
import sys, os, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
H = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(H, 'sources')
W_, H_, FPS = 1080, 1920, 30
BPM, T0 = 140.0, 0.01; P = 60 / BPM; B = lambda b: T0 + b * P
DUR = 30.0
F_BOLD = os.path.join(H, '../06_ressources/fonts/Archivo-ExtraBoldExpanded.ttf'); F_SEMI = os.path.join(H, '../06_ressources/fonts/Archivo-SemiBoldSemiExpanded.ttf')
LOGO = os.path.join(H, '../06_ressources/logo/logo-hexagoal-tv_4x.png')

# ── liste de montage : (fichier, début source, vitesse, temps de musique, recadrage, rampe) ──
# vitesse : 1 = temps réel, 0,5 = ralenti ×2. rampe : la vitesse passe de « vitesse × 1,8 » à « vitesse × 0,6 » (accélère puis ralentit).
R, A, C, L, N, F, M = 'l2_7703723479006285089', 'l2_7687377301700349217', 'l2_7705722821132946721', 'l2_7698131084244045088', 'l2_7680150013837626656', 'l2_7704748744662732064', 'l2_7711673862030675239'
TOP = (0, 0, 1080, 905)          # le clip FCA–ASNL est un écran partagé : on garde la moitié haute
SHOTS = [
    # b0–8 : accroche — son dribble en gros plan, au ralenti
    (C, 14.55, 0.55, 8, None, False),
    # b8–16 : premières grosses caisses — but à Rodez, puis sa célébration
    (A, 5.2, 1.0, 4, None, True),
    (A, 8.95, 0.7, 4, None, False),
    # b16–24 : but au Red Star, célébration
    (R, 2.6, 1.0, 4, None, True),
    (R, 5.35, 0.75, 4, None, False),
    # b24–32 : course, puis la frappe
    (C, 5.9, 1.0, 4, None, True),
    (C, 9.3, 0.8, 4, None, True),
    # b32–40 : célébration, la chevauchée de FCA
    (C, 11.45, 0.8, 4, None, False),
    (L, 6.9, 1.0, 4, TOP, True),
    # b40–48 : deuxièmes grosses caisses — la course, la glissade à genoux
    (L, 9.1, 0.8, 4, TOP, False),
    (L, 10.55, 0.45, 4, TOP, False),
    # b48–56 : bilan de la saison sur ses gestes
    (N, 14.6, 0.75, 4, None, True),
    (C, 16.2, 0.5, 4, None, False),
    # b56–71 : la pépite — célébration au Red Star, puis glissade finale figée
    (R, 5.9, 0.5, 4, None, False),
    (A, 9.6, 0.4, 4, None, False),
    (L, 10.95, 0.25, 7, TOP, False),
]
STRONG = {8, 16, 24, 32, 40, 44, 48, 56}          # coupes sur les temps forts : flash + coup de zoom

def font(p, s): return ImageFont.truetype(p, s)
def text_layer(t):
    """Calque texte RGBA de l'instant t. Textes fixes, en fondu, sans tiret ni point final ; hors des zones de l'interface TikTok."""
    im = Image.new('RGBA', (W_, H_), (0, 0, 0, 0)); d = ImageDraw.Draw(im); b = (t - T0) / P
    def fade(b0, b1, fi=0.6, fo=0.6): return float(np.clip(min((b - b0) / fi, (b1 - b) / fo, 1), 0, 1))
    def put(txt, y, fnt, a, fill=(244, 246, 251), x=86, shadow=True):
        if a <= 0: return
        if shadow:
            sh = Image.new('RGBA', (W_, H_), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((x, y + 3), txt, font=fnt, fill=(0, 0, 0, int(170 * a))); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
        d.text((x, y), txt, font=fnt, fill=fill + (int(255 * a),))
    a = fade(0.6, 7.6); put('ILYES', 1040, font(F_BOLD, 132), a); put('HOUSNI', 1180, font(F_BOLD, 132), a)
    put('AS NANCY LORRAINE  ·  21 ANS', 1340, font(F_SEMI, 38), a, (200, 245, 58))
    a = fade(8.2, 15.6); put('VS RODEZ', 1330, font(F_BOLD, 58), a)
    a = fade(16.2, 23.6); put('VS RED STAR', 1330, font(F_BOLD, 58), a)
    a = fade(48.3, 55.7)
    if a > 0:
        put('SAISON 2026/27', 1080, font(F_SEMI, 36), a, (200, 245, 58))
        for i, (n, l) in enumerate([('3', 'BUTS'), ('5', 'PASSES DÉCISIVES'), ('13', 'MATCHS')]):
            aa = a * float(np.clip((b - 48.6 - i * 0.5) / 0.6, 0, 1)); y = 1140 + i * 150
            put(n, y, font(F_BOLD, 120), aa); put(l, y + 64, font(F_SEMI, 40), aa, (210, 220, 236), x=86 + 40 + 90 * len(n))
    a = fade(56.3, 72, 0.8, 0.01); put('LA PÉPITE', 1090, font(F_BOLD, 112), a); put('DE LA LIGUE 2', 1216, font(F_BOLD, 76), a, (200, 245, 58))
    if a > 0:
        lg = Image.open(LOGO).convert('RGBA'); lw = 420; lg = lg.resize((lw, int(lw * lg.size[1] / lg.size[0])), Image.LANCZOS); al = lg.split()[3].point(lambda v: int(v * min(1, a * 1.0 * np.clip((b - 60) / 0.8, 0, 1))))
        lg.putalpha(al); im.alpha_composite(lg, (86, 1350))
    return im

caps = {}
def frame_at(f, t):
    cap = caps.get(f)
    if cap is None: cap = caps[f] = [cv2.VideoCapture(os.path.join(SRC, f + '.mp4')), -1, None, None]
    fps = cap[0].get(cv2.CAP_PROP_FPS) or 25; idx = t * fps; i0 = int(np.floor(idx)); w = idx - i0
    def get(i):
        if cap[1] == i: return cap[2]
        if cap[1] + 1 != i: cap[0].set(cv2.CAP_PROP_POS_FRAMES, max(i, 0))
        ok, fr = cap[0].read(); cap[1] = i; cap[3] = cap[2]; cap[2] = fr if ok else cap[2]; return cap[2]
    a = get(i0).copy(); bfr = get(i0 + 1)
    return cv2.addWeighted(a, 1 - w, bfr, w, 0) if w > 0.02 and bfr is not None else a   # ralentis : fondu entre images voisines

def grade(img):
    x = img.astype(np.float32) / 255
    x = np.clip((x - 0.5) * 1.12 + 0.5 - 0.015, 0, 1)                                   # contraste
    l = x.mean(2, keepdims=True); x = np.clip(l + (x - l) * 1.08, 0, 1)                  # saturation légère
    x[..., 0] *= 1.03; x[..., 2] *= 0.98                                                  # ombres froides (BGR)
    yy, xx = np.mgrid[0:H_, 0:W_]; v = 1 - 0.38 * (((xx - W_ / 2) / (W_ * 0.72)) ** 2 + ((yy - H_ / 2) / (H_ * 0.66)) ** 2)
    return np.clip(x * np.clip(v, 0.55, 1)[..., None], 0, 1)
VIG = None
def render(t):
    b = (t - T0) / P; acc = 0
    for i, (f, s0, sp, nb, crop, ramp) in enumerate(SHOTS):
        if b < acc + nb or i == len(SHOTS) - 1: break
        acc += nb
    lb = max(b - acc, 0); dur = nb * P; u = min(lb * P / dur, 1)
    if ramp: st = s0 + sp * dur * (1.8 * u - 1.2 * u * u / 2 * 1.0) / (1.8 - 0.6)  # accélère puis ralentit, même distance parcourue
    else: st = s0 + sp * lb * P
    img = frame_at(f, max(st, 0))
    if crop: x0, y0, x1, y1 = crop; img = img[y0:y1, x0:x1]
    h, w = img.shape[:2]; tgt = W_ / H_
    if w / h > tgt: cw = int(h * tgt); img = img[:, (w - cw) // 2:(w - cw) // 2 + cw]
    else: ch = int(w / tgt); img = img[(h - ch) // 2:(h - ch) // 2 + ch]
    # coup de zoom à chaque coupe (plus fort sur les temps forts), léger tremblement sur les grosses caisses
    cut = acc; strong = cut in STRONG; k = np.exp(-lb * 2.4); z = 1.02 + (0.09 if strong else 0.04) * k + 0.012 * lb / nb
    sh = (0.006 if strong else 0.0) * k
    M = cv2.getRotationMatrix2D((img.shape[1] / 2 + np.sin(t * 61) * sh * img.shape[1], img.shape[0] / 2 + np.cos(t * 47) * sh * img.shape[0]), 0, z)
    img = cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    img = cv2.resize(img, (W_, H_), interpolation=cv2.INTER_CUBIC if img.shape[1] < W_ else cv2.INTER_AREA)
    x = grade(img)
    if strong: x = np.clip(x + 0.55 * np.exp(-lb * 9), 0, 1)                               # flash bref sur les temps forts
    if lb < 0.25 and not strong and cut > 0: x *= 0.65 + 1.4 * lb                          # coupe franche, très légère respiration
    if b > 69.5: x *= max(0.0, 1 - (b - 69.5) / 1.4)
    out = Image.fromarray((x[..., ::-1] * 255).astype(np.uint8)).convert('RGBA'); out.alpha_composite(text_layer(t))
    return np.asarray(out.convert('RGB'))

if __name__ == '__main__':
    out = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2] == '--stills':
        for s in sys.argv[3].split(','): Image.fromarray(render(float(s))).save(f'{out}_{float(s):05.2f}.png')
        sys.exit()
    n = int(DUR * FPS); tmp = out + '.video.mp4'
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W_}x{H_}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(render(i / FPS).tobytes())
        if i % 150 == 0: print(i, '/', n, flush=True)
    ff.stdin.close(); ff.wait()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-i', os.path.join(SRC, 'son_solace.wav'), '-map', '0:v', '-map', '1:a', '-af', f'afade=t=out:st={DUR - 0.6}:d=0.6,loudnorm=I=-14:TP=-1.5:LRA=9', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', '-t', str(DUR), out])
    os.remove(tmp); print('ok', out)
