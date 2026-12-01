#!/bin/bash
# Assemble image + son et produit les livrables d'un film.   usage : ./export.sh A|B
# Entrées : rendu/<X>_video.mov (ProRes, image seule, produit par moteur/render.cjs) et audio/synth.py
set -e
X=$1; cd "$(dirname "$0")"; OUT=../08_exports; mkdir -p $OUT rendu
NAME=$([ "$X" = A ] && echo "HEXAGOAL_TV_A_L-Hexagone-s-allume_30s" || echo "HEXAGOAL_TV_B_Une-seule-destination_30s")
python3 audio/synth.py $X rendu/${X}_mix.wav
lufs() { ffmpeg -nostats -i "$1" -af ebur128=peak=true -f null - 2>&1 | awk '/Integrated loudness:/{f=1} f&&/I:/{print $2; exit}'; }
norm() { # $1 cible LUFS  $2 plafond dBTP  $3 sortie
  I=$(lufs rendu/${X}_mix.wav); G=$(python3 -c "print(round($1-($I),2))")
  ffmpeg -v error -y -i rendu/${X}_mix.wav -af "volume=${G}dB,alimiter=limit=$(python3 -c "print(round(10**(($2-0.3)/20),4))"):level=false:attack=2:release=60" -ar 48000 -c:a pcm_s24le $3
  I2=$(lufs $3); G2=$(python3 -c "print(round($1-($I2),2))")   # rattrape l'effet du limiteur
  ffmpeg -v error -y -i $3 -af "volume=${G2}dB" -ar 48000 -c:a pcm_s24le rendu/_t.wav && mv rendu/_t.wav $3; }
norm -23 -3 rendu/${X}_tv.wav      # télévision : EBU R128
norm -16 -1 rendu/${X}_web.wav     # web et réseaux
V=rendu/${X}_video.mov; TAGS="-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv"
# 1. Master ProRes 422 HQ + PCM 24 bits (hors dépôt : trop lourd pour GitHub, régénérable)
ffmpeg -v error -y -i $V -i rendu/${X}_tv.wav -map 0:v -map 1:a -c:v copy -c:a pcm_s24le -t 30 rendu/${NAME}_MASTER_ProRes422HQ_R128.mov
# 2. Master de travail H.264 haut débit + PCM (dans le dépôt)
ffmpeg -v error -y -i $V -i rendu/${X}_tv.wav -map 0:v -map 1:a -vf "format=yuv420p,limiter=min=16:max=235:planes=1" -c:v libx264 -preset slow -profile:v high -pix_fmt yuv420p -b:v 22M -maxrate 26M -bufsize 44M -g 12 -bf 2 $TAGS -c:a pcm_s24le -t 30 $OUT/${NAME}_MASTER_H264_R128.mov
# 3. Web / réseaux
ffmpeg -v error -y -i $V -i rendu/${X}_web.wav -map 0:v -map 1:a -c:v libx264 -preset slow -profile:v high -level 4.1 -pix_fmt yuv420p -crf 17 -maxrate 12M -bufsize 24M -g 50 $TAGS -c:a aac -b:a 256k -movflags +faststart -t 30 $OUT/${NAME}_WEB.mp4
ls -la $OUT | grep "_${X}_"
