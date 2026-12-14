#!/usr/bin/env sh
# Abre o Sopha Finger num servidor local (o YouTube não toca vídeos abertos direto do arquivo).
cd "$(dirname "$0")"
PORT=8765
URL="http://localhost:$PORT/"
( sleep 1; (xdg-open "$URL" || open "$URL") >/dev/null 2>&1 ) &
echo "Abrindo $URL  (feche esta janela para parar)"
python3 -m http.server "$PORT" --bind 127.0.0.1
