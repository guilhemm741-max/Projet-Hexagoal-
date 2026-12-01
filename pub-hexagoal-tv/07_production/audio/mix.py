"""Bande-son v2 — musique générée (ElevenLabs, text-to-sound), clameur de stade, voix, et bruitages synchronisés (synth.py).
usage : python3 mix.py A|B sortie.wav
Tout est calé sur la grille du film : 120 BPM, repères de moteur/filmA.js et filmB.js."""
import sys, os, subprocess, numpy as np
from scipy import signal
import synth as sy
from synth import SR, n_, tt, mf, lp, hp, bp, adsr
G = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../06_ressources/audio_genere/')

def load(name, tempo=1.0):
    af = ['-af', f'atempo={tempo:.4f}'] if abs(tempo - 1) > 1e-3 else []
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', G + name + '.mp3', *af, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
def cut(y, a, b, fade=0.012):
    s = y[n_(a):n_(b)].copy(); f = n_(fade); s[:f] *= np.linspace(0, 1, f)[:, None]; s[-f:] *= np.linspace(1, 0, f)[:, None]; return s
def trim(y, db=-42):
    e = np.abs(y).max(1); k = np.convolve(e, np.ones(480) / 480, 'same'); idx = np.where(k > 10 ** (db / 20) * k.max())[0]; return y[max(idx[0] - 240, 0): idx[-1] + 2400]
def env(y, ms=60):
    e = np.abs(y).max(1); k = n_(ms / 1000); return np.convolve(e, np.ones(k) / k, 'same')

class Bus:
    def __init__(s, dur): s.dur = dur; s.b = np.zeros((n_(dur) + SR * 3, 2))
    def add(s, x, t, g=1.0):
        if x.ndim == 1: x = np.stack([x, x], 1)
        i = n_(t); j = min(i + len(x), len(s.b)); s.b[i:j] += x[: j - i] * g

def voice(name, kind, max_dur=None):
    y = trim(load(name)); d = len(y) / SR
    if max_dur and d > max_dur: y = trim(load(name, min(d / max_dur, 1.22)))
    m = y.mean(1)
    if kind == 'commentateur':   # voix d'antenne : bande passante resserrée, légère saturation
        m = np.tanh(bp(m, 260, 3900, 2) * 5.0) * 0.75
    else:                         # voix de signature : pleine bande, un peu de présence
        m = hp(m, 85, 2); m = m + 0.35 * bp(m, 2500, 6000, 1)
    m /= np.abs(m).max() + 1e-9
    return np.stack([m, m], 1)

def finish(music, fx, vo, dur, duck=0.5):
    n = n_(dur); M, F, V = music.b[:n], fx.b[:n], vo.b[:n]
    fo = 0.4 if dur <= 30.01 else 0.05
    d = np.clip(env(V, 180) * 3.0, 0, 1); M = M * (1 - duck * d)[:, None]; F = F * (1 - duck * 0.5 * d)[:, None]   # la musique s'efface sous la voix
    y = M + F + V
    y = np.stack([hp(y[:, c], 28, 2) for c in (0, 1)], 1)
    y /= np.abs(y).max() / 0.92; y = np.tanh(y * 1.35) / np.tanh(1.35); y *= 0.5 / np.abs(y).max()
    f = n_(fo); y[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5; y[: n_(0.01)] *= np.linspace(0, 1, n_(0.01))[:, None]
    return y

def signature(fx, t0=22.5):
    """Impact + trois notes (trois championnats) + accord tenu (une destination) — identique dans les deux films."""
    m = sy.Mix(8.5)
    m.add(sy.boom(3.0), 0, 0.9, rev=0.3); m.add(sy.crash(2.6), 0, 0.3, rev=0.6)
    for i, (dt, note) in enumerate([(0.5, 66), (0.75, 69), (1.0, 74)]): m.add(sy.bell(mf(note)) + sy.bell(mf(note + 12)) * 0.4, dt, 0.42, pan=(-0.35, 0.35, 0)[i], rev=0.7)
    m.add(sy.pad([38, 45, 50, 54, 57, 62, 66], 6.6, 2600, 0.6, 3.4), 1.0, 0.3, rev=0.5)
    m.add(sy.bell(mf(62), 4.5) + sy.bell(mf(78), 4.5) * 0.5, 1.0, 0.3, rev=0.8)
    m.add(np.sin(2 * np.pi * mf(26) * tt(6.0)) * adsr(6.0, 0.3, 3.5), 1.0, 0.12)
    fx.add(m.render(), t0, 0.55)

def film_A():
    """Film A v3 : « Storm II » seul (plus de musique générée, plus de bruitages, plus de commentateur) + supporters en fond.
    Le film est recalé sur le tempo du morceau (137 BPM) : temps réel = temps du film × 120/137 jusqu'à l'impact."""
    D = 30.0; mu, fx, vo = Bus(D), Bus(D), Bus(D)
    K = 137 / 120; R = lambda tau: tau / K                      # temps du film → temps réel
    DROP = 71.132                                               # entrée des basses dans le morceau (s)
    START = DROP - R(11.0)                                      # … qui doit tomber sur l'arrivée des images de matchs
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{START:.4f}', '-t', '30.2', '-i', os.path.join(G, '../musique/storm_ii.wav'), '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    m = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)[: n_(D)]; m /= np.abs(m).max()
    g = np.interp(np.arange(len(m)) / SR, [0, 0.35, 28.2, 30.0], [0, 1, 1, 0]) ** 1.5; mu.add(m * g[:, None], 0, 0.9)
    # supporters : chants en fond dès que la France s'allume, clameur à l'arrivée des matchs et sur le but
    ch = load('supporters_chants'); ch /= np.abs(ch).max(); ro = load('supporters_roar'); ro /= np.abs(ro).max()
    t0, t1 = R(3.0), R(22.3); c = cut(ch, 0.5, 0.5 + (t1 - t0), 0.4)
    e = np.interp(np.arange(len(c)) / SR + t0, [t0, R(9.5), R(11.0), R(18.0), t1], [0.0, 0.45, 1.0, 1.0, 0.0]); fx.add(c * e[:, None], t0, 0.30)
    fx.add(cut(ro, 0, 6.5, 0.12), R(11.0) - 0.05, 0.30); fx.add(cut(ro, 0, 6.5, 0.1), R(15.5) - 0.05, 0.36)
    return finish(mu, fx, vo, D)

def film_A_long():
    """Film A, version longue (46,5 s). Le morceau part du début (« Like an empty fire »), puis raccord direct sur le drop.
    Temps réel des repères : premier temps 0,183 s ; drop = 38 temps plus tard (16,825 s) ; logo 48 temps après le drop."""
    D = 46.52; mu, fx, vo = Bus(D), Bus(D), Bus(D)
    P = 60 / 137; R0 = 0.183; TD = R0 + 38 * P; DROP = 71.132; beat = lambda b: TD + b * P      # temps réel du b-ième temps après le drop
    def seg(a, d):
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{a:.4f}', '-t', f'{d:.4f}', '-i', os.path.join(G, '../musique/storm_ii.wav'), '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
        return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
    # Raccord intro → drop : on reprend les deux derniers temps de la montée d'origine du morceau, en fondu enchaîné
    # à puissance constante (0,4 s), pour que le drop arrive avec son propre élan ; un souffle montant lie le tout.
    XF = 0.4; TJ = TD - 2 * P
    A = seg(0, TJ + XF / 2); B = seg(DROP - 2 * P - XF / 2, D - TJ + XF / 2 + 0.2); pk = max(np.abs(A).max(), np.abs(B).max()); A /= pk; B /= pk
    f = n_(XF); w = np.linspace(0, 1, f); A[-f:] *= np.cos(w * np.pi / 2)[:, None]; B[:f] *= np.sin(w * np.pi / 2)[:, None]; A[: n_(0.02)] *= np.linspace(0, 1, n_(0.02))[:, None]
    tb = np.arange(len(B)) / SR + TJ - XF / 2; B *= np.interp(tb, [0, beat(65) + 0.1, D], [1, 1, 0])[:, None] ** 1.5   # fin sur la respiration du morceau
    mu.add(A, 0, 0.9); mu.add(B, TJ - XF / 2, 0.9)
    m = sy.Mix(D); m.add(sy.riser(1.9, 350, 9000, (160, 1300)), TD - 1.95, 0.2, rev=0.4); m.add(sy.crash(1.5)[::-1].copy(), TD - 1.5, 0.16, rev=0.3); fx.add(m.render(), 0, 0.6)
    # supporters : présents dès que la carte s'allume, pleins sur les matchs, clameurs sur le drop et sur les buts
    ch = load('supporters_chants'); ch /= np.abs(ch).max(); ro = load('supporters_roar'); ro /= np.abs(ro).max()
    t0, t1 = R0 + 12 * P, beat(47.5); L = t1 - t0; c = np.concatenate([cut(ch, 0.5, 21.0, 0.3), cut(ch, 1.0, 21.0, 0.3)])[: n_(L)]
    e = np.interp(np.arange(len(c)) / SR + t0, [t0, TD - 1.5, TD, beat(36), t1], [0.0, 0.3, 1.0, 1.0, 0.0]); fx.add(c * e[:, None], t0, 0.62)
    for b, g in ((0, 0.6), (12, 0.45), (24, 0.55), (36, 0.6)): fx.add(cut(ro, 0, 6.5, 0.1), beat(b) - 0.05, g)
    return finish(mu, fx, vo, D, duck=0.0)

def film_B():
    D = 30.0; mu, fx, vo = Bus(D), Bus(D), Bus(D)
    g = load('B_groove'); g /= np.abs(g).max(); s = load('A_storm'); s /= np.abs(s).max()
    mu.add(cut(g, 0, 16.0), 0.0, 0.8); mu.add(cut(g, 12.0, 15.0), 16.0, 0.8)   # l'entrée du rythme tombe à 3,0 s (apparition du téléphone)
    # 19–22 : le rythme se referme (filtre) puis se rouvre, avant l'impact
    b = cut(g, 8.0, 11.0); t = np.arange(len(b)) / SR / 3.0
    lo = np.stack([lp(b[:, c], 350, 2) for c in (0, 1)], 1); mid = np.stack([lp(b[:, c], 1500, 2) for c in (0, 1)], 1)
    w1 = np.clip(1 - t * 2.2, 0, 1)[:, None]; w3 = np.clip(t * 2.2 - 1.0, 0, 1)[:, None]; w2 = 1 - w1 - w3
    mu.add((lo * w1 + mid * w2 + b * w3) * (0.55 + 0.45 * t)[:, None], 19.0, 0.8)
    mu.add(cut(s, 25.5, 30.0), 22.18, 0.8)                                       # même coup final que le film A
    m = sy.Mix(D)
    m.add(lp(sy.pink(3.2), 220) * adsr(3.2, 1.0, 0.5), 0, 0.4)
    for i, (t0, note) in enumerate([(0.5, 67), (1.0, 72), (1.5, 75)]):
        m.add(sy.clack(), t0, 0.4, pan=(-0.6, 0.5, -0.2)[i], rev=0.5); m.add(sy.bell(mf(note), 2.2), t0, 0.4, pan=(-0.6, 0.5, -0.2)[i], rev=0.7)
    m.add(sy.riser(0.9, 300, 9000, (200, 1800)), 2.1, 0.5, rev=0.3); m.add(sy.whoosh(0.8, 300, 5000), 2.2, 0.4)
    m.add(sy.boom(), 3.0, 0.7, rev=0.25); m.add(sy.crash(), 3.0, 0.25, rev=0.5)
    for t0 in (7.0, 11.0, 15.0):
        m.add(sy.whoosh(0.5, 400, 7000), t0 - 0.32, 0.4); m.add(sy.sweep(90, 36, 0.8, 4) * np.exp(-tt(0.8) * 5), t0, 0.55, rev=0.2); m.add(sy.crash(1.2), t0, 0.12, rev=0.5)
    for i in range(3): m.add(sy.tick(), 15.9 + i * 0.13, 0.3, pan=(-0.4, 0, 0.4)[i], rev=0.4)
    m.add(sy.whoosh(0.6, 300, 6000), 18.65, 0.45); m.add(sy.boom(2.2), 19.0, 0.6, rev=0.3)
    m.add(sy.riser(2.4, 250, 12000, (110, 1760)), 20.04, 0.6, rev=0.25)
    fx.add(m.render(), 0, 0.55); signature(fx)
    for name, t0, mx, gn in [('vo_b1b', 1.6, 1.5, 0.5), ('vo_b2', 3.7, 1.6, 0.5), ('vo_b3', 7.5, 1.8, 0.5), ('vo_b4', 11.5, 2.6, 0.5), ('vo_b5', 15.55, 2.6, 0.5), ('vo_b6', 19.5, 2.7, 0.5), ('vo_tag', 24.4, 4.6, 0.5)]:
        vo.add(voice(name, 'signature', mx), t0, gn)
    return finish(mu, fx, vo, D)

if __name__ == '__main__':
    import soundfile as sf
    y = {'A': film_A, 'B': film_B, 'AL': film_A_long}[sys.argv[1]](); sf.write(sys.argv[2], y, SR, subtype='PCM_24'); print(sys.argv[2], y.shape)
