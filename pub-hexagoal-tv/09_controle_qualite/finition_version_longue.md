# Film A, version longue (46,5 s) — passe de finition

Fichier : `08_exports/HEXAGOAL_TV_A_L-Hexagone-s-allume_45s_VERSION-LONGUE_WEB.mp4` (45,6 s depuis le dernier recalage : drop à 15,95 s, quatre titres toutes les deux mesures, sans point final ni filet) · 1920 × 1080 · 25 i/s · H.264 High, 14,6 Mb/s · AAC 320 kb/s · -16 LUFS.
Mesures : `mesures_version_longue.txt`. Planche du film (1,5 image/s) : `planche_film_A_version_longue.jpg`.

## Ce qui a été fait

| Axe | Avant | Après |
|---|---|---|
| **Logo** | PNG 880 × 246 px du site, bords flous, traces de compression, ligne violette parasite à droite ; affiché à travers halo, aberration chromatique et grain | Reconstruction à 4× (3520 × 984) : mêmes formes (iso-contour d'origine), bords redéfinis, bruit de compression retiré, ligne parasite supprimée (`06_ressources/logo/reconstruction_logo.py`). Affiché plus grand (960 px), sans aberration chromatique, grain réduit, reflet plus fin. |
| **Textes des séquences de football** | 124 px, graisse 800, très large, monté par un cache | 84 px (-32 %), graisse 700, moins large, en pied d'image à gauche, petit filet vert ; fondu avec légère montée et interlettrage qui se resserre ; sortie en fondu ; ombre douce pour la lisibilité |
| **Autres titres** | « LIGUE n » 112 px, « 54 CLUBS. » 134 px | 92 px et 104 px, pour une hiérarchie cohérente |
| **Calage musique / image** | Deux plans de 3 temps décalaient les coupes sur les temps faibles entre 24 et 31 s | Tous les plans durent 2 ou 4 temps ; coupes mesurées aux temps 4, 14, 16, 18, 24, 28, 34, 36 ; chaque texte arrive sur un début de mesure |
| **Images de matchs** | Dominante froide, assombrissement marqué, éclair et flou à chaque coupe | Couleurs naturelles, netteté douce sans halo, noirs plus profonds, éclair réservé au drop, mise au point plus brève |
| **Effets** | Éclairs blancs appuyés, point chaud bleu sur l'anneau, grain 0,034 | Éclairs réduits d'un tiers, lumière d'appoint de l'anneau divisée par 2,5, grain 0,020, aberration chromatique divisée par deux |
| **Écran final** | Logo, signature, championnats, bouton | Logo plus grand, signature, championnats, **prix**, bouton avec pictogramme, mention ; apparitions en fondu échelonné ; fond bleu nuit plus profond |
| **Encodage** | CRF 18, 12 Mb/s max | CRF 16, 15 Mb/s max, AAC 320 kb/s |

Structure, concept, plans et formulations conservés. Seul changement de contenu : le plan du ballon dans le but (0,4 s) a été retiré et deux plans raccourcis d'un temps, pour que toutes les coupes tombent sur les temps forts.

## Contrôle final

- Durée 46,52 s, 1 163 images, aucun gel ; le seul noir est l'ouverture (0,5 s).
- Aucun texte coupé : marges de 150 px à gauche, 54 px minimum en bas.
- Écran final : 8,7 s ; prix et bouton lisibles pendant environ 4,5 s.
- Loudness -16,0 LUFS, pic vrai -6,6 dBTP, pas d'écrêtage.

## Limites et points à valider

1. **Logo** : c'est une reconstruction à partir d'un fichier basse définition, pas le logo source. Les angles sont légèrement plus ronds que sur un vectoriel. **Le fichier vectoriel (SVG, AI, PDF) reste nécessaire** pour un rendu parfait.
2. **Prix** : « Dès 12,99 € / mois* » vient du site ; c'est le tarif étudiant (offre standard à 19,99 €). Montant et mention **à valider** ; ils se changent en une ligne dans `07_production/moteur/endcard.js`.
3. **Écoute** : le calage a été vérifié par la mesure, pas à l'oreille. Le raccord musical à 16,8 s (intro → drop) et le niveau des supporters sont à juger par vous.
4. **Images de matchs** : source déjà compressée ; la netteté ajoutée reste volontairement légère.
5. **« Storm II »** : titre commercial, licence nécessaire pour toute publication.
