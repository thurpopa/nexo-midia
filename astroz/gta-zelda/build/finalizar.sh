#!/bin/bash
# Render final do vídeo GTA 6 vs Zelda depois que a narração real existir.
# Uso: bash finalizar.sh /caminho/narracao.mp3
# Precisa de: /home/user/gzw/{ed,midia} (editor com fonte Linux, mídia preparada). Se o contêiner foi
# recriado, refazer a pasta midia: screenshots/artes oficiais (nexo-midia astroz/gta6/capa), trailers de
# astroz/shorts-dez/clipes (gta2 sem tarja: crop=1536:864:192:108,scale=1920:1080), frames do Zelda,
# graf.py -> midia/cards, trilha_synth.py -> midia/musica.
set -e
B=/mnt/project-files/astroz/gta-zelda/build
W=/home/user/gzw
NAR="$1"
mkdir -p $W/final
ffmpeg -v error -y -i "$NAR" -ar 44100 -ac 1 $W/final/voz.wav
python3 $B/alinhar.py $W/final/voz.wav /mnt/project-files/astroz/gta-zelda/narracao.txt $W/final/frases.json > $W/final/frases.txt
python3 $B/gerar_montagem.py $W/final/frases.json /mnt/project-files/astroz/gta-zelda/narracao.txt $W/montagem_final.json
cd $W
python3 ed/editar_astro.py final/voz.wav --montagem montagem_final.json --sem-whisper --codec x264 --workers 3 \
  --saida $W/final/astroz-gta6-vs-zelda.mp4
python3 $B/capitulos.py $W/final/_astro_voz/timeline.json
