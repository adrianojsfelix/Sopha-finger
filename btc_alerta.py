#!/usr/bin/env python3
"""Alerta de preço do Bitcoin para o celular (roda no GitHub Actions, de graça).

Busca o preço do BTC em dólar e manda uma notificação pelo ntfy.sh sempre que
ele muda de faixa (padrão: a cada US$ 1.000), para cima ou para baixo.
A faixa atual fica salva num arquivo JSON entre uma execução e outra.

Variáveis de ambiente:
  NTFY_TOPIC   nome do tópico no ntfy (obrigatório)
  BTC_STEP     tamanho da faixa em dólares (padrão 1000)
  BTC_BUFFER   folga para não apitar quando o preço fica oscilando na fronteira (padrão 50)
  BTC_RUN_FOR  por quantos segundos fica checando nesta execução (padrão 0 = checa uma vez)
  BTC_EVERY    intervalo entre checagens em segundos (padrão 30)
  BTC_STATE    caminho do arquivo de estado (padrão btc_estado.json)
  BTC_TEST=1   só manda uma notificação de teste
"""
import base64, json, math, os, sys, time, urllib.request

TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
STEP = float(os.environ.get("BTC_STEP") or 1000)
BUFFER = float(os.environ.get("BTC_BUFFER") or 50)
RUN_FOR = float(os.environ.get("BTC_RUN_FOR") or 0)
EVERY = float(os.environ.get("BTC_EVERY") or 30)
STATE = os.environ.get("BTC_STATE") or "btc_estado.json"
UA = {"User-Agent": "btc-alerta/1.0"}

SOURCES = [
    ("Coinbase", "https://api.coinbase.com/v2/prices/BTC-USD/spot", lambda j: j["data"]["amount"]),
    ("Kraken", "https://api.kraken.com/0/public/Ticker?pair=XBTUSD", lambda j: list(j["result"].values())[0]["c"][0]),
    ("Bitstamp", "https://www.bitstamp.net/api/v2/ticker/btcusd/", lambda j: j["last"]),
    ("CoinGecko", "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd", lambda j: j["bitcoin"]["usd"]),
]


def get_price():
    for name, url, parse in SOURCES:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=10) as r:
                p = float(parse(json.load(r)))
            if p > 0 and math.isfinite(p):
                return p, name
        except Exception as e:
            print(f"  {name} falhou: {e}", file=sys.stderr)
    return None, None


def usd(n, d=0):
    return "US$ " + f"{n:,.{d}f}"


def mil(n):
    return f"{n / 1000:g} mil" if n >= 1000 and n % 1000 == 0 else usd(n)


def notify(title, body, up=None):
    tags = {True: "chart_with_upwards_trend", False: "chart_with_downwards_trend"}.get(up, "bell")
    req = urllib.request.Request(
        "https://ntfy.sh/" + urllib.request.quote(TOPIC),
        data=body.encode("utf-8"), method="POST",
        headers={**UA, "Title": "=?UTF-8?B?" + base64.b64encode(title.encode()).decode() + "?=", "Tags": tags,
                 "Priority": "high" if up is not None else "default"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        r.read()
    print(f"  notificação enviada: {title} | {body}")


def load_state():
    try:
        with open(STATE) as f:
            s = json.load(f)
        return s if s.get("step") == STEP else {}   # mudou o tamanho da faixa: recomeça
    except (OSError, ValueError):
        return {}


def save_state(s):
    with open(STATE, "w") as f:
        json.dump(s, f, indent=2)


def check(state, price):
    """Devolve (novo_estado, mensagem_ou_None)."""
    level = math.floor(price / STEP)
    old = state.get("level")
    if old is None:
        state.update(step=STEP, level=level, price=price, t=int(time.time()))
        return state, ("Monitor do Bitcoin ligado",
                       f"Agora {usd(price, 2)}. Aviso quando passar de {mil((level + 1) * STEP)} "
                       f"ou cair abaixo de {mil(level * STEP)}.", None)
    if level == old:
        return state, None
    up = level > old
    boundary = level * STEP if up else (level + 1) * STEP
    if abs(price - boundary) < BUFFER:
        return state, None
    n = abs(level - old)
    if up:
        title = "Bitcoin subiu ▲"
        body = f"Passou de {mil(level * STEP)}" + (f" (subiu {n} faixas desde {mil(old * STEP)})" if n > 1 else "")
    else:
        title = "Bitcoin caiu ▼"
        body = f"Ficou abaixo de {mil((level + 1) * STEP)}" + (f" (caiu {n} faixas desde {mil(old * STEP)})" if n > 1 else "")
    body += f". Agora {usd(price, 2)}."
    state.update(level=level, price=price, t=int(time.time()))
    return state, (title, body, up)


def main():
    if not TOPIC:
        sys.exit("Falta o NTFY_TOPIC (o nome do tópico no app ntfy).")
    if os.environ.get("BTC_TEST") == "1":
        p, src = get_price()
        notify("Teste do alerta de Bitcoin", f"Está funcionando. Preço agora: {usd(p, 2) if p else 'indisponível'}.")
        return
    state = load_state()
    end = time.time() + RUN_FOR
    while True:
        price, src = get_price()
        if price is None:
            print("Nenhuma fonte de preço respondeu.", file=sys.stderr)
        else:
            print(f"{time.strftime('%H:%M:%S')} {usd(price, 2)} ({src}) faixa {math.floor(price / STEP)}")
            state, msg = check(state, price)
            if msg:
                notify(*msg)
                save_state(state)
        if time.time() + EVERY > end:
            break
        time.sleep(EVERY)


if __name__ == "__main__":
    main()
