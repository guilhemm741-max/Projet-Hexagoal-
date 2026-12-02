# Hexagoal TV — production vidéo

Publicités de la plateforme (fictive) Hexagoal TV : Ligue 1, Ligue 2 et Ligue 3 réunies. Projet terminé le 2 décembre 2026.
Site de référence : https://hexagoaltv.pages.dev (sans tiret ; l'ancienne adresse `hexagoal-tv.pages.dev` n'affiche pas les logos des clubs).

## Les trois films finaux (`08_exports/`)

| Film | Fichier | Format | Musique |
|---|---|---|---|
| **A — « L'Hexagone s'allume »** : la France s'allume stade par stade, 54 clubs, images réelles de matchs | `HEXAGOAL_TV_A_L-Hexagone-s-allume_57s_VERSION-LONGUE_WEB.mp4` | 16:9, 57,4 s | « Run Boy Run » (Woodkid), 134 BPM |
| **B — « Verre liquide »** : une matière de verre devient les championnats, puis l'application | `HEXAGOAL_TV_B_Verre-liquide_41s_WEB.mp4` | 16:9, 40,9 s | son TikTok fourni par le client, 152,66 BPM |
| **C — « Une seule destination »** : on entre dans le site, puis dans le Parc des Princes en 3D | `HEXAGOAL_TV_C_Une-seule-destination_47s_VERTICAL_WEB.mp4` | 9:16, 46,6 s | « Run Boy Run », 134 BPM |

`08_exports/versions_precedentes/` : versions remplacées (film A en 30 s, 45 s et 51 s sur « Storm II », film C court de 25 s, premier edit TikTok d'Ilyes Housni, jugé insuffisant).

## Où trouver quoi

| Dossier | Contenu |
|---|---|
| `01_analyse/` à `04_concepts/` | Analyse des vidéos d'origine, références, direction artistique, concepts |
| `05_script_storyboard/` | Storyboards des films A, B et C |
| `06_ressources/clubs/` | Logos des 54 clubs vérifiés pour 2026-27 (`SOURCES.md`) |
| `06_ressources/ui/` | Captures du site actuel utilisées par le film B |
| `06_ressources/ui2/` | Captures du site actuel, bloc par bloc, utilisées par le film C |
| `06_ressources/ui_ancien/` | Captures de l'ancien site (sans logos), gardées pour mémoire |
| `06_ressources/visite_3d/` | Visite 3D du Parc des Princes filmée sur le site (film C) |
| `06_ressources/images_reelles/` | Images de matchs du film A |
| `06_ressources/musique/` | Musiques : **non versionnées** (titres commerciaux), à redéposer pour recalculer |
| `06_ressources/LICENCES.md` | Origine et droits de chaque ressource |
| `07_production/moteur/` | Les films, en code : `filmA.js`, `filmB.js`, `filmC.js` ; anciennes versions dans `archives/` |
| `07_production/audio/` | Bandes-son (`mix.py`) |
| `07_production/rendu/` | Fichiers de calcul intermédiaires (non versionnés) |
| `09_controle_qualite/` | Rapports de contrôle, premier README du projet |
| `10_tiktok_housni/` | Premier edit TikTok (script de montage) |

## Recalculer un film

```bash
npm install                      # à la racine du dépôt (three.js)
cd pub-hexagoal-tv/07_production/moteur
node render.cjs A sortie.mov --q=long=1      # film A, version longue
node render.cjs B sortie.mov                 # film B
node render.cjs C sortie.mov --q=v=1         # film C, vertical
```

Chaque image est calculée à partir du temps de la musique (un seul tempo par film) ; ffmpeg assemble ensuite l'image et le son.

## À savoir

- Projet fictif réalisé pour un jury : les musiques, les logos des clubs et des ligues et les images de matchs ne sont pas libres pour une diffusion réelle.
- Les films ont été contrôlés sur planches d'images et par mesure du son, pas visionnés en continu par l'outil qui les a produits.
