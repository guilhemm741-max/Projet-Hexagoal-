# Hexagoal TV — présentation de soutenance

Refonte complète de la présentation « Notre histoire ». Le contenu (titres, textes, chiffres, prix, tableaux) est repris **mot pour mot** du document d'origine. Seule la mise en forme change.

## Les fichiers à utiliser

| Fichier | Usage |
| --- | --- |
| `dist/Hexagoal-TV.html` | **Version de projection.** Un seul fichier, fonctionne hors ligne : double-clic, puis `F` pour le plein écran. |
| `dist/Hexagoal-TV.pptx` | **Version modifiable** (PowerPoint, Keynote, Google Slides). Chaque texte est une vraie zone de texte éditable. |
| `dist/Hexagoal-TV.pdf` | Version à envoyer ou imprimer (16 pages, 1920 × 1080). |
| `dist/polices/` | Les polices utilisées (Barlow, Barlow Condensed, JetBrains Mono — gratuites, licence OFL). **À installer avant d'ouvrir le PowerPoint**, sinon il remplacera les polices et les textes déborderont. |

### Commandes en projection (HTML)

`→` / `espace` / clic : suivant · `←` : précédent · `F` : plein écran · `G` : grille de toutes les diapositives · `Début` / `Fin`.
Le lien `…#slide-7` ouvre directement la diapositive 7.

### Modifier le PowerPoint

Chaque diapositive = une image de fond (photos, formes, affiches) + des zones de texte natives posées par-dessus.
Pour changer un texte : cliquez dessus et tapez. Pour changer une photo ou une forme, modifiez `deck.html` puis reconstruisez (voir plus bas).

## Direction artistique

- **Univers** : celui du logo — l'hexagone chromé, le « H » vert citron, la nuit de match — au lieu du vert/jaune générique de la version d'origine.
- **Grammaire télé** : chaque diapositive porte un « scorebug » (le petit encart en haut à gauche, comme à l'antenne), les messages clés passent en bandeaux « lower-third », les émissions d'avant-match sont présentées comme une grille de programmes.
- **L'hexagone** structure la diapositive des six fondateurs : six amis, six sommets.
- **Typographie** : Barlow Condensed italique (écho au lettrage incliné du logo) pour les titres, Barlow pour les textes, JetBrains Mono pour les étiquettes.
- **Rythme** : fonds nuit pour le récit, fonds clairs pour les deux diapositives chiffrées (offres, finance), bandeaux citron pour les phrases à retenir.
- **Photos** : trouvées par recherche web, toutes sous licence libre (Wikimedia Commons). Crédits sur la diapositive 16.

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
