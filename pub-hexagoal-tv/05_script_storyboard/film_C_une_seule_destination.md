# Film C — « Une seule destination » (vertical 9:16, 25,2 s)

Film produit pour les réseaux, dans l'esprit d'un motion design d'application (référence fournie par le client : un film où l'interface sort d'un ordinateur en relief, typographie mot à mot, aplats de couleur, logo final), adapté à la charte Hexagoal TV.

## Références analysées

- **Vidéo de référence** (15 s) : fond de studio uni, un ordinateur jaillit du centre, des fenêtres d'interface s'en détachent en couches ; phrase écrite mot à mot ; cartes du site qui glissent en perspective ; aplat de couleur de marque qui balaie l'écran ; icône d'application qui devient le logo et sa signature. Mouvements courts, très amortis, un événement par temps.
- **Site** (https://hexagoal-tv.pages.dev) : « Tout le football français. Une seule destination. » ; Ligue 1, Ligue 2 et Ligue 3 réunies : affiches, classements, résultats, prochains matchs ; « dès 12,99 €/mois » (offre étudiante ; standard 19,99 €/mois, engagement 12 mois). Rien d'autre n'est affirmé dans le film.

## Direction artistique

- Studio de nuit bleu marine, nid d'abeilles à peine visible, halo derrière le sujet ; deux aplats bleu électrique bordés d'un arc vert fluo (le vert reste un accent).
- Matières : appareils sans marque (métal brossé, dalle noire brillante), hexagone de métal poli (motif de la marque), tuiles de verre sombre biseauté portant les logos officiels des championnats.
- Interface : uniquement des captures réelles du site, recadrées en cartes à coins arrondis avec liseré lumineux.
- Typographie : Archivo Expanded ExtraBold en capitales, chaque mot monte derrière un cache sur son temps ; Inter pour les précisions. Ni tiret, ni point final sur les titres.
- Logo : fichier officiel, jamais redessiné.

## Musique et tempo

« Run Boy Run » (Woodkid), 134 BPM, temps 80 à 136 du morceau, sans coupe. 48 temps de tambours puis 8 temps de respiration pour le logo. Tout le film est écrit en temps.

## Storyboard (en temps de musique ; 1 temps = 0,448 s)

| Temps | Image | Caméra | Texte |
|---|---|---|---|
| 0–8 | L'ordinateur jaillit du centre et s'ouvre ; les pages Ligue 1, Ligue 2, Ligue 3 sortent de l'écran en trois couches (temps 2, 4, 6), liseré argent, bleu, vert | Avancée lente, léger arc | LE FOOTBALL FRANÇAIS · LIGUE 1 · LIGUE 2 · LIGUE 3 |
| 8–12 | Les trois cartes tournent et sont aspirées dans un téléphone ; l'hexagone de métal tourne derrière | Recul | ENFIN · RÉUNIES |
| 12–16 | Aplat bleu qui balaie l'écran ; le téléphone fait défiler la page d'accueil | Fixe | TOUT LE · FOOTBALL · FRANÇAIS · Une seule destination |
| 16–32 | Quatre cartes du site défilent en perspective, une par mesure, avec un détail au premier plan en parallaxe | Balancement lent | 01/04 LES AFFICHES · 02/04 LES CLASSEMENTS · 03/04 LES RÉSULTATS · 04/04 CHAQUE JOURNÉE |
| 32–40 | Trois tuiles de verre arrivent du fond (temps 32, 33, 34) puis pivotent ensemble (36) | Arc de gauche à droite | TROIS · CHAMPIONNATS · UNE SEULE APPLICATION |
| 40–48 | Aplat bleu ; le téléphone revient devant l'hexagone ; tout s'effondre vers le centre | Fixe | DÈS · 12,99 € · PAR MOIS* + mention légale |
| 48–56 | Éclair sur le dernier coup de tambour ; logo officiel, hexagone posé au-dessus | Avancée très lente | Signature, bouton « Télécharger l'application », adresse du site |

## Fabrication

- `07_production/moteur/filmC.js` (three.js, rendu image par image) ; `index.html?film=C&v=1` ; rendu : `node render.cjs C sortie.mov --q=v=1`.
- Bande-son : extrait continu du morceau, fondu final sur la respiration ; -14 LUFS.
- Export : `08_exports/HEXAGOAL_TV_C_Une-seule-destination_25s_VERTICAL_WEB.mp4` (1080 × 1920, 25 i/s).

## Limites connues (premier essai)

- Pas de profondeur de champ ni d'ombres portées physiques : rendu temps réel, pas un moteur de lancer de rayons.
- Pas de bruitages ajoutés : musique seule, à la demande du client.
- Contrôlé sur planches d'images et par la mesure du son, pas à l'oreille ni en mouvement.
