# Agent « stade » — cahier des charges

Tu es l'agent spécialisé d'**un seul stade** (identifiant `<id>`, ex. `lens`). Objectif : que les vues
« depuis la place » de ce stade soient aussi fidèles que possible à la réalité (architecture, toiture,
tribunes, angles, couleurs de sièges, ambiance de match de nuit), au niveau atteint pour le Vélodrome
(`public/stadiums/marseille/stadium.config.json` est l'exemple de référence le plus abouti).

## Règles impératives

- Ne modifie **que** `public/stadiums/<id>/` (config, layout.json, vues/). Ne touche jamais `blender/`, `src/`,
  `scripts/`, `tests/`, ni les dossiers d'autres stades : d'autres agents travaillent en parallèle.
  Si le code partagé doit évoluer, décris précisément le besoin dans ton rapport final.
- Pas de logos ni d'écussons officiels, pas de logos de sponsors : texte et couleurs du club uniquement.
- Travaille sur la branche `claude/confident-johnson-5ge0ms`. Pour pousser :
  `git pull --rebase origin claude/confident-johnson-5ge0ms && git push origin HEAD:claude/confident-johnson-5ge0ms`
  (réessaie en cas de rejet ; ne force jamais).
- Messages de commit en français, terminés par :
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  ```
- `npm test` doit passer (notamment capacité modélisée à ±10 % de la réalité).

## Installation (une fois)

```bash
npm ci
python3 -m venv /tmp/bpyenv && /tmp/bpyenv/bin/pip install -q bpy==5.3.0 numpy pillow
export PY=/tmp/bpyenv/bin/python CROWD_LIB=$PWD/assets/crowd/crowd_library.blend
```

## Méthode

1. **Documentation réelle** : vue satellite (`python3 scripts/research/fetch_aerial.py /tmp/aerial <id>` puis ouvre
   `/tmp/aerial/<id>.jpg`, 340 m de côté, nord en haut), pages publiques (Wikipédia FR/EN, site du club, articles
   d'architecture, photos). Relève : nombre de niveaux par tribune, tribunes séparées ou anneau continu, forme et
   hauteur du toit (fermes, poutres, membrane, poteaux), loges, couleurs des sièges et motifs (lettrages, damiers),
   façade, capacité par tribune, écrans, position des bancs.
2. **Diagnostic** : rends la maquette actuelle et compare.
   - Vue du dessus (même échelle que la vue satellite) :
     `$PY blender/real_stadium.py -- --layout public/stadiums/<id>/layout.json --no-crowd --cam=0,472,0.01 --look=0,0,0 --focal 50 --light day --samples 8 --res 800x800 --render /tmp/top.png`
     (l'axe du terrain est selon x ; la vue satellite est tournée de `bearing` : `Image.rotate(bearing-90)`).
   - Vues depuis des places (caméra œil assis, une par place) :
     `$PY blender/real_stadium.py -- --layout public/stadiums/<id>/layout.json --no-crowd --views TRIB/BLOC/RANG/N,... --samples 12 --res 960x540 --render /tmp/v.png`
     (clés de places : lis `layout.json` → `tribunes[].blocks[].rows[].seats[]`).
3. **Corrections** dans `stadium.config.json`, puis `node scripts/build-layout-one.mjs <id>` et `npm test`.
   Options utiles (voir le Vélodrome et le code `blender/real_stadium.py`, `src/stadium/bowl.js`) :
   - tribunes : `tiers[]` (`rows`, `overhang`, `clearance`, `boxes`, `fasciaColor`, `firstRowHeight`), `focal`
     (même valeur pour toutes les tribunes ⇒ niveaux alignés), `pieces` (coins partagés ou coupures d'angle avec
     `cornerPier`), `seats` (`colors`, `pattern`, `weights`, `tierWeights`, `lettering`) ;
   - toit : `roof` (`frontV/frontH/backV/backH`, `thickness`, `underside`, `ribs` dict, `structure` treillis 3D
     avec `pattern: "diagrid"`, `primary`, `arches`, `edgeRail`, spots ; `ring`/`opening`/`skirt` pour un anneau
     continu à rive ondulée ; `translucent`, `truss`, `hips`, `columns`) ;
   - terrain : `field.mowing` (`stripes`/`check`), `boardTexts`, `boardColors` ; public : `crowd.jerseys`, `crowd.flags`, `kit`.
   Vérifie que le toit ne traverse pas les derniers rangs (comparer hauteur sous charpente et `floor + 1.8` des
   derniers rangs).
4. **Rendus finaux** (avec public, ~5 min par vue) :
   ```bash
   VIEWS_MAX=8 SAMPLES=48 scripts/render_views.sh <id>   # 12 vues pour psg
   python3 scripts/publish_views.py <id>
   ```
   Regarde chaque image publiée (`public/stadiums/<id>/vues/vue_XX.jpg`) : aucun objet aberrant, toit cohérent,
   pas de caméra dans un mur.
5. **Livraison** : commit de `public/stadiums/<id>/` uniquement, push (voir règles), puis rapport final court :
   ce qui a été corrigé, sources utilisées, écarts restants, besoins éventuels sur le code partagé.
