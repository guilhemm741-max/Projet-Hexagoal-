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
    d = np.clip(env(V, 180) * 3.0, 0, 1); M = M * (1 - duck * d)[:, None]; F = F * (1 - duck * 0.5 * d)[:, None]   # la musique s'efface sous la voix
    y = M + F + V
    y = np.stack([hp(y[:, c], 28, 2) for c in (0, 1)], 1)
    y /= np.abs(y).max() / 0.92; y = np.tanh(y * 1.35) / np.tanh(1.35); y *= 0.5 / np.abs(y).max()
    f = n_(0.4); y[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5; y[: n_(0.01)] *= np.linspace(0, 1, n_(0.01))[:, None]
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
    D = 30.0; mu, fx, vo = Bus(D), Bus(D), Bus(D)
    s = load('A_storm'); s /= np.abs(s).max()
    OFF = 2.82                                  # le grand temps fort de la pièce (13,82 s) tombe sur l'arrivée des images réelles (11,0 s)
    a = cut(s, OFF, 25.0); g = np.interp(np.arange(len(a)) / SR, [0, 0.4, 2.6, 3.0], [0, 0.45, 0.5, 1.0]); mu.add(a * g[:, None], 0.0, 0.8)
    mu.add(cut(s, 25.5, 30.0), 25.0 - OFF, 0.8)  # un temps retiré : le coup final (25,82 s) tombe sur l'impact du logo (22,5 s)
    # bruitages synchronisés
    m = sy.Mix(D)
    for i, t0 in enumerate([0.5, 1.0, 1.5, 2.0, 2.5]):
        m.add(sy.clack(), t0, 0.6 + i * 0.1, pan=(-0.3, 0.3, -0.15, 0.15, 0)[i], rev=0.5)
        d = 3.0 - t0; m.add(lp(sy.hum(d, 100 * (1 + i * 0.002)), 2500) * adsr(d, 0.25, 0.02), t0, 0.05 + i * 0.015, pan=(-0.5, 0.5, -0.25, 0.25, 0)[i])
    m.add(sy.riser(1.1, 400, 9000, (220, 1800)), 1.9, 0.45, rev=0.3)
    m.add(sy.boom(), 3.0, 0.7, rev=0.25); m.add(sy.crash(), 3.0, 0.25, rev=0.5)
    # une note par stade (si mineur pentatonique, la tonalité de la musique), sur les doubles-croches
    pent = [59, 62, 64, 66, 69, 71, 74, 76, 78, 81, 83, 86, 88, 90, 93, 95]
    for L, start in enumerate([3.5, 5.5, 7.5]):
        for k in range(16): m.add(sy.pluck(mf(pent[(k * (1 + L)) % 16 if L else k] + (0, 0, 0)[L]), 0.7), start + k * 0.125, 0.11 + L * 0.02, pan=np.sin(k * 1.7 + L) * 0.6, rev=0.6)
    m.add(sy.riser(1.0, 500, 8000, (300, 1200)), 8.5, 0.3, rev=0.3); m.add(sy.boom(2.2), 9.5, 0.6, rev=0.25)
    m.add(sy.riser(0.75, 300, 10000, (200, 2400)), 10.25, 0.5, rev=0.2); m.add(sy.whoosh(0.8, 200, 4000), 10.3, 0.4)
    m.add(sy.boom(2.0), 11.0, 0.8, rev=0.25); m.add(sy.crash(), 11.0, 0.3, rev=0.5)
    for t0 in [12.5, 13.5, 14.5, 15.5, 16.25, 17.0, 17.5]:
        m.add(sy.whoosh(0.34, 500, 7000), t0 - 0.2, 0.22); m.add(sy.sweep(90, 38, 0.6, 4) * np.exp(-tt(0.6) * 6), t0, 0.35, rev=0.2)
    m.add(sy.whoosh(0.6, 300, 6000), 17.65, 0.4); m.add(sy.boom(2.0), 18.0, 0.55, rev=0.3)
    for i in range(54):
        ta = 18.75 + (i / 53) ** 0.82 * 3.1; m.add(sy.tick(), ta - 0.03, 0.16 + 0.2 * i / 53, pan=np.sin(i * 2.4) * 0.7, rev=0.35)
    m.add(sy.riser(2.4, 250, 12000, (110, 1760)), 20.04, 0.6, rev=0.25)
    fx.add(m.render(), 0, 0.55); signature(fx)
    # clameur réelle : à l'arrivée des images, puis sur le but
    c = load('crowd_goal'); c /= np.abs(c).max()
    fx.add(cut(c, 0, 7.5, 0.3), 10.95, 0.22); fx.add(cut(c, 0, 7.5, 0.15), 15.5, 0.34)
    # commentaires
    vo.add(voice('vo_c1', 'commentateur', 2.2), 11.05, 0.5)
    vo.add(voice('vo_c3', 'commentateur', 1.7), 13.75, 0.5)
    vo.add(voice('vo_c4', 'commentateur', 2.3), 15.55, 0.6)
    vo.add(voice('vo_tag', 'signature', 4.6), 24.4, 0.5)
    return finish(mu, fx, vo, D)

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
    y = {'A': film_A, 'B': film_B}[sys.argv[1]](); sf.write(sys.argv[2], y, SR, subtype='PCM_24'); print(sys.argv[2], y.shape)
