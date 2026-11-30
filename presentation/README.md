# Hexagoal TV — présentation de soutenance

Refonte complète de la présentation « Notre histoire ». Le contenu (titres, textes, chiffres, prix, tableaux) est repris **mot pour mot** du document d'origine. Seule la mise en forme change.

## Les fichiers à utiliser

| Fichier | Usage |
| --- | --- |
| `dist/Hexagoal-TV.html` | **Version de projection.** Un seul fichier, fonctionne hors ligne : double-clic, puis `F` pour le plein écran. |
| `dist/Hexagoal-TV.pptx` | **Version modifiable** (PowerPoint, Keynote, Google Slides). Chaque texte est une vraie zone de texte éditable. |
| `dist/Hexagoal-TV.pdf` | Version à envoyer ou imprimer (16 pages, 1920 × 1080). |
| `dist/polices/` | La police utilisée (Inter — gratuite, licence OFL). **À installer avant d'ouvrir le PowerPoint**, sinon il remplacera les polices et les textes déborderont. |

### Commandes en projection (HTML)

`→` / `espace` / clic : suivant · `←` : précédent · `F` : plein écran · `G` : grille de toutes les diapositives · `Début` / `Fin`.
Le lien `…#slide-7` ouvre directement la diapositive 7.

### Modifier le PowerPoint

Chaque diapositive = une image de fond (photos, formes, affiches) + des zones de texte natives posées par-dessus.
Pour changer un texte : cliquez dessus et tapez. Pour changer une photo ou une forme, modifiez `deck.html` puis reconstruisez (voir plus bas).

## Direction artistique

Alignée sur la charte du site [hexagoal-tv.pages.dev](https://hexagoal-tv.pages.dev) (valeurs reprises de sa feuille de style) :

- **Couleurs** : fond `#03060D`, bleu marque `#085FFF` (boutons, bandeaux, prix), bleu clair `#4D8DFF` (chiffres, mots en relief), une couleur par ligue comme sur le site (Ligue 1 `#4D8DFF`, Ligue 2 `#FF8A3D`, Ligue 3 `#2FD38A`).
- **Typographie** : Inter, très grasse et serrée pour les titres (la police de secours du site, qui affiche SF Pro sur Apple), petites étiquettes en capitales espacées.
- **Surfaces** : cartes vitrées aux coins arrondis de 22 px, bandeaux en pilule bleue lumineuse (comme le bouton « S'abonner »), pastilles de rubrique en haut de chaque diapositive.
- **Photos** : trouvées par recherche web, toutes sous licence libre (Wikimedia Commons), virées en bichromie bleue. Crédits sur la diapositive 16.
- **L'hexagone** structure la diapositive des six fondateurs : six amis, six sommets.
- Pour retoucher une couleur : variables `--brand`, `--brand-2`, `--l1`, `--l2`, `--l3` en haut de `deck.html`, puis reconstruire.

## Ce qui a été ajouté (hors contenu du projet)

- Diapositive 16 « Crédits photographiques » : obligatoire pour les licences CC BY / CC BY-SA.
- Numéros de page continus de 02 à 16 (la diapositive Canal+ n'avait pas de numéro dans l'original).
- Aucun titre, phrase, chiffre ou exemple n'a été ajouté, reformulé, corrigé ou supprimé.

## Corrections apportées au contenu (à la demande)

1. **Finance** : le scénario à 100 000 abonnés affiche désormais « 21,6 m€ par an » (100 000 × 18 € × 12 mois). La mention « À vérifier » a été retirée, la question étant tranchée.
2. **Comparatif du marché** : « Pass Direct 1 an » affiche « 199 €/an » (prix annuel dans la colonne des prix mensuels).
3. **Orthographe** : « engagement des supporters » ; « Où va l’argent, d’où il vient » (apostrophes harmonisées).
4. **Diapositive Canal+** : titre « Hexagoal TV × Canal+ » ; texte « Portail Hexagoal TV directement dans Canal+ » et « Partenariat pour regrouper le football européen et français ».
5. **Communication** : l’étiquette « SITE INTERNET » montre maintenant une capture de la page d’accueil de hexagoal-tv.pages.dev.

## Points restant à trancher par l’équipe

- **Prix de 18 €** des scénarios : aucune offre ne coûte 18 € ; si c’est un panier moyen, il faut le dire.
- **Cibles** : les deux cibles ont le même texte de description.
- **Affiche Ligue 1** (texte dans l’image) : « football francais sur une seule chaine » → *français*, *chaîne*. À corriger dans le fichier source de l’affiche.

## Reconstruire après modification

```bash
cd presentation
node tools/shoot.cjs /tmp/apercu          # captures de contrôle
node tools/export.cjs                     # PDF + fonds + positions des textes
python3 tools/make_pptx.py                # PowerPoint
python3 tools/bundle.py                   # HTML autonome
```

Nécessite Node + Playwright (Chromium) et Python + `python-pptx`.
