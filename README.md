# Oficina de Ondas e Comunicação Sem Fio com a BitDogLab

Oficina prática de ciência e tecnologia (abordagem STEM) em que duas placas **BitDogLab** conversam sem fio para mostrar, na prática, o que são ondas, como elas carregam informação e o que atrapalha a transmissão. A atividade final é uma **Batalha Naval** entre as duas placas, com as jogadas viajando pelo ar.

Este repositório reúne tudo o que foi usado no projeto: o firmware das placas (em MicroPython), as ferramentas de configuração e teste dos módulos Bluetooth, os slides da apresentação e a documentação.

> Autor: Guilherme Cardoso Cruz, Engenharia de Computação, Universidade Estadual de Campinas (Unicamp).

![Visão geral dos slides da oficina](docs/img/slides_visao_geral.jpg)

---

## Sumário

1. [Sobre o projeto](#1-sobre-o-projeto)
2. [O que tem neste repositório](#2-o-que-tem-neste-repositório)
3. [Início rápido](#3-início-rápido)
4. [Hardware](#4-hardware)
5. [Versões do firmware](#5-versões-do-firmware)
6. [Instalação](#6-instalação)
7. [Como usar](#7-como-usar)
8. [Como funciona a comunicação](#8-como-funciona-a-comunicação)
9. [Configurando o par HC-05 / HC-06](#9-configurando-o-par-hc-05--hc-06)
10. [Espelhando o OLED no tablet (extra)](#10-espelhando-o-oled-no-tablet-extra)
11. [Ferramentas](#11-ferramentas)
12. [Slides](#12-slides)
13. [Solução de problemas](#13-solução-de-problemas)
14. [Limitações conhecidas](#14-limitações-conhecidas)
15. [Créditos e referências](#15-créditos-e-referências)
16. [Licença](#16-licença)

---

## 1. Sobre o projeto

O projeto nasceu numa disciplina da faculdade, com o objetivo de ensinar crianças e jovens, com abordagem STEM, sobre **ondas** e sobre o envio de informação pelo meio, usando duas ou mais BitDogLabs.

**Pergunta orientadora:** como usar duas BitDogLabs para demonstrar, de forma prática e interativa, a comunicação por ondas e como o ambiente e o sinal afetam a transmissão?

**Tempo disponível:** 40 minutos, organizados em quatro partes:

| Parte | Conteúdo |
|---|---|
| 1 | Apresentar a BitDogLab e os conceitos de onda, Hz, período e como a comunicação acontece (cerca de 5 min). |
| 2 | Demonstração com duas BitDogLabs se comunicando, em diferentes distâncias, com os alunos acompanhando. |
| 3 | Empecilhos da comunicação: barreiras e materiais metálicos. A ideia é envolver uma BitDogLab em papel-alumínio para bloquear o sinal. |
| 4 | Aplicações da comunicação sem fio, com o jogo de Batalha Naval. |

**Atividade final:** Batalha Naval entre duas BitDogLabs. Cada jogada é transmitida sem fio e a resposta chega como "água", "acertou" ou "afundou".

Dois jeitos de ligar as placas foram usados no projeto:

- **Rádio nRF24L01**: rápido (resposta de cerca de 15 ms), é o caminho principal da oficina.
- **Bluetooth com dois módulos HC-05 / HC-06**: para as placas que não têm o rádio nRF24L01 (resposta de cerca de 100 ms).

---

## 2. O que tem neste repositório

```
oficina-ondas-bitdoglab/
├── README.md
├── firmware/
│   ├── nrf24_sh1107/            # versão principal: rádio nRF24L01 + OLED 128x128
│   │   └── main.py
│   ├── hc05_sh1107/             # link por HC-05/HC-06 + OLED 128x128
│   │   └── main.py
│   ├── hc05_ssd1306/            # link por HC-05/HC-06 + OLED 128x64
│   │   └── main.py
│   ├── extras/
│   │   └── espelho_oled_tablet/ # nRF24L01 + OLED espelhado no tablet via HC-05
│   │       └── main.py
│   └── legacy/
│       └── demo_cores_nrf24/    # primeira versão: só o jogo das cores
│           └── main.py
├── tools/
│   ├── hc05_at.py               # configura o HC-05 (comandos AT) pelo próprio Pico
│   └── uart_teste.py            # testa a conversa entre os dois módulos Bluetooth
├── slides/
│   ├── Oficina_Ondas_BitDogLab.pptx   # apresentação final (9 slides)
│   ├── Oficina_Ondas_BitDogLab.pdf    # a mesma apresentação em PDF
│   └── original/
│       └── Oficina_Ondas_BitDogLab_versao_inicial.pptx
└── docs/
    └── img/slides_visao_geral.jpg
```

Cada `main.py` é um programa completo e independente: os drivers do display e do rádio estão dentro do próprio arquivo, então **não há bibliotecas externas para instalar**.

---

## 3. Início rápido

1. Grave o MicroPython no Raspberry Pi Pico da BitDogLab e abra o Thonny.
2. Escolha a pasta de `firmware/` que combina com o seu hardware (veja a [tabela](#5-versões-do-firmware)).
3. Em cada placa, abra o `main.py` escolhido, ajuste `NODE_ID` (1 numa placa, 2 na outra) e salve na placa como `main.py`.
4. Reinicie as duas placas. No modo das cores, aperte A, B ou C para enviar uma cor para a outra placa.
5. Para jogar Batalha Naval, digite **A A B B C C** nas duas placas.

Se for usar Bluetooth, configure antes o par de módulos conforme a [seção 9](#9-configurando-o-par-hc-05--hc-06).

---

## 4. Hardware

### 4.1 Materiais

- 2 ou mais placas **BitDogLab V7**.
- Para o link por rádio: 1 módulo **nRF24L01(+)** por placa (a versão com antena SMA aumenta o alcance).
- Para o link por Bluetooth: 1 **HC-05** (vai ser o master) e 1 **HC-05 ou HC-06** (slave) para o par de placas.
- Cabos de ligação.
- Opcional: tablet com o app **Bluetooth Electronics** (para o [espelho do OLED](#10-espelhando-o-oled-no-tablet-extra)).
- Opcional: papel-alumínio, para a demonstração de bloqueio do sinal.

### 4.2 Pinagem usada pelo firmware

Os valores abaixo são as constantes no topo de cada `main.py`.

| Função | Pino(s) | Observação |
|---|---|---|
| OLED (I²C1) | SDA = GP2, SCL = GP3 | endereço 0x3C, 400 kHz |
| Matriz de LEDs 5×5 (WS2812) | GP7 | 25 LEDs |
| Botão A | GP5 | entrada com pull-up interno; pressionado = 0 |
| Botão B | GP6 | idem |
| Botão C | GP10 | idem |
| LED RGB | R = GP13, G = GP11, B = GP12 | |
| Buzzer | GP21 | PWM |
| nRF24L01 (SPI0) | SCK = GP18, MOSI = GP19, MISO = GP16, CSN = GP17, CE = GP20 | SPI a 4 MHz |
| HC-05 / HC-06 (link) | TX = GP0, RX = GP1 | UART0, 9600 baud |
| HC-05 (espelho, opcional) | TX = GP8, RX = GP9 | UART1, só nas versões `hc05_*` |

> Se os botões físicos A, B e C não corresponderem às cores (A = vermelho, B = azul, C = verde), ajuste `BUTTON_A_PIN`, `BUTTON_B_PIN` e `BUTTON_C_PIN` no topo do arquivo. O banco de informações da BitDogLab V7 lista os botões como A = GP10, B = GP5 e C = GP6.

### 4.3 Ligação do nRF24L01

Ligue os pinos do módulo aos GPIOs da tabela acima (SCK, MOSI, MISO, CSN, CE), mais **3V3** e **GND**. Alimente o nRF24L01 com **3,3 V**, nunca com 5 V. Se o módulo não responder, o programa para com o erro `NRF24L01 nao respondeu. Revise VCC, GND e SPI.`

### 4.4 Ligação do HC-05 / HC-06

| Módulo | Placa |
|---|---|
| RXD | GP0 (TX do Pico) |
| TXD | GP1 (RX do Pico) |
| GND | GND (comum) |
| VCC | 5 V (os módulos com regulador de tensão pedem 5 V) |

Os fios de dados são cruzados: o TX de um lado vai no RX do outro. Um fio frouxo ou trocado costuma fazer o link funcionar só num sentido (veja a [solução de problemas](#13-solução-de-problemas)).

### 4.5 Displays: SH1107 e SSD1306

As placas usadas no projeto têm dois tipos de OLED, ambos em I²C nos mesmos pinos (GP2/GP3):

| Display | Resolução | Pasta com o firmware |
|---|---|---|
| SH1107 | 128 × 128 | `nrf24_sh1107`, `hc05_sh1107` |
| SSD1306 | 128 × 64 | `hc05_ssd1306` |

Usar o driver errado faz o texto aparecer só em metade da tela ou invertido. As telas do programa foram desenhadas separadamente para cada resolução.

---

## 5. Versões do firmware

| Pasta | Link entre as placas | Display | Quando usar |
|---|---|---|---|
| `firmware/nrf24_sh1107` | nRF24L01 | SH1107 128×128 | **Versão principal da oficina** (placas com tela grande e rádio nRF24L01). |
| `firmware/hc05_sh1107` | HC-05 / HC-06 | SH1107 128×128 | Placas de tela grande sem o rádio nRF24L01. |
| `firmware/hc05_ssd1306` | HC-05 / HC-06 | SSD1306 128×64 | Placas de tela pequena, sem o rádio nRF24L01. |
| `firmware/extras/espelho_oled_tablet` | nRF24L01 | SH1107 128×128 | Mesmo jogo, com o OLED copiado para o tablet via HC-05. |
| `firmware/legacy/demo_cores_nrf24` | nRF24L01 | SSD1306 128×64 | Primeira versão, só o jogo das cores. Fica como registro da evolução do projeto. |

As três primeiras têm o mesmo jogo e os mesmos controles. O que muda é o driver do display e a forma de conversar com a outra placa. **Uma placa nRF24L01 não conversa com uma placa HC-05**: o par de placas precisa usar a mesma versão de link.

---

## 6. Instalação

1. **MicroPython:** grave o firmware MicroPython no Pico (arquivo `.uf2` do site oficial).
2. **Thonny:** configure o interpretador "MicroPython (Raspberry Pi Pico)".
3. **Copiar o programa:** abra o `main.py` da pasta escolhida e use *Arquivo → Salvar como → Dispositivo MicroPython*, com o nome `main.py`. O Pico executa esse arquivo sozinho a cada reinício.
4. **Definir a identidade da placa:** no topo do arquivo, ajuste

   ```python
   NODE_ID = 1   # 1 em uma placa, 2 na outra
   ```

   A placa com `NODE_ID = 1` faz a primeira jogada na Batalha Naval.
5. **Conferir pelo console:** ao iniciar, o programa imprime `NODE_ID` e os endereços usados, e depois um log de cada envio e recepção (`TX OK`, `RX OK`, `RX DUP` e outros).

Os programas usam só módulos padrão do MicroPython: `machine`, `neopixel`, `framebuf` e `micropython`.

---

## 7. Como usar

### 7.1 Modo 1: jogo das cores

É o modo inicial, ao ligar as placas.

| Botão | Ação |
|---|---|
| A | envia **vermelho** para a outra placa |
| B | envia **azul** |
| C | envia **verde** |

- A placa que enviou só acende a própria matriz quando a outra **confirma** o recebimento. A placa que recebeu acende a dela igual.
- O **LED RGB** indica: verde = envio confirmado, azul = recepção ok, vermelho com beep = falha no envio.
- O **OLED** mostra o estado da conexão (`BUSCANDO`, `LINK OK`), o último envio ou recepção (`ENVIANDO`, `ENVIADO`, `RECEBEU`, `SEM ACK`) e o **tempo de resposta** da confirmação.
- Uma "sondagem" (ping) a cada 1 s mantém o estado do link atualizado. Duas falhas seguidas voltam o aviso para `BUSCANDO`.

### 7.2 Modo 2: Batalha Naval

**Como entrar:** digite, nas **duas** placas, a sequência **A A B B C C** (com no máximo 4 s entre um toque e o seguinte). A sequência pode ser mudada em `START_SEQUENCE`.

**Preparação:** cada placa sorteia a sua frota, mostra os navios em azul na matriz 5×5 e espera o adversário. Quando as duas estão prontas, o jogo começa. Cada jogador tem **3 navios, de tamanhos 3, 2 e 2** (`FLEET_SIZES`), escondidos no tabuleiro de 5×5. A placa com `NODE_ID = 1` joga primeiro.

**Controles durante o jogo:**

| Botão | Ação |
|---|---|
| **C** | alterna a matriz entre **a sua frota** e **a mira** no adversário |
| **B** | move a mira (segure para andar mais rápido). Depois de escolher o alvo, cancela e volta a mirar |
| **A** | 1º toque escolhe o alvo (o OLED mostra a coordenada). 2º toque atira |
| **A + B + C** por 2 s | sai do jogo, nas duas placas |

**Cores da matriz:**

| Visão | Cor | Significado |
|---|---|---|
| Sua frota | azul | navio |
| | vermelho | navio atingido |
| | branco fraco | tiro do adversário na água |
| Mira | verde piscando | cursor |
| | amarelo | alvo escolhido |
| | vermelho | acertou |
| | branco fraco | água |

**O que o OLED mostra:**

- faixa do topo com `FROTA` ou `MIRA` (o que a matriz exibe) e de quem é a vez (`SUA VEZ!` ou `VEZ ADV`);
- resultado grande da jogada (`ACERTOU!`, `AGUA...`, `AFUNDOU!`, `ATINGIDO`, `ERROU!`);
- placar de navios restantes dos dois lados;
- a mira some fora da sua vez.

**Fim de jogo:** quem afundar todos os navios do rival vence. A matriz inteira pisca em verde (vitória) ou vermelho fraco (derrota), com som próprio.

**Coordenadas:** a célula é numerada de 0 a 24 e a coordenada mostrada é `x,y` (coluna, linha), de 0 a 4.

### 7.3 Ajustes rápidos (topo de cada `main.py`)

| Constante | Para que serve |
|---|---|
| `NODE_ID` | identidade da placa (1 ou 2) |
| `START_SEQUENCE` | sequência de botões que liga o jogo |
| `FLEET_SIZES` | tamanhos dos navios. Use `(2, 2)` ou `(2, 1, 1)` para um jogo mais curto |
| `SEQ_TIMEOUT_MS` | tempo máximo entre toques da sequência de entrada |
| `COMBO_HOLD_MS` | quanto tempo segurar A+B+C para sair |
| `PING_MS` | intervalo da sondagem de conexão (modo das cores) |
| `TX_SEND_TIMEOUT_MS` | tempo esperando a confirmação de cada mensagem |
| `APP_RETRY_COUNT` | quantas vezes o programa reenvia se falhar |
| `COLOR_*` | cores e brilhos da matriz |

---

## 8. Como funciona a comunicação

### 8.1 O pacote de 8 bytes

Todas as mensagens cabem em 8 bytes e são iguais nos dois tipos de link:

| Byte | Campo | Conteúdo |
|---|---|---|
| 0 | `MAGIC` | `0xBD`, marca para reconhecer pacotes do programa |
| 1 | `sender` | quem enviou (1 ou 2) |
| 2 | `kind` | tipo da mensagem (tabela abaixo) |
| 3 | `a` | célula (0 a 24) em ATTACK e RESULT; em READY, 1 = "o jogo já começou aqui" |
| 4 | `seq` baixo | número de sequência |
| 5 | `seq` alto | número de sequência |
| 6 | `b` | RESULT: 0 água, 1 acerto, 2 afundou |
| 7 | `c` | RESULT: bit 0 = "todos os meus navios afundaram" (fim de jogo) |

| `kind` | Mensagem | Significado |
|---|---|---|
| 1, 2, 3 | cores | vermelho, azul, verde (modo 1) |
| 10 | `READY` | minha frota está pronta |
| 11 | `ATTACK` | ataque na célula N |
| 12 | `RESULT` | na célula N deu água, acerto ou afundou |
| 13 | `RESET` | saí do jogo |
| 14 | `PING` | "ainda está aí?" (só testa a conexão) |

### 8.2 Confiabilidade

- **Confirmação (ACK):** quem recebe responde que o pacote chegou; quem enviou espera. O ACK só diz que o pacote **chegou**. Quem confirma que a jogada foi **entendida** é a mensagem `RESULT`, que é da aplicação.
- **Reenvio:** se não houver ACK, o programa tenta de novo (3 tentativas, com uma pausa que cresce).
- **Duplicatas:** o número de sequência começa num valor aleatório. Uma mensagem repetida (porque o ACK se perdeu) tem o mesmo número e é ignorada, mas respondida de novo. Um ataque repetido devolve a mesma resposta, sem contar duas vezes.
- **Perdas:** saltos na sequência são contados como pacotes perdidos.
- **Fora de turno:** ataques novos fora da vez são ignorados.

### 8.3 Link por rádio nRF24L01

Configuração usada (`firmware/nrf24_sh1107`):

| Item | Valor |
|---|---|
| Canal | 76, ou seja, 2400 + 76 = **2476 MHz** (aproximadamente 2,5 GHz) |
| Velocidade de dados | 1 Mbps |
| Potência | 0 dBm |
| CRC | 2 bytes |
| ACK automático | ligado, com até 15 retransmissões feitas pelo hardware |
| Tamanho do pacote | 8 bytes |
| Endereços (5 bytes) | placa 1 escuta em `BDV71`, placa 2 em `BDV72` |
| Espera pelo ACK | 120 ms |

O ACK do nRF24L01 é feito pelo próprio chip, mesmo quando o processador está ocupado.

### 8.4 Link por Bluetooth (HC-05 / HC-06)

O módulo HC-05 só entrega bytes soltos, como um fio sem fio. Por isso as versões `hc05_*` trazem um driver (`BtRadio`) que recria o que o nRF24L01 faz sozinho:

```
quadro de dados : [A5] [44] [8 bytes do pacote]            [soma]   11 bytes
quadro de ACK   : [A5] [41] [kind] [seq baixo] [seq alto]  [soma]    6 bytes
```

- `A5` marca o começo do quadro, `44` ('D') é dado e `41` ('A') é ACK.
- A **soma** é o byte menos significativo da soma dos bytes anteriores. Quadros com soma errada são descartados.
- Quem recebe um quadro de dados válido responde com um ACK. Quem enviou espera até **250 ms**.
- O ACK é respondido por software. Por isso as esperas do programa (piscadas, beeps, animações) usam `wait_ms()`, que continua atendendo o link enquanto espera.
- UART0 a 9600 baud (8N1).

### 8.5 nRF24L01 e HC-05 lado a lado

| | nRF24L01 | HC-05 |
|---|---|---|
| Tempo de resposta (aproximado) | **≈ 15 ms** (= 0,015 s) | **≈ 100 ms** (= 0,1 s) |
| Tipo | rádio dedicado | Bluetooth (porta serial sem fio) |
| ACK | feito pelo chip | feito pelo programa |
| Espera pelo ACK no programa | 120 ms | 250 ms |

- O nRF24L01 responde cerca de **7 vezes mais rápido** (100 ÷ 15 ≈ 6,7).
- **Milissegundos em segundos:** 1 ms = 0,001 s, a milésima parte de um segundo.
- **Frequência da antena:** 2,5 GHz = 2,5 bilhões de oscilações por segundo. Com a velocidade da luz (v ≈ 3 × 10⁸ m/s), o comprimento de onda é λ = v / f ≈ 12 cm.
- A frequência é o número de oscilações por segundo da onda, e **não** é a taxa de dados.

Os tempos de resposta são os valores aproximados observados na experiência (o programa mede o tempo até a confirmação voltar e mostra no OLED).

---

## 9. Configurando o par HC-05 / HC-06

Dois HC-05 de fábrica são ambos *slave*: ficam esperando alguém conectar e nunca se encontram sozinhos. Para formar o par, um módulo vira **master** e é ligado ao endereço do outro. Isso é feito **uma única vez** e fica gravado no módulo.

> O **HC-06 só funciona como slave**, o que basta. Ele já vem com 9600 baud e PIN 1234, então não precisa de configuração. O master precisa ser um HC-05.

### 9.1 Descobrir o endereço do slave

Escolha uma das formas:

- Ligue só o slave e procure por ele nas configurações de Bluetooth do tablet (nome `HC-06` ou `linvor`, ou o nome que você deu ao HC-05). O endereço aparece no formato `00:18:E4:30:00:06`. Não conecte, para ele não ficar ocupado.
- Se o slave for um HC-05, entre no modo AT nele e digite `AT+ADDR?`.
- Ou peça ao master que procure: no modo AT, `AT+ROLE=1`, `AT+INIT`, `AT+INQM=0,5,9`, `AT+INQ`.

### 9.2 Entrar no modo AT

1. Desligue a placa do HC-05.
2. Segure o botão do módulo e ligue a placa. O LED deve piscar **devagar** (cerca de 2 s entre piscadas): é o modo AT, a 38400 baud.
3. No Thonny, aperte **Stop** (para o `main.py`) e rode [`tools/hc05_at.py`](tools/hc05_at.py).
4. Digite um comando por vez. Cada um deve responder `OK`.

### 9.3 Configurar o master

```
AT
AT+ORGL
AT+ROLE=1
AT+CMODE=0
AT+BIND=<endereço do slave>
AT+UART=9600,0,0
AT+BIND?
```

No `AT+BIND`, use o endereço com **vírgulas** no lugar dos dois-pontos, em grupos de 4, 2 e 6 dígitos:

```
00:18:E4:30:00:06   ->   AT+BIND=0018,E4,300006
98:D3:31:FD:12:34   ->   AT+BIND=98D3,31,FD1234
```

O `AT+BIND?` deve devolver o mesmo endereço que você digitou: confira dígito por dígito.

### 9.4 Configurar o slave (se for um HC-05)

```
AT
AT+ORGL
AT+ROLE=0
AT+UART=9600,0,0
AT+ADDR?
```

### 9.5 Conferir

Desligue as duas placas e ligue de novo, **sem segurar o botão**. O master procura o slave sozinho.

| Módulo | LED | Significado |
|---|---|---|
| HC-05 | pisca rápido | procurando |
| HC-05 | duas piscadas a cada ~2 s | conectado |
| HC-06 | pisca rápido | esperando conexão |
| HC-06 | aceso fixo | conectado |

No jogo, o OLED muda de `BUSCANDO` para `LINK OK`.

### 9.6 Para conferir o que está gravado

No modo AT: `AT+ROLE?`, `AT+CMODE?`, `AT+BIND?`, `AT+UART?` e `AT+PSWD?`. O esperado é `+ROLE:1`, `+CMODE:0`, o endereço do slave, `+UART:9600,0,0` e `+PSWD:1234`. Os dois módulos precisam ter o mesmo PIN (o padrão é 1234).

---

## 10. Espelhando o OLED no tablet (extra)

A pasta `firmware/extras/espelho_oled_tablet` é o jogo com rádio nRF24L01 que, além de desenhar no OLED, **envia o mesmo conteúdo por Bluetooth** para um tablet.

- Um HC-05 na UART0 (GP0/GP1, 9600 baud) transmite as linhas de texto da tela.
- No tablet, pareie o HC-05 (PIN 1234 ou 0000) e, no app **Bluetooth Electronics**, abra o painel **Terminal** e conecte.
- Cada atualização chega como um bloco:

  ```
  ----- N1 -----
  FROTA
  SUA VEZ!
  ...
  ```

- Como funciona: cada texto desenhado no OLED também é anotado. No fim da tela, as linhas são ordenadas de cima para baixo e enviadas. A tela é reenviada só quando muda, com intervalo mínimo de 500 ms, e a cada 2 s mesmo sem mudança.
- Só o texto é espelhado. Gráficos e faixas não aparecem.
- Se o HC-05 não estiver ligado, o jogo roda normalmente.

**Nas versões `hc05_*`** o espelho vem **desligado** (`BT_MIRROR_ENABLE = False`), porque o HC-05 da UART0 já é o link entre as placas e cada módulo só mantém uma conexão. Para espelhar nelas é preciso um **terceiro** HC-05 na UART1 (GP8 = TX, GP9 = RX) e `BT_MIRROR_ENABLE = True`.

---

## 11. Ferramentas

| Arquivo | Para que serve |
|---|---|
| [`tools/hc05_at.py`](tools/hc05_at.py) | Console de comandos AT: lê o que você digita no Thonny, envia ao HC-05 a 38400 baud e mostra a resposta. Traz o passo a passo no cabeçalho. |
| [`tools/uart_teste.py`](tools/uart_teste.py) | Teste dos dois sentidos do link, sem o jogo. Cada placa envia uma mensagem por segundo e imprime o que recebe. |

**Como usar o `uart_teste.py`:** pare o `main.py` nas duas placas, abra duas janelas do Thonny (uma por placa), troque `NOME = "MESTRE"` na placa do HC-05 e `NOME = "ESCRAVA"` na do HC-06, e rode. O esperado é cada janela mostrar `enviei ...` e também `RECEBI: b'...'` com o texto da outra placa. Se uma placa envia e a outra nunca recebe, o caminho dessa placa para a outra está com problema (normalmente fiação).

---

## 12. Slides

A apresentação final está em [`slides/Oficina_Ondas_BitDogLab.pptx`](slides/Oficina_Ondas_BitDogLab.pptx), com uma cópia em PDF. A versão inicial, de antes do redesenho, está em `slides/original/`.

| # | Slide | Conteúdo |
|---|---|---|
| 1 | Capa | Título, autor e a BitDogLab emitindo ondas |
| 2 | O que são ondas? | v = λ · f, v ≈ 3 × 10⁸ m/s e o comprimento de onda marcado na onda |
| 3 | Os dois dispositivos da experiência | HC-05 (≈ 100 ms) e nRF24L01 (≈ 15 ms), milissegundos em segundos e a frequência de 2,5 GHz |
| 4 | Como a mensagem viaja | Uma BitDogLab envia, a outra recebe: botão, ondas e matriz de LEDs |
| 5 | Atividade prática | Conectar, Enviar e Observar, com a pergunta "a mensagem chegou?" |
| 6 | Perda de sinal e atenuação | Efeito da distância e dos obstáculos |
| 7 | Ondas no dia a dia | Wi-Fi, Bluetooth e 5G |
| 8 | Como jogar Batalha Naval | Passo a passo, botões e cores da matriz |
| 9 | Encerramento | Agradecimento e dúvidas |

As ilustrações da BitDogLab nos slides usam a foto real da placa, com efeitos (matriz acesa, texto no OLED, botão A pressionado) sobrepostos para representar cada etapa. Todos os textos continuam editáveis no PowerPoint.

---

## 13. Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| OLED mostra só metade da tela ou o texto invertido | driver de display errado | Use a pasta do seu display: `sh1107` para 128×128, `ssd1306` para 128×64. |
| `NRF24L01 nao respondeu` ao iniciar | alimentação ou SPI | Confira 3V3, GND e os pinos SCK/MOSI/MISO/CSN/CE. |
| Matriz com as cores trocadas entre os botões | botões físicos diferentes do código | Ajuste `BUTTON_A_PIN`, `BUTTON_B_PIN` e `BUTTON_C_PIN`. |
| Log cheio de `RX DUP` na placa que recebe | a outra placa não está recebendo o ACK | Cheque o caminho de volta (rádio ou fiação do módulo Bluetooth). |
| **HC-05:** `AT` sem resposta | fiação ou não está em modo AT | LED piscando devagar? GP0 no RXD e GP1 no TXD? Se não responder, troque `AT_BAUD` para 9600 no `hc05_at.py`. |
| **HC-05:** `AT+ROLE=1` sem resposta | o módulo saiu do modo AT (comum logo após `AT+ORGL`) | Responde `OK` ao `AT`? Se não, entre de novo no modo AT e pule o `AT+ORGL`. |
| HC-05 e HC-06 não conectam | `AT+BIND` com dígito errado, PINs diferentes, HC-06 sem energia | Confira o `AT+BIND?` dígito a dígito, o `AT+PSWD?` nos dois e o 5 V no HC-06. |
| Tablet não encontra o HC-06 | alimentação, localização do Android | LED do HC-06 piscando rápido? Use o 5 V e ligue a localização do tablet. |
| Ficam em `BUSCANDO` mesmo pareados, ou só uma placa envia | o link funciona só num sentido | Rode o `uart_teste.py` e confira GP0 → RXD e TXD → GP1 nos dois lados. |
| Botões demoram a responder no Bluetooth sem link | cada envio espera o ACK (250 ms) | Conecte o par. Com o link ok os envios são imediatos. |
| Espelho no tablet não conecta | o HC-05 só aceita uma conexão | Use um HC-05 separado para o tablet (UART1) nas versões `hc05_*`. |

---

## 14. Limitações conhecidas

- O jogo é para **duas placas**. Cada par precisa usar o mesmo tipo de link (nRF24L01 com nRF24L01, HC-05 com HC-05).
- Com Bluetooth, a resposta é cerca de 7 vezes mais lenta que com o nRF24L01 e um módulo só mantém uma conexão por vez.
- O ACK no link Bluetooth é feito por software e depende de o programa atender o link com frequência. As esperas internas já cuidam disso, mas um bloqueio longo no seu código pode causar reenvios.
- O espelho no tablet copia só o **texto** do OLED.
- Há um firmware por combinação de display e link, em vez de um único arquivo com seleção automática.

---

## 15. Créditos e referências

- **Autor:** Guilherme Cardoso Cruz, Engenharia de Computação, Unicamp.
- **BitDogLab:** projeto Escola 4.0, FEEC / Unicamp (Prof. Fabiano Fruett). Referência de hardware: *Banco de Informações de Hardware, BitDogLab V7*, 2026.
- **Imagens usadas nos slides:**
  - o diagrama do módulo HC-05 é do site The Engineering Projects (theengineeringprojects.com);
  - a foto da BitDogLab é a imagem da placa V7 fornecida pelo autor;
  - a foto do módulo nRF24L01 com antena é uma imagem de catálogo. Confirme a origem e os direitos de uso das imagens antes de publicar o repositório.

---

## 16. Licença

Este repositório ainda não tem uma licença definida.
