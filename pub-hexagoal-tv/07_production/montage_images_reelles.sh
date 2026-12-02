#!/bin/bash
# Séquence 11–18 s du film A : montage d'images réelles (175 images, 25 i/s).
# usage : ./montage_images_reelles.sh <source.mp4>   — source : le film modèle 4K fourni par le client (droits : client)
# Liste de montage : début source (s) · durée source (s) · nombre d'images à l'arrivée
set -e; SRC=$1; cd "$(dirname "$0")"; OUT=../06_ressources/images_reelles; rm -rf $OUT/sequence_A; mkdir -p $OUT/sequence_A $OUT/fixes; T=$(mktemp -d); n=0
while read ss dur frames; do
  n=$((n+1)); ffmpeg -nostdin -v error -y -ss $ss -t $dur -i "$SRC" -vf "setpts=PTS*($frames/25)/$dur,fps=25,scale=1920:1080:flags=lanczos" -frames:v $frames -q:v 3 $T/$(printf %02d $n)_%03d.jpg
done <<'EDL'
0.92 1.50 38
18.10 1.00 25
10.08 0.92 25
16.00 1.00 25
2.24 0.74 19
6.10 0.74 18
4.10 0.50 13
17.10 0.48 12
EDL
i=0; for f in $(ls $T/*.jpg | sort); do cp $f $OUT/sequence_A/$(printf %04d $i).jpg; i=$((i+1)); done; echo "$i images"
k=0; for t in 2.6 6.4 10.4 11.4 15.4 16.4 18.4 19.8; do k=$((k+1)); ffmpeg -nostdin -v error -y -ss $t -i "$SRC" -frames:v 1 -vf scale=2400:-1:flags=lanczos -q:v 3 $OUT/fixes/fixe_0$k.jpg; done
# Version longue : 36 temps à 134 BPM, plans de 2 ou 4 temps uniquement, images à VITESSE RÉELLE (aucune image sautée).
# Chaque plan occupe (temps × 60/134 × 25) images du film ; on prend autant d'images consécutives de la source.
T=$(mktemp -d); n=0; cum=0; rm -rf $OUT/sequence_A_longue; mkdir -p $OUT/sequence_A_longue
while read ss beats; do
  n=$((n+1)); a=$(python3 -c "print(round($cum*60/134*25))"); cum=$((cum+beats)); b=$(python3 -c "print(round($cum*60/134*25))"); frames=$((b-a))
  ffmpeg -nostdin -v error -y -ss $ss -i "$SRC" -vf "fps=25,scale=1920:1080:flags=lanczos,tpad=stop_mode=clone:stop_duration=1" -frames:v $frames -q:v 2 $T/$(printf %02d $n)_%03d.jpg
done <<'EDL'
18.10 4
10.08 2
11.06 2
9.12 2
15.10 2
14.04 2
5.04 2
16.02 2
6.10 2
17.04 2
12.10 2
0.96 4
13.04 2
7.56 2
3.10 2
4.06 2
EDL
i=0; for f in $(ls $T/*.jpg | sort); do cp $f $OUT/sequence_A_longue/$(printf %04d $i).jpg; i=$((i+1)); done; echo "$i images (version longue)"
rm -rf $T
