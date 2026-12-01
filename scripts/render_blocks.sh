#!/usr/bin/env bash
# Vue photoréaliste « depuis la place » pour CHAQUE bloc d'un stade (siège central, rang du milieu),
# une caméra par place (œil assis). Reprend là où elle s'est arrêtée : un lot n'est rendu que s'il manque des images.
#   PY=... CROWD_LIB=... scripts/render_blocks.sh marseille [taille_lot]
set -u
id=$1; lot=${2:-10}
PY=${PY:-blender-python}
out=renders/$id/blocs; mkdir -p "$out"
mapfile -t keys < <(python3 - "$id" <<'PY'
import json, sys
l = json.load(open(f"public/stadiums/{sys.argv[1]}/layout.json"))
for t in l["tribunes"]:
    for b in t["blocks"]:
        r = b["rows"][len(b["rows"]) // 2]
        s = r["seats"][len(r["seats"]) // 2]
        print(f"{t['id']}/{b['id']}/{r['label']}/{s['n']}")
PY
)
echo "$id : ${#keys[@]} blocs"
for ((i = 0; i < ${#keys[@]}; i += lot)); do
  chunk=("${keys[@]:i:lot}"); n=$((i / lot))
  last=$(printf "%s/l%02d_%02d.png" "$out" "$n" "${#chunk[@]}")
  [ -f "$last" ] && continue
  echo "=== lot $n ($(date +%T))"
  $PY blender/real_stadium.py -- --layout "public/stadiums/$id/layout.json" --crowd-lib "$CROWD_LIB" \
      --views "$(IFS=,; echo "${chunk[*]}")" --render "$out/l$(printf %02d $n).png" \
      --samples "${SAMPLES:-40}" --res "${RES:-1600x900}" 2>&1 | grep -E "Rendu|Error|Traceback" || true
done
echo "BLOCS TERMINES"
