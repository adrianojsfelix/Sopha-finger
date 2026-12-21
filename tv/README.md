# Sopha Finger para Smart TV (câmera Yoosee)

Um computador de casa lê a imagem da câmera de vigilância pela rede. Quando a criança põe o dedo na boca,
ele **pausa o YouTube da Smart TV**. Quando o dedo sai, o vídeo volta a tocar.

```
 Câmera Yoosee ──(Wi-Fi, RTSP)──▶ Computador ──(internet, "Vincular com código de TV")──▶ YouTube na TV
```

- A imagem da câmera **não sai de casa**: ela é analisada no próprio computador.
- O computador precisa ficar **ligado e na mesma rede Wi-Fi** da câmera enquanto ela assiste.
- Funciona com o app do YouTube de Smart TVs Samsung, LG, Android TV/Google TV, Roku, Fire TV etc.
  (qualquer uma que tenha "Vincular com código de TV" nas configurações do YouTube).

## Passo a passo (Windows)

### 0. Posicione a câmera
- Coloque a câmera **perto da TV, virada para onde ela senta**, mais ou menos na altura do rosto, a 1–3 metros.
  Câmera no alto do teto ou muito longe funciona bem pior.
- Boa luz ajuda. À noite a câmera vira preto e branco (infravermelho). Funciona, mas pior.

### 1. Instale o Python (só uma vez)
Baixe o **Python 3.12** em https://www.python.org/downloads/ e, na primeira tela do instalador,
**marque "Add python.exe to PATH"**.

### 2. Instale o programa
Baixe esta pasta `tv` e dê dois cliques em **`1-instalar.bat`**. Demora alguns minutos.

### 3. Configure: **`2-configurar.bat`**
O programa:
1. **Procura a câmera na rede.** Se não achar, veja o IP no app Yoosee (câmera → Configurações → Informações de rede)
   ou na lista de aparelhos do roteador.
2. **Pede a senha da câmera.** Não é o e-mail/senha da sua conta no app: é uma senha do próprio aparelho.
   **Se não souber, aperte Enter** e ele testa as senhas de fábrica da Yoosee.
   Se nenhuma servir, defina uma no app Yoosee (câmera → ⚙ Configurações → Configurações de segurança →
   Senha do administrador) e rode de novo digitando essa senha. O usuário é `admin`.
   Se der certo, ele salva uma foto `foto_camera.jpg` para você conferir o enquadramento.
3. **Vincula a TV.** Na TV, abra o YouTube → **Configurações** → **Vincular com código de TV**.
   Digite no computador o código que aparece. Se tiver um vídeo passando, ele pausa e volta como teste.

### 3b. Samsung? Ligue o controle direto: **`6-samsung.bat`**
(o `2-configurar.bat` já pergunta isso no final, então só precisa deste se configurou antes)

O computador aperta **Pausa** direto na TV pelo Wi-Fi de casa, em menos de 0,1 s, em vez de mandar o
comando pelos servidores do YouTube (0,5–1 s). Os dois caminhos ficam ligados: o mais rápido ganha.
Na primeira vez a TV mostra um aviso: aperte **Permitir** no controle.

### 4. Calibre: **`3-calibrar.bat`**
Abre uma janela com a imagem da câmera:
- **círculo verde** = boca, tudo certo · **vermelho** = dedo na boca · **amarelo** = rosto tapado
- pontinhos rosa = pontas dos dedos
- teclas **+** e **−** aumentam/diminuem o círculo (sensibilidade); **Q** fecha.

Peça para ela (ou faça você mesmo) pôr o dedo na boca, a mão no queixo, coçar o nariz etc.
Ajuste até só o dedo na boca ficar vermelho.

### 5. Use: **`4-iniciar.bat`**

A cada 10 segundos aparece uma linha de status, por exemplo:
`Status — pessoa vista | dedo mais perto da boca: 0.45 (pausa abaixo de 0.30) | TV: conectada, tocando`

### Não pausou? **`5-testar-tv.bat`**
Com um vídeo tocando na TV, ele conecta, pausa por 4 s e volta. Se isso funcionar, a parte da TV está ok
e o ajuste é na detecção (veja a linha de status e use o `3-calibrar.bat`).
Deixe a janela aberta enquanto ela assiste. Cada vez que acontece aparece uma linha
(`👉 Dedo na boca!`), e tudo é anotado em `historico.csv` (abre no Excel).

### 6. Automático: **`7-ligar-automatico.bat`**
Depois disso o Sopha Finger abre **sozinho e escondido** (sem janela) toda vez que você entra no Windows,
e se recupera sozinho se a câmera, a TV ou o Wi-Fi caírem.

- **Modo economia:** com a TV desligada ou sem vídeo tocando, ele para de analisar a câmera.
- **`9-ver-registro.bat`** abre o registro (`sopha.log`) para ver o que ele andou fazendo.
- **`8-desligar-automatico.bat`** desliga o automático e fecha o programa (por exemplo, para usar o `3-calibrar.bat`).
- O PC precisa estar **ligado e com o Windows aberto** (não precisa ficar na tela). O `7-ligar-automatico.bat`
  oferece desligar a suspensão do PC quando está na tomada.
- Para o PC entrar no Windows sozinho depois de ligar (sem digitar senha): `Win+R` → `netplwiz` →
  desmarque "Os usuários devem digitar um nome de usuário e senha". Só faça isso se o PC ficar em casa.

## Ajustes finos (`config.json`)

| Campo | Padrão | O que faz |
|---|---|---|
| `sensibilidade` | `0.30` | Tamanho do círculo da boca, em larguras de rosto. Menor = só quando o dedo está bem na boca. |
| `tempo_para_pausar` | `0.25` | Segundos com o dedo na boca até pausar. |
| `tempo_para_voltar` | `1.0` | Segundos com o dedo fora até voltar a tocar. |
| `voltar_sozinho` | `true` | `false` = fica pausado até alguém dar play no controle. |
| `bip_no_computador` | `false` | Dá um bip no computador também. |
| `deteccoes_por_segundo` | `15` | Diminua se o computador for fraco. |
| `economizar` | `true` | Não analisa a câmera quando não tem vídeo tocando na TV. |

## Problemas comuns

- **Não acha a câmera / não abre a imagem**: confira o IP e a senha. Em alguns modelos Yoosee é preciso ativar
  "ONVIF" no app ou definir uma "senha NVR". Teste a URL `rtsp://admin:SENHA@IP:554/onvif1` no VLC
  (Mídia → Abrir fluxo de rede). Se abrir no VLC, abre aqui.
- **A TV não pausa**: o app do YouTube precisa estar aberto na TV. Se você trocar de TV, ou se o YouTube
  "esquecer" os aparelhos vinculados, rode `2-configurar.bat` de novo.
- **Pausa sem motivo**: diminua a `sensibilidade` ou aumente `tempo_para_pausar`. A câmera vê em 2D,
  então a mão **na frente** da boca também conta.
- **Arquivo `config.json`**: ele guarda a senha da câmera e o vínculo da TV. Não compartilhe.
