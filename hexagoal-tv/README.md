# Hexagoal TV — chaîne de production audiovisuelle

Habillage, titres et publicité vidéo Hexagoal TV.

## Bilan des outils

| Outil | Nature | Statut dans l'environnement cloud | Licence / coût |
| --- | --- | --- | --- |
| **Remotion 4.0.548** | Bibliothèque React (npm) + 14 Agent Skills officielles | ✅ Installé, rendu MP4 testé | Gratuit pour un particulier ou une entreprise ≤ 3 salariés (même commercial). Au-delà : licence entreprise payante |
| **Blender 5.3** | Logiciel autonome ; ici via le module Python `bpy` (sans interface) | ✅ Installé, rendu Cycles CPU testé | GPL, gratuit |
| **FFmpeg 6.1.1** | Logiciel autonome (CLI) | ✅ Déjà présent : H.264, H.265, ProRes, VP9, AAC | LGPL/GPL, gratuit |
| **Adobe** | Connecteur claude.ai (MCP) + plugin « Adobe for creativity » | ✅ Connecteur actif, compte Adobe connecté | Compte Adobe requis ; certaines fonctions génératives (Firefly) consomment des crédits selon l'abonnement |
| **DaVinci Resolve** | Logiciel de bureau (GUI) | ❌ Non installable ici : application graphique, site de téléchargement bloqué | Version gratuite ; Studio payante |
| **Blender MCP** (connecteur officiel) | Serveur MCP qui pilote un Blender de bureau | ❌ Pas ici : nécessite Blender ouvert sur l'ordinateur de l'utilisateur | GPL |

## Rôle de chaque outil dans la chaîne

1. **Blender (`bpy`)** : plans 3D — logo métallique, stade (scripts de `../blender/`), lumières, mouvements de caméra. Sortie : séquences PNG/EXR ou MP4.
2. **Remotion** : habillage TV — titres, transitions, lower thirds, compositing des rendus Blender, sous-titres, musique. Sortie : MP4 H.264 (diffusion) ou ProRes (master).
3. **Adobe** : retouche et détourage d'images, génération Firefly, déclinaisons par réseau social, Adobe Stock (licences payantes, jamais sans accord).
4. **FFmpeg** : analyse des rushs (`ffprobe`), extraction d'images, conformation, contrôle des exports, encodage final.
5. **DaVinci Resolve** (sur ton ordinateur) : étalonnage et finition. Je livre des masters ProRes et les éléments séparés à importer.

## Commandes

```bash
npm install
npm run studio        # éditeur visuel Remotion (en local)
npm run render        # composition de test -> out/test.mp4
npm run check         # contrôle ffprobe de out/test.mp4
npm run blender:test  # logo 3D métallique -> out/logo-metal.png (requiert pip install bpy==5.3.0)
```

Rendu d'une composition : `npx remotion render <Id> out/<fichier>.mp4`
(master ProRes : `--codec=prores --prores-profile=hq`).

## Agent Skills Remotion

Installées avec `npx remotion skills add` dans `.agents/skills/` (liens dans
`.claude/skills/`). Versions figées dans `skills-lock.json`.
