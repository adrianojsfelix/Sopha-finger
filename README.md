# Sopha Finger ✋📺

Pausa o YouTube quando a criança coloca o dedo na boca, usando a webcam.
O vídeo volta a tocar sozinho alguns segundos depois que o dedo sai.

Tudo roda **no seu computador, dentro do navegador**: a imagem da câmera não é gravada nem enviada para lugar nenhum.
A detecção usa o MediaPipe (do Google), que acha os pontos da mão e do rosto em cada quadro da câmera.

> **Assiste na Smart TV?** Veja a pasta [`tv/`](tv/README.md): usa uma câmera de vigilância (ex.: Yoosee) e pausa o YouTube da TV.

## Como usar (no computador)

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
