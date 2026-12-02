# Ressources utilisées et droits

| Ressource | Emplacement | Origine | Droits |
|---|---|---|---|
| Logo Hexagoal TV | `logo/logo-hexagoal-tv.png` | Site officiel hexagoal-tv.pages.dev (880 × 246 px) | Propriété de la marque. Fichier bitmap : pour un affichage plus grand qu'à l'écran final, fournir le vectoriel. |
| Images de matchs (film A, 11–18 s) | `images_reelles/sequence_A/` (175 images) | Extraites du film modèle 4K transmis par e-mail (`hT3Ap….mp4`), montage : `07_production/montage_images_reelles.sh` | **Droits déclarés par le client** (« j'ai les droits des extraits de match, notre projet est fictif »). Joueurs, maillots, sponsors et panneaux publicitaires sont visibles : toute diffusion réelle suppose la licence de la Ligue, l'accord des clubs et le droit à l'image des joueurs. |
| Images fixes de matchs (film B, fonds d'écran de l'interface) | `images_reelles/fixes/` (8 images) | Idem | Idem |
| Captures d'interface | `ui/` | Site réel, capturé par `07_production/moteur/capture_ui.cjs` | Propriété de la marque. Les photos d'illustration du site (Wikimedia, Unsplash, dont un tifo avec marques UEFA) sont remplacées à la capture par les images fixes ci-dessus. Les écussons de clubs ne s'affichent pas (sigles à la place). |
| Contour de la France | `geo/metropole.geojson` | github.com/gregoiredavid/france-geojson (données IGN) | Licence Ouverte 2.0 (réutilisation commerciale permise, mention de la source recommandée) |
| Liste des 54 clubs | `07_production/moteur/prep_data.py` | `data/site.json` du site Hexagoal TV ; coordonnées des stades saisies à la main | Données factuelles. Seules des positions lumineuses apparaissent, aucun nom ni écusson de club. |
| Archivo (variable) | `fonts/` | github.com/google/fonts | SIL Open Font License 1.1 (`OFL-Archivo.txt`) |
| Inter (variable) | `fonts/` | github.com/google/fonts | SIL Open Font License 1.1 (`OFL-Inter.txt`) |
| three.js | `node_modules/three` | npm | MIT |
| Musique (v2), clameur de stade, voix | `audio_genere/` | Générées avec ElevenLabs (text-to-sound et synthèse vocale `eleven_v3`, voix prédéfinies « Charlie » et « Brian »), compte du client en **offre gratuite** | Usage **non commercial uniquement**, avec mention d'ElevenLabs. Convient au projet fictif ; une diffusion réelle exige une offre payante (ou un comédien et une musique sous licence). Aucune voix réelle n'est imitée. |
| Son du film B | `musique/film_B_son_tiktok.wav` (non versionné) | Extrait du TikTok indiqué par le client (@dk.xyz) ; morceau : « GONE, GONE / THANK YOU », Tyler, The Creator | **Titre commercial** : utilisable pour un projet fictif, licence nécessaire pour toute publication |
| Logos Ligue 1, Ligue 2 BKT, Ligue 3 | `logos_ligues/`, `verre/sdf_logos.png` | Fichiers fournis par le client ; tracé repris tel quel pour le moulage en verre (`verre/generer_sdf_logos.py`) | **Marques de la LFP et de la FFF** : accord nécessaire pour toute publication. Fichiers basse définition (environ 170 px pour la Ligue 1 et la Ligue 2) : des versions vectorielles donneraient des bords plus nets. |
| Appareils 3D du film B (téléphone, ordinateur, téléviseur) | `07_production/moteur/filmB.js` | **Dessins originaux**, sans marque ni modèle existant | Propriété du projet |
| Logos des 54 clubs (film A, introduction) | `clubs/originaux/`, `clubs/couleur/`, `clubs/preparer_logos.py` | Adresses référencées par le site Hexagoal TV : ESPN (Ligue 1, Ligue 2), TheSportsDB en pleine définition (Ligue 3) | **Marques des clubs** : accord nécessaire pour toute publication. Couleurs d'origine, même taille et même opacité pour tous, ordre alphabétique. |
| Mots en verre du film B | `verre/sdf_mots.png`, `verre/generer_sdf.py` | Générés à partir de la police Archivo (OFL) | Propriété du projet |
| Bruitages synchronisés, signature sonore | `07_production/audio/synth.py`, `mix.py` | **Création originale**, synthèse procédurale (numpy/scipy), aucun échantillon | Propriété du projet |

## Ce qui n'a pas été utilisé, et pourquoi
- **Les trois vidéos YouTube indiquées en cours de production** (chaînes officielles Ligue 1 McDonald's, Ligue 2 BKT, Ligue 3 Betclic) : YouTube exige une connexion et change de serveur à chaque requête ; le téléchargement n'a pas abouti. Pour les intégrer, déposer les fichiers sur le Drive.
- **Rendus 3D des tribunes** (première version) : retirés à la demande du client.
- **Photos Wikimedia Commons** de stades : recherche faite (41 candidates sous licence libre), téléchargement refusé par la limite de débit de Wikimedia ; abandonné.
- **Logo CANAL+** (visible sur la fiche App Store) : le site indique « partenariat envisagé, pas encore ouvert ».
- **« Storm II » (GENER8ION, Yung Lean)**, demandé pour le film A : impossible à récupérer (YouTube bloque le téléchargement ; Spotify ne fournit que des liens d'écoute). À fournir en fichier ; titre commercial, licence nécessaire pour toute publication.
- **Générateur de musique ElevenLabs** : réservé aux offres payantes.
- **Références YouTube** (`02_references/`) : consultées par recherche, rien n'a été téléchargé ni intégré.

## Points de droit à faire valider avant diffusion
0. **Images de matchs** : voir la première ligne du tableau.
1. Usage des dénominations « Ligue 1 », « Ligue 2 », « Ligue 3 » (marques de la LFP / FFF).
2. Mention « Sur iPhone » (marque Apple : respecter les règles d'usage, ou remplacer par « Sur mobile »).
3. Mention légale du prix (film B).
