# Hexagoal — Vue 3D depuis sa place

Visualisation 3D interactive des stades : l'utilisateur choisit une place
(tribune → bloc → rang → siège) et la caméra se place **à hauteur des yeux du
spectateur assis**, orientée vers le terrain, pour montrer la vue réelle
(perspective, toit, poteaux, niveau supérieur, public).

> **État des données.** Les dépôts ne contenaient au départ ni site ni modèles
> de stades. Les deux stades livrés (`gabarit-a`, `gabarit-b`) sont des
> **gabarits de remplacement** clairement nommés, pas des stades réels. Ils servent
> à faire tourner toute la chaîne (Blender → GLB → web) en attendant les vrais
> modèles et données du site (voir « Brancher les stades existants » plus bas).

## Démarrage

```bash
npm install
npm run dev          # http://localhost:5173
npm test             # tests du moteur de disposition et de la navigation
npm run build        # régénère les layout.json puis construit dist/
```

Lien direct vers une place : `#stade=gabarit-a&place=S/S3/K/12`
(tribune/bloc/rang/numéro).

## Fonctionnalités

| Besoin | Implémentation |
| --- | --- |
| Tourner autour du stade, zoomer | `OrbitControls` (glisser, molette, clic droit pour se déplacer) |
| Sélectionner une tribune sur le modèle | clic sur la structure ou sur les sièges vus de loin → cadrage + surbrillance |
| Sélectionner bloc / rang / place | listes liées **et** clic direct sur un siège |
| Vue depuis la place | caméra à l'œil (coussin + 0,75 m), orientée vers le centre du terrain, FOV 60° |
| Regarder autour / jumelles | glisser = tourner la tête ; molette ou curseur = champ de vision 15–85° |
| Obstacles visuels | géométrie réelle (toit, poteaux, niveau supérieur, vomitoires, panneaux) + public simulé optionnel + **analyse par lancer de rayons** : % du terrain visible et obstacles en cause |
| Changer de place sans recharger | boutons ou flèches ← → ↑ ↓ ; seule la caméra et la couleur des sièges changent |
| Revenir à la vue générale | bouton ou `Échap` (retour à la position d'orbite précédente) |
| Mise en évidence | siège en jaune, bloc éclairci, autres blocs atténués, repère au-dessus du siège en vue générale |
| Changer de stade | liste « Stade », sans rechargement de page |

### Performances

* **Un seul draw call pour tous les sièges** (`InstancedMesh`, ~18 000 sièges) ;
  le public (corps + têtes) est aussi instancié et n'est créé qu'à la demande.
* **Rendu à la demande** : aucune image n'est recalculée tant que rien ne bouge.
* GLB léger (0,7 Mo pour le gabarit A) : la structure est fusionnée par tribune et
  par matériau ; les sièges ne sont pas dans le GLB (ils viennent du layout).
* `devicePixelRatio` plafonné à 2, ombres sur une seule lumière.

## Architecture

```
src/
  stadium/layout.js        moteur de disposition : rangs (valeur C), blocs, allées,
                           vomitoires, toit, coordonnées exactes de chaque siège
  stadium/profile.js       profils 2D des gradins / toit (partagés web ↔ Blender)
  stadium/seatIndex.js     index des places, navigation (voisin, rang devant/derrière)
  stadium/loadStadium.js   chargement layout + GLB, lecture des places portées par un GLB
  viewer/StadiumViewer.js  API du visualiseur (intégrable dans n'importe quelle page)
  viewer/CameraRig.js      caméra orbite / place, transitions animées
  viewer/SeatLayer.js      sièges instanciés, surbrillance, public simulé
  viewer/proceduralModel.js modèle procédural de secours + préparation du GLB
  ui/SeatPicker.js         panneau de sélection
public/stadiums/
  index.json               liste des stades
  <id>/stadium.config.json description paramétrique (tribunes, niveaux, blocs…)
  <id>/layout.json         généré : géométrie + coordonnées de chaque place
  <id>/model.glb           généré par Blender
blender/
  build_stadium.py         remodélisation Blender + export GLB
  extract_seats.py         extraction des places d'un modèle .blend existant
scripts/build-layout.mjs   config → layout.json
```

### Repère et précision de la caméra

Repère glTF : Y vers le haut, mètres, centre du terrain à l'origine, longueur
selon X. Pour chaque siège, `p` = dessus du coussin (marche + 0,45 m). L'œil est
à `p + 0,75 m` (1,20 m au-dessus de la marche). Le même `layout.json` alimente
Blender et le web, et le test aller-retour (`.blend` → `extract_seats.py`) retrouve
les 5 010 places du gabarit B avec un écart de **0 mm**.

Les contremarches sont calculées par la **valeur C** (0,09 m par défaut) :
chaque spectateur voit la ligne de touche au-dessus de la tête du spectateur de
devant, avec une pente plafonnée (35° par défaut). C'est ce qui rend la
perspective réaliste rang par rang.

### Intégrer le visualiseur dans le site existant

Le visualiseur ne dépend d'aucun framework et ne modifie pas la page hôte :

```js
import { StadiumViewer } from './src/viewer/StadiumViewer.js';

const viewer = new StadiumViewer(document.querySelector('#stade-3d'), { crowd: false });
await viewer.load({ id: 'mon-stade', layout: 'stadiums/mon-stade/layout.json', model: 'stadiums/mon-stade/model.glb' });

viewer.selectSeat('S/S3/K/12');                       // ou { tribune, block, row, seat }
viewer.selectTribune('N');  viewer.selectBlock('N', 'N3');
viewer.overview();  viewer.setCrowd(true);  viewer.setSeatFov(40);

viewer.addEventListener('seat', (e) => console.log(e.detail));      // place, distances, angle
viewer.addEventListener('analysis', (e) => console.log(e.detail));  // % visible, obstacles
```

Événements : `loading`, `progress`, `loaded`, `tribune`, `block`, `seat`,
`analysis`, `mode` (`orbit` / `seat`). Pour React Three Fiber, les modules
`stadium/*` et `SeatLayer` sont réutilisables tels quels (ils ne dépendent que de Three.js).

## Pipeline Blender

Blender 4.2+ ou 5.x (testé avec `bpy` 5.3).

```bash
# 1. layout.json depuis la config
npm run build:data

# 2. remodélisation + export GLB optimisé
blender -b -P blender/build_stadium.py -- \
  --layout public/stadiums/gabarit-a/layout.json \
  --glb    public/stadiums/gabarit-a/model.glb \
  --blend  build/gabarit-a.blend
```

Le `.blend` est organisé ainsi :

```
Stade_<id>
├─ Abords : Pelouse (texture générée), Sol, Panneaux, Buts, Pylônes
└─ Tribune_<T>                 (propriétés : tribune, kind)
   ├─ Gradins_<T>  Escaliers_<T>  Vomitoires_<T>  Vitrages_<T>  Toit_<T>  Poteaux_<T>  Facade_<T>
   └─ Bloc_<B>
      └─ Rang_<B>_<R>
         └─ Siege_<B>_<R>_<N>   (propriété seat = "T/B/R/N", maillage partagé)
```

Options :

* `--reference ancien.glb|.fbx|.obj` importe l'ancien modèle du site dans une
  collection « Reference_ancien_modele » (fil de fer, non exportée), pour
  remodéliser par-dessus ;
* `--seat-nodes` ajoute au GLB un nœud léger par place (`extras.seat`), dont
  la position fait foi côté web ;
* `--no-seats` ne crée pas les objets sièges (fichier plus léger).

Le visualiseur lit les propriétés personnalisées exportées (`extras` glTF) :
`tribune` et `kind` (`stand`, `roof`, `column`, `glass`, `boards`, `pitch`…)
servent à la sélection et à l'analyse des obstacles.

## Brancher les stades existants du site

Selon ce qui existe :

1. **Modèle Blender avec des sièges nommés** → extraire leurs coordonnées :
   ```bash
   blender ancien_stade.blend -b -P blender/extract_seats.py -- \
     --out public/stadiums/mon-stade/layout.json --id mon-stade --name "Mon stade"
   ```
   Les sièges sont reconnus par propriété `seat = "T/B/R/N"`, par propriétés
   `tribune/block/row/n`, ou par nom (`Seat.T.B.R.N`, `Siege_B_R_N` sous
   `Tribune_T` ; motif personnalisable avec `--pattern`). Exporter ensuite le
   modèle en GLB (structure sans les sièges) et l'ajouter à `index.json`.
2. **GLB seul, avec des nœuds de places** (`extras.seat` ou `tribune/block/row/n`)
   → aucune conversion : le visualiseur reconstruit les tribunes, blocs et rangs
   depuis le GLB.
3. **Données de places sans coordonnées** (base de billetterie) → décrire le stade
   dans `stadium.config.json` (côtés, longueurs, nombre de rangs et de blocs,
   préfixes de blocs, libellés de rangs) ; le moteur calcule les coordonnées et
   Blender génère le modèle.

Format d'une place dans `layout.json` : `{ "n": 12, "p": [x, y, z], "s": "sold" }`
(`s` facultatif : statut de billetterie, les places non disponibles sont grisées).
