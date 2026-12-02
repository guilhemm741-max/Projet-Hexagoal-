# Hexagoal TV — production publicitaire

Deux films de 30 s (16:9, 1920 × 1080, 25 i/s) reconstruits à partir des créations transmises par e-mail.

| Film | Rôle | Remplace |
|---|---|---|
| **A — « L'Hexagone s'allume »** | Film de marque | La publicité classique (`HEXAGOAL_TV_30s_16x9.mp4`) |
| **B — « Une seule destination »** | Film produit | La publicité MotionLab (`5ae99….mp4`) |

## Dossier
| Dossier | Contenu |
|---|---|
| `01_analyse/` | Analyse des quatre vidéos d'origine, diagnostic, planches-contact |
| `02_references/` | Références audiovisuelles (liens YouTube) et spécifications de diffusion |
| `03_direction_artistique/` | Charte : palette, lumière, typographie, motif, identité sonore |
| `04_concepts/` | Trois concepts étudiés, évaluation, concept final |
| `05_script_storyboard/` | Script et storyboard plan par plan des deux films |
| `06_ressources/` | Logo, polices, géodonnées, images réelles de matchs, captures d'interface, `LICENCES.md` |
| `07_production/` | Projet : moteur de rendu (`moteur/`), bande-son (`audio/`), scripts d'export et de contrôle |
| `08_exports/` | Films finaux |
| `09_controle_qualite/` | Rapport de contrôle |

## Refaire ou modifier un film
Tout est du code : chaque image est calculée à partir du temps, la bande-son est synthétisée. Rien n'est figé dans un logiciel propriétaire.

```bash
npm install                                             # à la racine du dépôt (three.js)
cd pub-hexagoal-tv/07_production
python3 moteur/prep_data.py                             # carte + 54 clubs
./montage_images_reelles.sh <film_modele_4K.mp4>        # séquence d'images réelles du film A
node moteur/capture_ui.cjs                              # recapture l'interface du site (film B)
node moteur/render.cjs A rendu/A_video.mov              # rendu image par image (Playwright + Chromium requis)
./export.sh A                                           # son, normalisation, exports
python3 qc.py ../08_exports/*.mp4 ../08_exports/*.mov
```

- Textes, durées, couleurs : `moteur/filmA.js`, `moteur/filmB.js`, `moteur/endcard.js` (les repères temporels sont dans `CUE`).
- Musique : `audio/synth.py` (mêmes repères).
- Aperçu rapide : `node moteur/render.cjs A dossier/ --scale=0.5 --stills=4.6,12.9,26`.
- Python : `numpy`, `scipy`, `soundfile`. Outils : `ffmpeg`.

Le master ProRes 422 HQ (environ 700 Mo par film) dépasse la limite de GitHub : `export.sh` le produit dans `07_production/rendu/`, qui n'est pas versionné.
