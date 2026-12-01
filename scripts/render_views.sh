#!/usr/bin/env bash
# Rendus photoréalistes « vue depuis la place » (nuit de match, public réaliste),
# plusieurs angles par stade : renders/<id>/vue_XX.png (+ vue_XX.json = place).
#   PY=... CROWD_LIB=build/crowd_library.blend scripts/render_views.sh psg lens ...
set -u
PY=${PY:-blender-python}
SAMPLES=${SAMPLES:-48}
RES=${RES:-1600x900}
for id in "$@"; do
  mkdir -p "renders/$id"
  echo "=== $id $(date +%T)"
  $PY blender/real_stadium.py -- --layout "public/stadiums/$id/layout.json" --crowd-lib "$CROWD_LIB" \
      --render "renders/$id/vue.png" --views auto --samples "$SAMPLES" --res "$RES" --focal "${FOCAL:-24}" 2>&1 \
      | grep -E "Rendu|Error|Traceback|spectateurs" || true
done
echo "=== fin $(date +%T)"
