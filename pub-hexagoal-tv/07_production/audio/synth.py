"""Bande-son originale Hexagoal TV — synthèse 100 % procédurale (numpy/scipy), aucun échantillon tiers.
usage : python3 synth.py A|B sortie.wav
Les repères temporels reprennent ceux de moteur/filmA.js et filmB.js (120 BPM, noire = 0,5 s)."""
import sys, numpy as np
from scipy import signal
SR = 48000
rs = np.random.RandomState(54)
def n_(d): return int(round(d * SR))
def tt(d): return np.arange(n_(d)) / SR
def mf(m): return 440.0 * 2 ** ((m - 69) / 12)
def sos(kind, f, order=2): return signal.butter(order, np.array(f) / (SR / 2), kind, output='sos')
def lp(x, f, o=2): return signal.sosfilt(sos('low', f, o), x)
def hp(x, f, o=2): return signal.sosfilt(sos('high', f, o), x)
def bp(x, lo, hi, o=2): return signal.sosfilt(sos('band', [lo, hi], o), x)
def white(d): return rs.randn(n_(d))
def pink(d):
    x = white(d); X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); f[0] = f[1]
    y = np.fft.irfft(X / np.sqrt(f), len(x)); return y / np.abs(y).max()
def adsr(d, a=0.01, r=0.1, curve=1.0):
    t = tt(d); e = np.minimum(t / max(a, 1e-4), 1) * np.minimum((d - t) / max(r, 1e-4), 1); return np.clip(e, 0, 1) ** curve
def sweep(f0, f1, d, k=4.0):
    t = tt(d); f = f1 + (f0 - f1) * np.exp(-t * k / d * 3); return np.sin(2 * np.pi * np.cumsum(f) / SR)
def saw(f, d, nh=24, det=0.0):
    t = tt(d); y = np.zeros_like(t)
    for h in range(1, nh + 1):
        if f * h > 12000: break
        y += np.sin(2 * np.pi * f * (1 + det) * h * t + h) / h
    return y * 0.6

class Mix:
    def __init__(s, dur): s.dur = dur; s.dry = np.zeros((n_(dur) + SR * 4, 2)); s.wet = np.zeros_like(s.dry)
    def add(s, x, t, g=1.0, pan=0.0, rev=0.0):
        i = n_(t)
        if i < 0: x = x[-i:]; i = 0
        if x.ndim == 1:
            l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4); x = np.stack([x * l, x * r], 1) * 1.414
        j = min(i + len(x), len(s.dry)); x = x[: j - i] * g
        s.dry[i:j] += x; s.wet[i:j] += x * rev
    def render(s):
        d = 2.6; t = tt(d); ir = np.stack([rs.randn(len(t)), rs.randn(len(t))], 1) * np.exp(-t * 2.4)[:, None]
        ir[: n_(0.012)] *= 0.2; ir = np.stack([lp(hp(ir[:, c], 180), 6500) for c in (0, 1)], 1); ir /= np.sqrt((ir ** 2).sum(0)).max()
        wet = np.stack([signal.fftconvolve(s.wet[:, c], ir[:, c])[: len(s.dry)] for c in (0, 1)], 1)
        y = s.dry + wet * 0.55; return y[: n_(s.dur)]

# ── instruments ─────────────────────────────────────────────
def kick(g=1.0): return (sweep(125, 43, 0.38, 5) * np.exp(-tt(0.38) * 9) + hp(white(0.38), 2500) * np.exp(-tt(0.38) * 220) * 0.25) * g
def boom(d=2.6): return (sweep(78, 27, d, 2.2) * np.exp(-tt(d) * 1.7) + lp(white(d), 320) * np.exp(-tt(d) * 3.2) * 0.9) * adsr(d, 0.004, 0.3)
def crash(d=2.2): return hp(white(d), 3500) * np.exp(-tt(d) * 3.0) * 0.5
def clack():
    d = 0.5; t = tt(d); y = bp(white(d), 1800, 5200) * np.exp(-t * 140) * 0.9 + sweep(160, 55, d, 6) * np.exp(-t * 22) * 0.8
    y += np.sin(2 * np.pi * 3100 * t) * np.exp(-t * 90) * 0.12; return y
def hum(d, f=100.0):  # bourdonnement de projecteurs
    t = tt(d); y = sum(np.sin(2 * np.pi * f * h * t + h * 1.3) / h ** 1.2 for h in (1, 2, 3, 5, 7)); return y * 0.25
def hat(g=1.0): return hp(white(0.06), 7500) * np.exp(-tt(0.06) * 95) * g
def snare(): d = 0.5; t = tt(d); return bp(white(d), 900, 6000) * np.exp(-t * 13) * 0.8 + sweep(240, 150, d, 6) * np.exp(-t * 26) * 0.5
def tom(f=110): d = 0.45; t = tt(d); return sweep(f * 1.7, f, d, 6) * np.exp(-t * 9) + lp(white(d), 900) * np.exp(-t * 40) * 0.3
def pluck(f, d=1.1):
    t = tt(d); y = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6) + 0.2 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t * 10)
    return y * np.exp(-t * 5.5) * adsr(d, 0.003, 0.05) * 0.95
def bell(f, d=3.5):
    t = tt(d); y = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * k) for r, a, k in ((1, 1, 1.3), (2.0, 0.5, 2.2), (2.99, 0.3, 3.5), (4.2, 0.16, 5), (5.4, 0.1, 7)))
    return y * adsr(d, 0.004, 0.2) * 0.6
def bass(f, d, cut=260): return lp(saw(f, d, 18) + np.sin(2 * np.pi * f / 2 * tt(d)) * 0.4, cut * 2.2, 2) * adsr(d, 0.006, 0.05) * 0.8
def pad(ms, d, cut=1400, a=0.6, r=1.0):
    y = np.zeros((n_(d), 2))
    for m in ms:
        f = mf(m)
        for det, pan in ((-0.004, -0.7), (0.0, 0.0), (0.0045, 0.7)):
            v = lp(saw(f, d, 16, det), cut, 2); y[:, 0] += v * np.cos((pan + 1) * np.pi / 4); y[:, 1] += v * np.sin((pan + 1) * np.pi / 4)
    return y * adsr(d, a, r)[:, None] / max(len(ms), 1) * 1.9
def braam(ms, d=3.0):
    y = sum(saw(mf(m), d, 30, det) for m in ms for det in (-0.006, 0.006))
    y = np.tanh(lp(y, 900, 2) * 1.6) * adsr(d, 0.03, 0.5) * np.exp(-tt(d) * 0.9); return y * 0.4
def riser(d, f0=300, f1=7000, tone=(180, 1400)):
    t = tt(d); x = white(d); y = np.zeros_like(t); cs = np.geomspace(f0, f1, 9)
    for i, c in enumerate(cs):
        w = np.exp(-((t / d * (len(cs) - 1) - i) ** 2) / 0.7); y += bp(x, c * 0.75, min(c * 1.3, 20000)) * w
    f = tone[0] * (tone[1] / tone[0]) ** (t / d) ** 1.5; y = y * 0.6 + np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.18
    return y * (t / d) ** 2.2
def whoosh(d=0.6, lo=400, hi=6000):
    t = tt(d); y = bp(white(d), lo, hi) * np.sin(np.pi * t / d) ** 2.5; pan = np.linspace(-0.8, 0.8, len(t))
    return np.stack([y * np.cos((pan + 1) * np.pi / 4), y * np.sin((pan + 1) * np.pi / 4)], 1)
def tick(): t = tt(0.09); return (np.sin(2 * np.pi * 2140 * t) + 0.6 * np.sin(2 * np.pi * 3420 * t) + 0.35 * np.sin(2 * np.pi * 5310 * t)) * np.exp(-t * 85) * 0.3 + hp(white(0.09), 5000) * np.exp(-t * 500) * 0.3
def crowd(d, swell=None):
    y = np.zeros((n_(d), 2)); t = tt(d)
    for c in (0, 1):
        x = pink(d); v = np.zeros_like(x)
        for lo, hi, g in ((250, 700, 1.0), (700, 1600, 0.8), (1600, 3400, 0.35)):
            m = 0.6 + 0.4 * np.interp(t, np.linspace(0, d, int(d * 2.5) + 2), rs.rand(int(d * 2.5) + 2)); v += bp(x, lo, hi) * m * g
        y[:, c] = v
    y /= np.abs(y).max() / 1.7; return y * (swell if swell is not None else 1.0)[:, None] if swell is not None else y

def score_A():
    D = 30.0; m = Mix(D); B = 0.5; S = 0.125
    # 0–3 : obscurité, rampe de projecteurs
    m.add(lp(pink(4.0), 220) * adsr(4.0, 1.2, 1.0), 0, 0.5)
    m.add(np.sin(2 * np.pi * mf(26) * tt(3.2)) * adsr(3.2, 1.5, 0.2), 0, 0.22)
    for i, t0 in enumerate([0.5, 1.0, 1.5, 2.0, 2.5]):
        m.add(clack(), t0, 0.55 + i * 0.1, pan=(-0.3, 0.3, -0.15, 0.15, 0)[i], rev=0.5)
        d = 3.0 - t0; m.add(lp(hum(d, 100 * (1 + i * 0.002)), 2500) * adsr(d, 0.25, 0.02) * np.linspace(0.6, 1.0, n_(d)), t0, 0.07 + i * 0.02, pan=(-0.5, 0.5, -0.25, 0.25, 0)[i])
    m.add(riser(1.1, 400, 9000, (220, 1800)), 1.9, 0.5, rev=0.3)
    # 3.0 : la France s'allume
    m.add(boom(), 3.0, 1.0, rev=0.25); m.add(crash(), 3.0, 0.35, rev=0.5); m.add(braam([26, 38, 45], 2.6), 3.0, 0.5, rev=0.4)
    # 3.5–9.5 : trois vagues de lumières — une note par stade
    arp = [0, 3, 7, 10, 12, 15, 19, 22, 24, 22, 19, 24, 27, 31, 34, 36]
    for L, (start, root, chord) in enumerate([(3.5, 50, [38, 50, 53, 57, 62]), (5.5, 46, [34, 46, 50, 53, 58]), (7.5, 53, [41, 53, 57, 60, 65])]):
        m.add(pad(chord, 2.25, 900 + L * 500, 0.3, 0.5), start, 0.16 + L * 0.03, rev=0.4)
        scale = {0: [0, 3, 7, 10], 1: [0, 4, 7, 9], 2: [0, 4, 7, 9]}[L]
        for k in range(16):
            deg = scale[k % 4] + 12 * (k // 4) * (1 if L < 2 else 1); note = root + deg + (12 if L == 2 else 0) - (12 if k // 4 == 3 else 0)
            m.add(pluck(mf(note)), start + k * S, 0.30 + L * 0.04, pan=np.sin(k * 1.7) * 0.6, rev=0.55)
        for b in range(4):
            m.add(kick(0.55 + L * 0.2), start + b * B, 0.5)
            m.add(bass(mf(chord[0]), B * 0.9), start + b * B, 0.28 + L * 0.06)
            if L >= 1:
                m.add(bass(mf(chord[0]), B * 0.4), start + b * B + B / 2, 0.2)
        if L >= 1:
            for k in range(16): m.add(hat(0.5 + 0.5 * (k % 2 == 0)), start + k * S, 0.10 + 0.04 * L, pan=0.3)
        if L == 2:
            for k, f in ((12, 150), (13, 130), (14, 110), (15, 95)): m.add(tom(f), start + k * S, 0.35 + k * 0.01, pan=(k - 13.5) * 0.3, rev=0.3)
    m.add(riser(1.0, 500, 8000, (300, 1200)), 8.5, 0.4, rev=0.3)
    # 9.5 : « 54 clubs »
    m.add(boom(2.2), 9.5, 0.95, rev=0.25); m.add(crash(1.8), 9.5, 0.3, rev=0.5); m.add(braam([24, 36, 43, 48], 1.6), 9.5, 0.5, rev=0.4)
    m.add(pad([36, 48, 52, 55, 60, 64], 1.5, 2400, 0.05, 0.4), 9.5, 0.22, rev=0.4)
    m.add(riser(0.75, 300, 10000, (200, 2400)), 10.25, 0.7, rev=0.2); m.add(whoosh(0.8, 200, 4000), 10.3, 0.5)
    # 11–18 : les stades
    sw = np.interp(tt(7.6), [0, 0.3, 2, 6.6, 7.2, 7.6], [0, 1, 0.7, 1.0, 0.8, 0]); m.add(crowd(7.6, sw), 10.9, 0.26, rev=0.3)
    m.add(boom(2.0), 11.0, 1.0, rev=0.25); m.add(crash(), 11.0, 0.4, rev=0.5)
    for bar, (t0, chord) in enumerate([(11, [38, 50, 53, 57, 62, 65]), (13, [34, 46, 50, 53, 58, 62]), (15, [41, 53, 57, 60, 65, 69]), (17, [36, 48, 52, 55, 60, 64])]):
        d = 2.0 if bar < 3 else 1.0
        m.add(pad(chord, d + 0.1, 2200 + bar * 400, 0.05, 0.25), t0, 0.24, rev=0.35)
        for k in range(int(d / S)):
            if k in (0, 6, 10): m.add(kick(), t0 + k * S, 0.85)
            if k == 8: m.add(snare(), t0 + k * S, 0.55, rev=0.5)
            if k % 2 == 0: m.add(bass(mf(chord[0]), S * 1.7, 320), t0 + k * S, 0.36 * (0.5 if k in (0, 6, 10) else 1))
            m.add(hat(0.6 if k % 2 else 1.0), t0 + k * S, 0.12, pan=0.35)
            if bar < 3 and k in (14, 15): m.add(tom(120 - (k - 14) * 25), t0 + k * S, 0.45, pan=-0.3 + (k - 14) * 0.6, rev=0.3)
        if bar < 3:
            for k, dg in enumerate([0, 7, 12, 7, 15, 12, 7, 12]): m.add(pluck(mf(chord[1] + 12 + dg), 0.6), t0 + k * 0.25, 0.16, pan=np.sin(k * 2.1) * 0.5, rev=0.5)
    for k in range(8): m.add(snare(), 17 + k * S, 0.2 + k * 0.05, rev=0.4); m.add(tom(90 + k * 12), 17 + k * S, 0.25 + k * 0.03, pan=np.sin(k) * 0.4)
    for t0 in [12.5, 13.5, 14.5, 15.5, 16.25, 17.0, 17.5]:
        m.add(whoosh(0.34, 500, 7000), t0 - 0.2, 0.3); m.add(sweep(90, 38, 0.6, 4) * np.exp(-tt(0.6) * 6), t0, 0.5, rev=0.2)
    m.add(riser(0.9, 600, 11000, (400, 2600)), 17.1, 0.55, rev=0.2)
    # 18–22.5 : les 54 tuiles s'assemblent — respiration puis montée
    m.add(boom(2.4), 18.0, 0.9, rev=0.3); m.add(crash(2.4), 18.0, 0.3, rev=0.6)
    m.add(pad([33, 45, 52, 57, 60, 64], 4.6, 1100, 1.2, 0.15) * np.linspace(0.5, 1.2, n_(4.6))[:, None], 18.0, 0.2, rev=0.5)
    m.add(np.sin(2 * np.pi * mf(33) * tt(4.4)) * adsr(4.4, 0.6, 0.05), 18.05, 0.3)
    for i in range(54):
        ta = 18.75 + (i / 53) ** 0.82 * 3.1; m.add(tick(), ta - 0.03, 0.22 + 0.25 * i / 53, pan=np.sin(i * 2.4) * 0.7, rev=0.35)
        if i % 3 == 0: m.add(pluck(mf(69 + [0, 4, 7, 12, 16, 19][(i // 3) % 6]), 0.4), ta, 0.08 + 0.1 * i / 53, pan=np.cos(i) * 0.5, rev=0.6)
    for k in range(12): m.add(kick(0.7), 20.5 + k * (0.25 if k < 4 else 0.125) - (0 if k < 4 else 0.5), 0.3 + k * 0.04)
    m.add(riser(2.4, 250, 12000, (110, 1760)), 20.04, 0.95, rev=0.25)
    # 22.5 : impact — signature sonore : trois notes (trois championnats), un accord (une destination)
    m.add(boom(3.2), 22.5, 1.25, rev=0.3); m.add(crash(3.0), 22.5, 0.5, rev=0.6); m.add(braam([26, 38, 45, 50], 3.2), 22.5, 0.62, rev=0.45)
    for i, (dt, note) in enumerate([(0.5, 66), (0.75, 69), (1.0, 74)]):
        m.add(bell(mf(note)) + bell(mf(note + 12)) * 0.4, 22.5 + dt, 0.5, pan=(-0.35, 0.35, 0)[i], rev=0.7)
    m.add(pad([38, 45, 50, 54, 57, 62, 66], 6.6, 2600, 0.5, 3.2), 23.5, 0.34, rev=0.5)
    m.add(bell(mf(62), 4.5) + bell(mf(78), 4.5) * 0.5, 23.5, 0.42, rev=0.8)
    m.add(np.sin(2 * np.pi * mf(26) * tt(6.0)) * adsr(6.0, 0.3, 3.5), 23.5, 0.26)
    m.add(bell(mf(86), 3.0), 25.7, 0.12, pan=0.3, rev=0.9)  # scintillement sur l'appel à l'action
    return m.render()

def score_B():
    D = 30.0; m = Mix(D); B = 0.5; S = 0.125
    m.add(lp(pink(3.4), 220) * adsr(3.4, 1.0, 0.6), 0, 0.45); m.add(np.sin(2 * np.pi * mf(26) * tt(3.1)) * adsr(3.1, 1.2, 0.1), 0, 0.2)
    # accroche : trois lumières, trois endroits — trois notes qui ne se résolvent pas
    for i, (t0, note) in enumerate([(0.5, 62), (1.0, 65), (1.5, 68)]):
        m.add(clack(), t0, 0.4, pan=(-0.6, 0.5, -0.2)[i], rev=0.5); m.add(bell(mf(note), 2.2), t0, 0.42, pan=(-0.6, 0.5, -0.2)[i], rev=0.7)
    m.add(riser(0.9, 300, 9000, (200, 1800)), 2.1, 0.6, rev=0.3); m.add(whoosh(0.8, 300, 5000), 2.2, 0.4)
    m.add(boom(), 3.0, 1.0, rev=0.25); m.add(crash(), 3.0, 0.35, rev=0.5); m.add(braam([26, 38, 45], 2.4), 3.0, 0.5, rev=0.4)
    # 3–19 : le produit — pulsation mi-tempo, un cran d'intensité à chaque écran
    prog = [[38, 50, 53, 57, 62, 65], [34, 46, 50, 53, 58, 62], [41, 53, 57, 60, 65, 69], [36, 48, 52, 55, 60, 64]]
    for bar in range(8):
        t0 = 3.0 + bar * 2.0; chord = prog[bar % 4]; lvl = min(bar // 2, 3)
        m.add(pad(chord, 2.1, 1500 + lvl * 450, 0.08, 0.3), t0, 0.2 + lvl * 0.015, rev=0.4)
        for k in range(16):
            tk = t0 + k * S
            if bar == 0 and k < 4: continue
            if k in (0, 6, 10): m.add(kick(), tk, 0.62 + lvl * 0.07)
            if k == 8 and lvl >= 1: m.add(snare(), tk, 0.34 + lvl * 0.06, rev=0.5)
            if k % 2 == 0: m.add(bass(mf(chord[0]), S * 1.7, 300), tk, 0.3 * (0.5 if k in (0, 6, 10) else 1))
            if lvl >= 1: m.add(hat(0.6 if k % 2 else 1.0), tk, 0.08 + lvl * 0.02, pan=0.35)
            if lvl >= 2 and k in (14, 15) and bar % 2 == 1: m.add(tom(120 - (k - 14) * 25), tk, 0.4, pan=-0.3 + (k - 14) * 0.6, rev=0.3)
        for k, dg in enumerate([0, 7, 12, 7, 15, 12, 19, 12]): m.add(pluck(mf(chord[1] + 12 + dg), 0.6), t0 + k * 0.25, 0.15 + lvl * 0.02, pan=np.sin(k * 2.1 + bar) * 0.5, rev=0.5)
    for t0 in (7.0, 11.0, 15.0):
        m.add(whoosh(0.5, 400, 7000), t0 - 0.32, 0.4); m.add(sweep(90, 36, 0.8, 4) * np.exp(-tt(0.8) * 5), t0, 0.6, rev=0.2); m.add(crash(1.2), t0, 0.14, rev=0.5)
    for i in range(3): m.add(tick(), 15.0 + i * 0.13 + 0.9, 0.3, pan=(-0.4, 0, 0.4)[i], rev=0.4)
    # 19–22.5 : le prix — respiration, puis montée
    m.add(whoosh(0.6, 300, 6000), 18.65, 0.45); m.add(boom(2.2), 19.0, 0.85, rev=0.3); m.add(crash(2.0), 19.0, 0.25, rev=0.6)
    m.add(pad([33, 45, 52, 57, 60, 64], 3.6, 1300, 0.6, 0.15) * np.linspace(0.6, 1.25, n_(3.6))[:, None], 19.0, 0.22, rev=0.5)
    m.add(bell(mf(69), 2.5) + bell(mf(76), 2.5) * 0.5, 19.45, 0.3, rev=0.7)
    for k in range(12): m.add(kick(0.7), 20.5 + k * (0.25 if k < 4 else 0.125) - (0 if k < 4 else 0.5), 0.3 + k * 0.04)
    m.add(riser(2.4, 250, 12000, (110, 1760)), 20.04, 0.9, rev=0.25)
    # 22.5 : même signature que le film A
    m.add(boom(3.2), 22.5, 1.25, rev=0.3); m.add(crash(3.0), 22.5, 0.5, rev=0.6); m.add(braam([26, 38, 45, 50], 3.2), 22.5, 0.62, rev=0.45)
    for i, (dt, note) in enumerate([(0.5, 66), (0.75, 69), (1.0, 74)]):
        m.add(bell(mf(note)) + bell(mf(note + 12)) * 0.4, 22.5 + dt, 0.5, pan=(-0.35, 0.35, 0)[i], rev=0.7)
    m.add(pad([38, 45, 50, 54, 57, 62, 66], 6.6, 2600, 0.5, 3.2), 23.5, 0.34, rev=0.5)
    m.add(bell(mf(62), 4.5) + bell(mf(78), 4.5) * 0.5, 23.5, 0.42, rev=0.8)
    m.add(np.sin(2 * np.pi * mf(26) * tt(6.0)) * adsr(6.0, 0.3, 3.5), 23.5, 0.26)
    m.add(bell(mf(86), 3.0), 25.7, 0.12, pan=0.3, rev=0.9)
    return m.render()

def master(y, dur):
    y = y[: n_(dur)]; y = np.stack([hp(y[:, c], 28, 2) for c in (0, 1)], 1)
    y = np.stack([y[:, c] - 0.5 * lp(y[:, c], 140, 2) + 0.35 * hp(y[:, c], 3500, 1) for c in (0, 1)], 1)   # équilibre : moins d'infra, plus de présence (écoute TV)
    y /= np.abs(y).max() / 0.9; y = np.tanh(y * 1.9) / np.tanh(1.9)       # écrêtage doux : densité « bande-annonce »
    y *= 0.5 / np.abs(y).max()                                           # -6 dBFS : la normalisation R128 se fait à l'export
    f = n_(0.35); y[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5; y[: n_(0.01)] *= np.linspace(0, 1, n_(0.01))[:, None]
    return y

if __name__ == '__main__':
    import soundfile as sf
    which, out = sys.argv[1], sys.argv[2]
    y = master({'A': score_A, 'B': score_B}[which](), 30.0)
    sf.write(out, y, SR, subtype='PCM_24'); print(out, y.shape, 'peak', np.abs(y).max())
