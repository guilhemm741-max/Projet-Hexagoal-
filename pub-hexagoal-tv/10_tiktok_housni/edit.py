"""Edit TikTok « Ilyes Housni » — 1080 × 1920, 30 i/s, 30 s, un seul tempo : 140 BPM (temps = 0,4286 s), premier temps à 0,01 s.
Sources : clips officiels Ligue 2 BKT (TikTok), son « Solace » (Txmy), extrait TikTok de 30 s.  usage : python3 edit.py sortie.mp4 [--stills t1,t2,…]"""
import sys, os, subprocess, numpy as np, cv2
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(H, 'sources')
W_, H_, FPS = 1080, 1920, 30
BPM, T0 = 140.0, 0.01; P = 60 / BPM; B = lambda b: T0 + b * P
DUR = 30.0

# ── liste de montage : (fichier, début source, vitesse, temps de musique, recadrage, rampe) ──
# vitesse : 1 = temps réel, 0,5 = ralenti ×2. rampe : la vitesse passe de « vitesse × 1,8 » à « vitesse × 0,6 » (accélère puis ralentit).
R, A, C, L, N, F, M = 'l2_7703723479006285089', 'l2_7687377301700349217', 'l2_7705722821132946721', 'l2_7698131084244045088', 'l2_7680150013837626656', 'l2_7704748744662732064', 'l2_7711673862030675239'
TOP = (0, 0, 1080, 862)          # le clip FCA–ASNL est un écran partagé : on garde la moitié haute, sans le bandeau de score
SHOTS = [
    # b0–8 : accroche — son dribble en gros plan, au ralenti
    (C, 14.55, 0.55, 8, None, False),
    # b8–16 : but à Rodez, puis sa célébration
    (A, 5.2, 1.0, 4, None, True),
    (A, 8.95, 0.7, 4, None, False),
    # b16–24 : but au Red Star, puis sa célébration
    (R, 2.6, 1.0, 4, None, True),
    (R, 5.35, 0.75, 4, None, False),
    # b24–48 : l'action entière, sans coupe ni accélération — de sa conduite et sa passe jusqu'au but de Fdaouch
    (C, 0.35, 1.0, 24, None, False),
    # b48–52 : la célébration avec Fdaouch
    (C, 11.45, 0.8, 4, None, False),
    # b52–60 : la course, puis la glissade à genoux
    (L, 9.1, 0.8, 4, TOP, False),
    (L, 10.55, 0.45, 4, TOP, False),
    # b60–70 : sa frappe, puis la glissade finale au ralenti
    (N, 14.6, 0.75, 4, None, True),
    (L, 10.95, 0.25, 6, TOP, False),
]
STRONG = {8, 16, 24, 48, 56, 64}          # coupes sur les temps forts : flash + coup de zoom

caps = {}
DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
def interp(a, b, w):
    """Image intermédiaire entre a et b (0 < w < 1) par flux optique : chaque image est déplacée vers l'instant voulu, puis mélangée."""
    s = 0.5; ga = cv2.cvtColor(cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY); gb = cv2.cvtColor(cv2.resize(b, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    fab = DIS.calc(ga, gb, None); fba = DIS.calc(gb, ga, None)
    h, wd = a.shape[:2]; fab = cv2.resize(fab, (wd, h)) / s; fba = cv2.resize(fba, (wd, h)) / s
    yy, xx = np.mgrid[0:h, 0:wd].astype(np.float32)
    wa = cv2.remap(a, xx + fba[..., 0] * w, yy + fba[..., 1] * w, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    wb = cv2.remap(b, xx + fab[..., 0] * (1 - w), yy + fab[..., 1] * (1 - w), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return cv2.addWeighted(wa, 1 - w, wb, w, 0)
def frame_at(f, t):
    cap = caps.get(f)
    if cap is None: cap = caps[f] = [cv2.VideoCapture(os.path.join(SRC, f + '.mp4')), -1, None, None]
    fps = cap[0].get(cv2.CAP_PROP_FPS) or 25; idx = t * fps; i0 = int(np.floor(idx)); w = idx - i0
    def get(i):
        if cap[1] == i: return cap[2]
        if cap[1] + 1 != i: cap[0].set(cv2.CAP_PROP_POS_FRAMES, max(i, 0))
        ok, fr = cap[0].read(); cap[1] = i; cap[3] = cap[2]; cap[2] = fr if ok else cap[2]; return cap[2]
    a = get(i0).copy(); bfr = get(i0 + 1)
    if w <= 0.03 or bfr is None: return a
    if w >= 0.97: return bfr.copy()
    return interp(a, bfr, w)

def grade(img):
    x = img.astype(np.float32) / 255
    x = np.clip((x - 0.5) * 1.12 + 0.5 - 0.015, 0, 1)                                   # contraste
    l = x.mean(2, keepdims=True); x = np.clip(l + (x - l) * 1.08, 0, 1)                  # saturation légère
    x[..., 0] *= 1.03; x[..., 2] *= 0.98                                                  # ombres froides (BGR)
    return np.clip(x * VIG, 0, 1)
_yy, _xx = np.mgrid[0:H_, 0:W_]; VIG = np.clip(1 - 0.3 * (((_xx - W_ / 2) / (W_ * 0.72)) ** 2 + ((_yy - H_ / 2) / (H_ * 0.66)) ** 2), 0.6, 1)[..., None].astype(np.float32)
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
    cut = acc; strong = cut in STRONG; k = np.exp(-lb * 2.4); z = 1.0 + (0.06 if strong else 0.03) * k + (0.012 * lb / nb if nb <= 8 else 0.0)
    sh = (0.006 if strong else 0.0) * k
    M = cv2.getRotationMatrix2D((img.shape[1] / 2 + np.sin(t * 61) * sh * img.shape[1], img.shape[0] / 2 + np.cos(t * 47) * sh * img.shape[0]), 0, z)
    img = cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    img = cv2.resize(img, (W_, H_), interpolation=cv2.INTER_LANCZOS4 if img.shape[1] < W_ else cv2.INTER_AREA)
    x = grade(img)
    if strong: x = np.clip(x + 0.35 * np.exp(-lb * 10), 0, 1)                               # flash bref sur les temps forts
    if lb < 0.25 and not strong and cut > 0: x *= 0.65 + 1.4 * lb                          # coupe franche, très légère respiration
    if b > 69.5: x *= max(0.0, 1 - (b - 69.5) / 1.4)
    return np.ascontiguousarray((x[..., ::-1] * 255 + 0.5).astype(np.uint8))

if __name__ == '__main__':
    out = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2] == '--stills':
        for s in sys.argv[3].split(','): Image.fromarray(render(float(s))).save(f'{out}_{float(s):05.2f}.png')
        sys.exit()
    n = int(DUR * FPS); tmp = out + '.video.mp4'
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W_}x{H_}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '10', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(render(i / FPS).tobytes())
        if i % 150 == 0: print(i, '/', n, flush=True)
    ff.stdin.close(); ff.wait()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-i', os.path.join(SRC, 'son_solace.wav'), '-map', '0:v', '-map', '1:a', '-af', f'afade=t=out:st={DUR - 0.6}:d=0.6,loudnorm=I=-14:TP=-1.5:LRA=9', '-vf', 'hqdn3d=1.2:1.0:3.5:3.0,unsharp=5:5:0.55:5:5:0.0', '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-maxrate', '20M', '-bufsize', '40M', '-profile:v', 'high', '-level', '4.2', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', '-t', str(DUR), out])
    os.remove(tmp); print('ok', out)
