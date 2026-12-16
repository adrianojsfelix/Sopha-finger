#!/usr/bin/env sh
# Abre o alerta de preço do Bitcoin num servidor local (as notificações não funcionam com o arquivo aberto direto).
cd "$(dirname "$0")"
PORT=8766
URL="http://localhost:$PORT/bitcoin.html"
( sleep 1; (xdg-open "$URL" || open "$URL") >/dev/null 2>&1 ) &
echo "Abrindo $URL  (feche esta janela para parar)"
python3 -m http.server "$PORT" --bind 127.0.0.1
