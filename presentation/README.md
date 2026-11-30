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

## Points à vérifier dans le contenu d'origine (non modifiés)

1. **Finance — unité du premier scénario.** 100 000 abonnés × 18 € = 1,8 m€ par mois, soit 21,6 m€ **par an** (et non « par mois »). Le second scénario est cohérent : 1 000 000 × 18 € = 18 m€/mois = 216 m€/an. La note « À vérifier » de l'original est conservée.
2. **Finance — prix de 18 €.** Aucune des quatre offres ne coûte 18 € (19,99 / 24,99 / 12,99 / 16,99 €). Si c'est un panier moyen, il serait utile de le dire.
3. **Comparatif du marché — Pass Direct 1 an.** « 199 € » est un prix annuel placé dans la colonne « Prix mensuel ».
4. **Cibles.** Les deux cibles (supporters 20–35 ans, étudiants 18–25 ans) ont exactement le même texte de description.
5. **Communication.** L'étiquette « SITE INTERNET » n'est accompagnée d'aucune capture du site.
6. **Fautes de frappe conservées telles quelles** :
   - « engagements des supporters » → *engagement* (diapositive 7) ;
   - « -portail hexagonal tv … canal + », « football europée et francais » → *Hexagoal TV*, *Canal+*, *européen*, *français* (diapositive 13) ;
   - « Où va l’argent, dʼoù il vient » : deux apostrophes différentes dans l'original ;
   - sur l'affiche Ligue 1 (dans l'image) : « football francais sur une seule chaine » → *français*, *chaîne*.

## Reconstruire après modification

```bash
cd presentation
node tools/shoot.cjs /tmp/apercu          # captures de contrôle
node tools/export.cjs                     # PDF + fonds + positions des textes
python3 tools/make_pptx.py                # PowerPoint
python3 tools/bundle.py                   # HTML autonome
```

Nécessite Node + Playwright (Chromium) et Python + `python-pptx`.
