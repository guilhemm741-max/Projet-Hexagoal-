#!/usr/bin/env bash
# File de rendu : pour chaque stade, GLB web + vue depuis une place + vue aérienne.
#   PY=/chemin/python-avec-bpy scripts/render_queue.sh psg lens ...
set -u
PY=${PY:-blender-python}
SAMPLES=${SAMPLES:-64}
for id in "$@"; do
  L=public/stadiums/$id/layout.json
  echo "=== $id $(date +%T)"
  $PY blender/real_stadium.py -- --layout "$L" --glb "public/stadiums/$id/model.glb" 2>&1 | grep -E "^GLB|Error" || true
  $PY blender/real_stadium.py -- --layout "$L" --render "renders/${id}_place.png" --seat auto --samples "$SAMPLES" --res 1600x900 --look=0,5,0 2>&1 | grep -E "place choisie|sièges|Rendu|Error|Traceback" || true
  $PY blender/real_stadium.py -- --layout "$L" --render "renders/${id}_aerien.png" --cam auto --samples 32 --res 1600x900 --focal 28 2>&1 | grep -E "Rendu|Error|Traceback" || true
done
echo "=== fin $(date +%T)"
