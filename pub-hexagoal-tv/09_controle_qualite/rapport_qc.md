# Rapport de contrôle qualité

Mesures brutes : `mesures.txt` (produit par `07_production/qc.py`). Planches des films finaux (2 images/s) : `planche_film_A.jpg`, `planche_film_B.jpg`.

## Ce qui a été contrôlé, et comment

| Point | Film A | Film B | Méthode |
|---|---|---|---|
| Durée | 30,000 s · 750 images | 30,000 s · 750 images | ffprobe, comptage réel des images |
| Image | 1920 × 1080, 25 i/s progressif, BT.709 | idem | ffprobe |
| Loudness master TV | -23,0 LUFS · LRA 6,4 LU · pic vrai -10,9 dBTP | -23,0 LUFS · LRA 5,7 LU · pic vrai -10,3 dBTP | EBU R128 (ffmpeg `ebur128`) |
| Loudness version web | -16,0 LUFS · pic vrai -4,2 dBTP | -16,1 LUFS · pic vrai -3,6 dBTP | idem |
| Écrêtage audio | aucun | aucun | pic vrai |
| Noirs ≥ 0,2 s, gels ≥ 1 s | aucun | aucun | `blackdetect`, `freezedetect` |
| Première image | noir | noir | extraction |
| Dernière image | plan final complet | plan final complet, mention légale | extraction |
| Niveaux vidéo (master H.264) | blancs écrêtés à 235 avant encodage ; 90ᵉ centile ≤ 234 | idem | `limiter`, `signalstats` |
| Zones de sécurité | textes à ≥ 150 px des bords latéraux (7,8 %), ≥ 54 px du haut et du bas (5 %) | idem ; mention légale à 68 px du bas | positions fixées dans le code |
| Typographie, logo | logo officiel non recomposé ; aucun texte déformé | idem | visionnage des planches |

## Limites de ce contrôle — à lire

1. **Je ne peux pas écouter.** La bande-son a été vérifiée par mesures (loudness, équilibre par bandes de fréquences, corrélation stéréo, pics), pas à l'oreille. C'est une musique de synthèse : rythmiquement calée sur l'image, mais son timbre et sa qualité musicale doivent être jugés par une écoute humaine. C'est le point le plus incertain de la livraison.
2. **Je n'ai pas visionné les films en lecture continue**, mais par planches (2 images/s sur les 30 s, plus des séries serrées sur les transitions). Un défaut de fluidité qui ne se voit qu'en mouvement peut m'avoir échappé.
3. **Dépassements isolés** : après compression, quelques pixels montent à 250–255 (master H.264) ; le master ProRes atteint 965–975 sur 1023 (limite légale 940). À écrêter lors de la fabrication du PAD.
4. **Images de matchs** (film A, 11–18 s) : elles viennent du film modèle, déjà compressé et déjà étalonné, puis recadrées de la 4K vers la HD. Leur texture diffère du reste du film, et des sponsors et panneaux publicitaires y sont lisibles.
5. **Mention légale du film B** : corps 17 px. Lisible sur ordinateur, trop petite pour la télévision (l'ARPP demande une lisibilité réelle : taille et durée). À agrandir si le film est diffusé.

## Conformité de diffusion : non acquise

Ces fichiers ne sont **pas** des PAD. Ce qui manque pour une diffusion télévisée en France :

- **Format de livraison** : les régies demandent en général du MXF OP1a (XDCAM HD422 50 Mb/s ou AVC-Intra 100), 1080i/25, livré par un prestataire agréé. Les films sont en 25p ; le passage en 1080i/25 (PsF) est à faire à la fabrication du PAD.
- **Spécifications CANAL+** : non publiées ; à demander à la régie (CANAL+ Brand Solutions). Je ne les ai pas vérifiées.
- **Loudness** : -23 LUFS respecté. Les seuils de pic vrai (-3 dBTP) et de loudness court terme des recommandations CST n'ont pas pu être relus dans les textes officiels (sites hors de portée du réseau de la session) ; le pic vrai mesuré, -10 dBTP, laisse une marge large.
- **ARPP** : avis avant diffusion et identifiant de création obligatoires pour tout spot télévisé.
- **Droits** : voir `06_ressources/LICENCES.md` (images de matchs, dénominations des championnats, mention « iPhone », prix).

## Messages commerciaux à trancher

- Le film B annonce « **dès 12,99 €/mois** », comme le site et l'ancien film. C'est le tarif étudiant ; l'offre standard est à 19,99 €/mois avec engagement. La mention légale a été rédigée d'après la grille du site, sans validation.
- Le film modèle annonçait « 1er mois offert, puis 19,99 €/mois » : offre non reprise.
- Le site indique que le paiement en ligne n'est pas encore ouvert.
