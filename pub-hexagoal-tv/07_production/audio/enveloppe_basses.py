"""Enveloppe des basses du son du film B, pour piloter l'image directement par la musique.
Sortie : moteur/data/film_B_basses.json — 100 valeurs par seconde, 0 → 1 (énergie sous 140 Hz, attaque immédiate, chute douce)."""
import subprocess, json, os, numpy as np
from scipy import signal
here = os.path.dirname(os.path.abspath(__file__)); sr = 22050
y = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(here, '../../06_ressources/musique/film_B_son_tiktok.wav'), '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)
lo = signal.sosfilt(signal.butter(4, 140 / (sr / 2), 'low', output='sos'), y)
n = int(len(y) / sr * 100); e = np.array([np.sqrt((lo[int(i * sr / 100):int((i + 2) * sr / 100)] ** 2).mean()) for i in range(n)])
e = e / np.percentile(e, 99.5); e = np.clip(e, 0, 1) ** 0.8
out = np.zeros(n); v = 0.0
for i in range(n): v = max(e[i], v * 0.93); out[i] = v                 # attaque instantanée, chute ≈ 0,15 s
d = np.maximum(np.diff(np.concatenate([[0], e])), 0); pk, _ = signal.find_peaks(d, height=0.16, distance=12)
json.dump({'rate': 100, 'env': [round(float(x), 3) for x in out], 'hits': [round(i / 100, 2) for i in pk]}, open(os.path.join(here, '../moteur/data/film_B_basses.json'), 'w'))
P = 60 / 152.66; print(len(out), 'valeurs ;', len(pk), 'coups ; premiers (en temps) :', [round((i / 100 - 0.05) / P, 1) for i in pk[:14]])
