# Sopha Finger ✋📺

Pausa o YouTube quando a criança coloca o dedo na boca, usando a webcam.
O vídeo volta a tocar sozinho alguns segundos depois que o dedo sai.

Tudo roda **no seu computador, dentro do navegador**: a imagem da câmera não é gravada nem enviada para lugar nenhum.
A detecção usa o MediaPipe (do Google), que acha os pontos da mão e do rosto em cada quadro da câmera.

## Como usar

### Windows
1. Baixe o projeto (botão verde **Code → Download ZIP** no GitHub) e descompacte.
2. Dê dois cliques em **`iniciar.bat`**. Uma janela preta abre e o navegador abre em `http://localhost:8765`.
   Deixe a janela preta aberta enquanto usa (fechar a janela desliga).
   - Se o Windows perguntar sobre permissão de rede, pode permitir só para redes privadas.

### Mac / Linux
```bash
./iniciar.sh
```

### Na página
1. Cole o link do vídeo ou playlist do YouTube e clique em **Carregar**.
2. Clique em **Ligar câmera** e permita o acesso à câmera.
3. Posicione a câmera para pegar bem o rosto da criança (de frente, com boa luz).
4. Use o botão **⛶ Tela cheia** da própria página (não o do YouTube), assim o aviso aparece por cima do vídeo.

Na primeira vez o detector demora alguns segundos para baixar (cerca de 10 MB). Depois fica em cache.

> Abrir o `index.html` com dois cliques direto não funciona: o YouTube se recusa a tocar vídeos em páginas abertas como arquivo. Por isso existe o `iniciar.bat`.

## Ajustes

| Ajuste | Para que serve |
|---|---|
| Sensibilidade | Tamanho do círculo em volta da boca. Se pausa sem motivo (mão no queixo, coçando o nariz), diminua. Se não pega o dedo na boca, aumente. |
| Tempo até pausar | Quanto tempo o dedo precisa ficar na boca. Evita pausar quando ela só passa a mão no rosto. |
| Esperar antes de voltar | Quanto tempo o dedo precisa ficar fora para o vídeo voltar. |
| Som / voz | Toca um "plim" e/ou fala a mensagem em voz alta. |
| Desenhar pontos | Mostra na imagem da câmera o círculo da boca (verde = ok, vermelho = dedo na boca) e as pontas dos dedos. Ótimo para calibrar. |

O painel **Hoje** conta quantas vezes aconteceu e por quanto tempo, para você acompanhar a evolução.

## Limitações

- A câmera vê em 2D: uma mão **na frente** da boca (sem estar dentro) também conta. Ajuste a sensibilidade e o tempo até pausar para o seu caso.
- Precisa ver o rosto. Se a mão tapa o rosto inteiro, o programa usa a última posição conhecida da boca por até 2 segundos.
- Luz fraca e câmera muito longe pioram a detecção.
- Funciona melhor no Chrome ou Edge.

## Arquivos

- `index.html` – o app inteiro (página, detector e player).
- `iniciar.bat` + `servidor.ps1` – servidor local no Windows (usa o PowerShell que já vem no Windows, não precisa instalar nada).
- `iniciar.sh` – servidor local no Mac/Linux (usa Python 3).

---

# Alerta de preço do Bitcoin ₿

Página que acompanha o preço do Bitcoin em dólar e avisa toda vez que ele **muda de faixa de US$ 1.000**,
nos dois sentidos: caiu de 42 mil para 41 mil, de 40 mil para 39 mil, ou subiu de 41 mil para 42 mil, e assim por diante.

## Como usar

- **Windows:** dois cliques em **`bitcoin.bat`** (abre `http://localhost:8766/bitcoin.html`).
- **Mac / Linux:** `./bitcoin.sh`

Clique em **Testar alerta** uma vez: o navegador pede permissão para mostrar notificações e libera o som.
Depois é só deixar a aba aberta (pode ficar minimizada ou em segundo plano).

## Como avisa

- Som (três bipes subindo ou descendo), faixa colorida na página e o título da aba piscando.
- Notificação do sistema (aparece mesmo com o navegador minimizado).
- Voz em português, se ligar a opção.
- **No celular (opcional):** instale o app gratuito **ntfy** (Android/iPhone), inscreva-se num tópico com um nome difícil de adivinhar
  e coloque o mesmo nome no campo "ntfy.sh" da página. Os alertas chegam como notificação no celular.
  Atenção: quem souber o nome do tópico também vê as mensagens.

## Ajustes

| Ajuste | Para que serve |
|---|---|
| Avisar a cada (US$) | Tamanho da faixa. 1000 = avisa a cada mil dólares. Pode usar 500, 2000 etc. |
| Margem contra "pisca-pisca" | Quando o preço fica oscilando em cima de 42.000, ele só avisa depois de passar a fronteira por essa folga (padrão US$ 50). |
| Checar a cada (segundos) | De quanto em quanto tempo busca o preço (padrão 15 s). |

O preço vem da Coinbase; se ela não responder, tenta Kraken, CoinGecko e Binance.
O histórico de alertas fica salvo no navegador.

**Limitações:** só funciona com o computador ligado e a aba aberta. Com a aba em segundo plano por muito tempo,
o Chrome pode reduzir a checagem para uma vez por minuto.
