# /main.py
# ============================================================
# BitDogLab V7 + HC-05 (Bluetooth) + OLED (SH1107 128x128) + Matriz 5x5 + LED RGB + buzzer
#
# O mesmo arquivo roda nas duas placas.
# O link entre as placas é feito por DOIS HC-05 (um master e um slave),
# um em cada placa, na UART0 (GP0/GP1) a 9600 baud.
# Veja tools/hc05_at.py para configurar o par de HC-05.
#
# Troque apenas NODE_ID:
# - uma placa com NODE_ID = 1
# - outra placa com NODE_ID = 2
#
# ------------------------------------------------------------
# MODO 1 - DEMO DAS CORES (o jogo que já existia)
# ------------------------------------------------------------
# - botão A envia VERMELHO
# - botão B envia AZUL
# - botão C envia VERDE
# - a placa local acende a própria matriz quando o envio dá certo
# - a outra placa recebe e acende a matriz dela igual
# - LED RGB: verde = envio ok | azul = recepção ok | vermelho + beep = falha
#
# ------------------------------------------------------------
# MODO 2 - BATALHA NAVAL
# ------------------------------------------------------------
# Para entrar no jogo, digite nas DUAS placas a sequência:
#       A  A  B  B  C  C        (dá para mudar em START_SEQUENCE)
#
# Ao completar a sequência, a placa sorteia a sua frota, mostra os
# navios em AZUL na matriz e fica aguardando o adversário.
# Quando as duas estiverem prontas, o jogo começa
# (a placa com NODE_ID = 1 faz a primeira jogada).
#
# Controles durante o jogo:
#   C = alterna a matriz entre "minha frota" e "mira no adversário"
#   B = move a mira (segure para andar mais rápido)
#   A = 1º toque: escolhe o alvo (OLED mostra a coordenada)
#       2º toque: dispara (envia o ataque pelo rádio)
#   B (depois de escolher o alvo) = cancela e volta a mirar
#   A + B + C juntos por 2 segundos = sair do jogo (nas duas placas)
#
# Cores da matriz:
#   Minha frota : azul = navio | vermelho = navio atingido | branco fraco = tiro na água
#   Mira        : verde piscando = cursor | amarelo = alvo escolhido
#                 vermelho = acertei | branco fraco = água
#
# O que o OLED (128x128) mostra:
#   Modo 1: BUSCANDO -> CONEXAO CONFIRMADA -> LINK OK, o último envio/recepção
#           (ENVIANDO, ENVIADO, RECEBEU, SEM ACK), o tempo de resposta do ACK
#           e um gráfico com as últimas medidas.
#   Jogo:   faixa grande FROTA ou MIRA (o que a matriz mostra), SUA VEZ!/VEZ ADV,
#           resultado grande da jogada e placar. A mira some fora da sua vez.
#
# Mensagens trocadas pelo rádio (todas dentro dos 8 bytes do pacote):
#   READY   = "minha frota está pronta"
#   ATTACK  = "ataque na célula N"
#   RESULT  = "na célula N deu ÁGUA / ACERTO / AFUNDOU" (+ aviso de fim de jogo)
#   RESET   = "saí do jogo"
# O ACK do rádio só diz "o pacote chegou". Quem confirma que a jogada foi
# entendida é a mensagem RESULT, que é da aplicação.
# ============================================================

from machine import Pin, I2C, PWM, UART
from micropython import const
import framebuf
import neopixel

try:
    import utime as time
except ImportError:
    import time

try:
    import random
except ImportError:
    import urandom as random


# ============================================================
# CONFIGURAÇÃO PRINCIPAL
# ============================================================

# Troque só este valor entre as duas placas.
NODE_ID = 1  # 1 em uma placa, 2 na outra
#NODE_ID = 2  # 2 em uma placa, 1 na outra

# HC-05 que faz o link entre as duas placas (UART0, conector I2C0/UART)
# HC-05 RXD <- GP0 (TX do Pico) | HC-05 TXD -> GP1 (RX do Pico)
LINK_UART_ID = 0
LINK_TX_PIN = 0
LINK_RX_PIN = 1
LINK_BAUD = 9600

# OLED da BitDogLab V7 (driver SH1107, 128x128)
# O layout das telas foi desenhado para 128x128.
OLED_SDA = 2
OLED_SCL = 3
OLED_WIDTH = 128
OLED_HEIGHT = 128

# Matriz 5x5 WS2812
MATRIX_PIN = 7
MATRIX_SIZE = 25
MATRIX_WIDTH = 5

# Botões
BUTTON_A_PIN = 5
BUTTON_B_PIN = 6
BUTTON_C_PIN = 10

# LED RGB e buzzer
LED_GREEN_PIN = 11
LED_BLUE_PIN = 12
LED_RED_PIN = 13
BUZZER_PIN = 21

# Configuração do link
PAYLOAD_SIZE = 8
# Tempo esperando a confirmação (ACK) de cada mensagem.
# O Bluetooth é bem mais lento que o rádio nRF24, por isso o valor é maior.
TX_SEND_TIMEOUT_MS = 250

# Quantas vezes o programa tenta reenviar se falhar.
APP_RETRY_COUNT = 3
APP_RETRY_BASE_MS = 8
APP_RETRY_STEP_MS = 12

# Cada placa tem um endereço próprio.
# A placa 1 escuta em BDV71
# A placa 2 escuta em BDV72
ADDR_NODE_1 = b"BDV71"
ADDR_NODE_2 = b"BDV72"

# IDs internos das cores (também identificam os botões A, B e C)
COLOR_NONE = 0
COLOR_RED = 1     # botão A
COLOR_BLUE = 2    # botão B
COLOR_GREEN = 3   # botão C
BTN_ALL = 9       # os três botões ao mesmo tempo

# Brilho das cores na matriz (modo demo)
COLOR_TABLE = {
    COLOR_RED: (20, 0, 0),
    COLOR_BLUE: (0, 0, 20),
    COLOR_GREEN: (0, 20, 0),
}

# Nome das cores para mostrar no OLED (até 8 letras, cabe em texto grande)
COLOR_WORD = {COLOR_RED: "VERMELHO", COLOR_BLUE: "AZUL", COLOR_GREEN: "VERDE"}

# Nome curto das cores para mostrar no OLED e no serial
COLOR_NAME = {
    COLOR_NONE: "---",
    COLOR_RED: "RED",
    COLOR_BLUE: "BLU",
    COLOR_GREEN: "GRN",
}

# Um byte "marca" para saber que o pacote recebido é nosso.
MAGIC = 0xBD

# Tempos das piscadas do LED RGB
RX_PULSE_MS = 40
TX_OK_PULSE_MS = 60
TX_FAIL_PULSE_MS = 120

# Beep suave para erro
BEEP_FREQ_HZ = 880
BEEP_MS = 70
BEEP_DUTY = 3500

# ------------------------------------------------------------
# Configuração da Batalha Naval
# ------------------------------------------------------------

# Sequência de botões que liga o jogo (A A B B C C).
START_SEQUENCE = (COLOR_RED, COLOR_RED, COLOR_BLUE, COLOR_BLUE, COLOR_GREEN, COLOR_GREEN)
SEQ_TIMEOUT_MS = 4000       # tempo máximo entre um toque e o próximo da sequência

# Tamanho dos navios de cada jogador (tabuleiro 5x5).
# Para um jogo mais curto: (2, 2) ou (2, 1, 1).
FLEET_SIZES = (3, 2, 2)

# Cores da matriz no jogo
COLOR_OFF = (0, 0, 0)
COLOR_SHIP = (0, 0, 20)       # navio (azul)
COLOR_HIT = (30, 0, 0)        # navio atingido / acerto (vermelho)
COLOR_MISS = (6, 6, 6)        # tiro na água (branco fraco)
COLOR_CURSOR = (0, 20, 0)     # cursor piscando (verde)
COLOR_TARGET = (20, 12, 0)    # alvo escolhido (amarelo)
COLOR_WIN = (0, 25, 0)        # fim de jogo: vitória (verde)
COLOR_LOSE = (14, 0, 0)       # fim de jogo: derrota (vermelho fraco)
COLOR_SPLASH = (12, 12, 12)   # clarão rápido quando o tiro cai na água

# Tipos de mensagem (campo "kind" do pacote). 1, 2 e 3 são as cores do modo demo.
KIND_READY = 10
KIND_ATTACK = 11
KIND_RESULT = 12
KIND_RESET = 13
KIND_PING = 14     # "ainda está aí?" (só testa a conexão, não conta nos contadores)

# Resultado de um ataque
RES_WATER = 0
RES_HIT = 1
RES_SUNK = 2
RESULT_WORD = {RES_WATER: "AGUA", RES_HIT: "ACERTO", RES_SUNK: "AFUNDOU"}

# Fases do programa
PH_DEMO = 0     # jogo das cores
PH_WAIT = 1     # frota pronta, esperando o adversário
PH_PLAY = 2     # batalha
PH_OVER = 3     # fim de jogo

# O que a matriz está mostrando
VIEW_FLEET = 0
VIEW_ATTACK = 1

# O que o jogador está fazendo na vista de ataque
AIM_MOVE = 0      # movendo a mira
AIM_CONFIRM = 1   # alvo escolhido, falta o 2º toque no A
AIM_WAIT = 2      # ataque enviado, esperando a resposta

# Tempos do monitor de conexão (modo 1)
PING_MS = 1000              # de quanto em quanto tempo testa a conexão
PING_FAILS_TO_LOSE = 2      # falhas seguidas para voltar a "BUSCANDO"
CONFIRM_BANNER_MS = 1800    # quanto tempo mostra "CONEXAO CONFIRMADA"
EVENT_HOLD_MS = 1500        # quanto tempo o aviso de envio/recepção fica na tela
RTT_HIST = 32               # quantas medidas aparecem no gráfico de tempo de resposta

# Tempos do jogo
READY_RESEND_MS = 2000      # reenvia "estou pronto" enquanto espera o adversário
RESULT_TIMEOUT_MS = 2000    # tempo esperando a resposta de um ataque
DEBOUNCE_MS = 40
BTN_REPEAT_DELAY_MS = 450   # segurar B: demora para começar a repetir
BTN_REPEAT_MS = 160         # segurar B: intervalo entre repetições
COMBO_HOLD_MS = 2000        # A+B+C para sair
BLINK_MS = 250
GAP_MAX = 50                # lacunas maiores que isso são tratadas como reinício da outra placa


# ============================================================
# DRIVER DO OLED SH1107
# ============================================================

# comandos SH1107
_SET_CONTRAST = const(0x81)
_SET_NORM_INV = const(0xA6)
_SET_DISP = const(0xAE)
_SET_SCAN_DIR = const(0xC0)
_SET_SEG_REMAP = const(0xA0)
_SET_LOW_COLUMN = const(0x00)
_SET_HIGH_COLUMN = const(0x10)
_SET_PAGE_ADDRESS = const(0xB0)


class SH1107(framebuf.FrameBuffer):
    # Esta classe prepara o display OLED para receber texto e desenhos.
    def __init__(self, width, height, external_vcc):
        self.width = width
        self.height = height
        self.external_vcc = external_vcc
        self.pages = self.height // 8
        self.buffer = bytearray(self.pages * self.width)
        super().__init__(self.buffer, self.width, self.height, framebuf.MONO_VLSB)
        self.init_display()

    def init_display(self):
        for cmd in (
            _SET_DISP,
            0xDC,
            0x00,
            0x81,
            0x6F,
            0x20,
            0xA0,
            0xC0,
            0xA6,
            0xA8,
            self.height - 1,
            0xD3,
            0x00,
            0xD5,
            0x80,
            0xD9,
            0x22,
            0xDB,
            0x35,
            0xAD,
            0x8A,
            0xAF,
        ):
            self.write_cmd(cmd)

        self.fill(0)
        self.show()

    def poweroff(self):
        self.write_cmd(_SET_DISP)

    def poweron(self):
        self.write_cmd(_SET_DISP | 0x01)

    def contrast(self, contrast):
        self.write_cmd(_SET_CONTRAST)
        self.write_cmd(contrast)

    def invert(self, invert):
        self.write_cmd(_SET_NORM_INV | (invert & 1))

    def show(self):
        for page in range(self.pages):
            self.write_cmd(_SET_PAGE_ADDRESS + page)
            self.write_cmd(_SET_LOW_COLUMN + 0)
            self.write_cmd(_SET_HIGH_COLUMN + 0)

            start = page * self.width
            end = start + self.width
            self.write_data(self.buffer[start:end])


class SH1107_I2C(SH1107):
    # Versão do OLED que usa I2C.
    def __init__(self, width, height, i2c, addr=0x3C, external_vcc=False):
        self.i2c = i2c
        self.addr = addr
        self.temp = bytearray(2)
        self.write_list = [b"\x40", None]
        super().__init__(width, height, external_vcc)

    def write_cmd(self, cmd):
        self.temp[0] = 0x80
        self.temp[1] = cmd
        self.i2c.writeto(self.addr, self.temp)

    def write_data(self, buf):
        self.write_list[1] = buf
        self.i2c.writevto(self.addr, self.write_list)


# ============================================================
# LINK BLUETOOTH ENTRE AS PLACAS (HC-05 <-> HC-05)
# ============================================================
#
# O HC-05 só entrega bytes soltos (como um fio sem fio). Por isso este
# driver cria o que o nRF24 já fazia sozinho:
#   - quadro de dados : [A5][44][8 bytes do pacote][soma]   (11 bytes)
#   - quadro de ACK   : [A5][41][kind][seq baixo][seq alto][soma]  (6 bytes)
# Quem recebe um quadro de dados válido responde com um ACK. Quem enviou
# espera esse ACK; sem ACK dentro do tempo, o envio conta como falha.
# O ACK é respondido por software, então o programa precisa "atender" o
# link com frequência (veja wait_ms e pump).

LINK_SYNC = 0xA5
LINK_DATA = 0x44    # 'D'
LINK_ACK = 0x41     # 'A'

link = None         # preenchido por build_radio()


class BtRadio:
    def __init__(self, uart_id, tx_pin, rx_pin, baud, payload_size=8):
        self.payload_size = payload_size
        self.uart = UART(
            uart_id,
            baudrate=baud,
            tx=Pin(tx_pin),
            rx=Pin(rx_pin),
            txbuf=256,
            rxbuf=512,
        )
        self.buf = b""
        self.rxq = []      # pacotes recebidos esperando o programa ler
        self.acks = []     # ACKs recebidos: (kind, seq)

    def _send_ack(self, kind, seq):
        frame = bytes([LINK_SYNC, LINK_ACK, kind & 0xFF, seq & 0xFF, (seq >> 8) & 0xFF])
        self.uart.write(frame + bytes([sum(frame) & 0xFF]))

    def pump(self):
        # Lê o que chegou na UART, separa os quadros e responde os ACKs.
        n = self.uart.any()
        if n:
            data = self.uart.read(n)
            if data:
                self.buf += data
        buf = self.buf
        size_data = 2 + self.payload_size + 1
        size_ack = 6
        i = 0
        total = len(buf)
        while i < total:
            if buf[i] != LINK_SYNC:
                i += 1
                continue
            if i + 2 > total:
                break
            kind_frame = buf[i + 1]
            if kind_frame == LINK_DATA:
                size = size_data
            elif kind_frame == LINK_ACK:
                size = size_ack
            else:
                i += 1
                continue
            if i + size > total:
                break   # quadro incompleto: espera chegar o resto
            frame = buf[i:i + size]
            if (sum(frame[:-1]) & 0xFF) != frame[-1]:
                i += 1  # soma errada: ignora este SYNC e procura o próximo
                continue
            if kind_frame == LINK_DATA:
                payload = bytes(frame[2:2 + self.payload_size])
                if len(self.rxq) < 16:
                    self.rxq.append(payload)
                self._send_ack(payload[2], payload[4] | (payload[5] << 8))
            else:
                self.acks.append((frame[2], frame[3] | (frame[4] << 8)))
                if len(self.acks) > 8:
                    self.acks.pop(0)
            i += size
        self.buf = buf[i:]
        if len(self.buf) > 64:
            self.buf = self.buf[-32:]

    # As funções abaixo mantêm os mesmos nomes do driver do nRF24,
    # então o resto do programa não precisa mudar.

    def start_listening(self, address):
        self.pump()

    def available(self):
        self.pump()
        return len(self.rxq) > 0

    def recv(self):
        self.pump()
        if not self.rxq:
            return None
        return self.rxq.pop(0)

    def send_once(self, dest_address, payload, timeout_ms=250):
        # Envia um pacote e espera o ACK da outra placa.
        if not isinstance(payload, (bytes, bytearray)):
            raise TypeError("payload deve ser bytes")
        if len(payload) > self.payload_size:
            raise ValueError("payload maior que payload_size")
        packet = bytes(payload)
        if len(packet) < self.payload_size:
            packet += b"\x00" * (self.payload_size - len(packet))

        self.pump()          # atende o que já chegou
        self.acks = []       # descarta ACKs antigos
        want = (packet[2], packet[4] | (packet[5] << 8))
        frame = bytes([LINK_SYNC, LINK_DATA]) + packet
        self.uart.write(frame + bytes([sum(frame) & 0xFF]))

        start = time.ticks_ms()
        while True:
            self.pump()      # também responde ACK de quem estiver nos enviando
            if want in self.acks:
                self.acks = []
                return True
            if time.ticks_diff(time.ticks_ms(), start) > timeout_ms:
                return False
            time.sleep_ms(2)


def wait_ms(ms):
    # Espera "ms" milissegundos, mas continua atendendo o link Bluetooth.
    # Assim a outra placa recebe o ACK mesmo durante piscadas e beeps.
    end = time.ticks_add(time.ticks_ms(), ms)
    while True:
        left = time.ticks_diff(end, time.ticks_ms())
        if left <= 0:
            return
        if link is not None:
            link.pump()
        time.sleep_ms(5 if left > 5 else left)


# ============================================================
# CONTROLE DA MATRIZ 5x5
# ============================================================

class Matrix5x5:
    # Esta classe cuida da matriz de LEDs.
    # No modo demo, cada cor recebida/enviada acende o próximo LED da sequência.
    # No jogo, a matriz é desenhada inteira de uma vez (draw_frame).
    def __init__(self, pin, count=25):
        self.np = neopixel.NeoPixel(Pin(pin, Pin.OUT), count)
        self.count = count
        self.next_index = 0
        self.clear()

    def clear(self):
        # Apaga a matriz toda e volta para a primeira posição.
        for i in range(self.count):
            self.np[i] = (0, 0, 0)
        self.np.write()
        self.next_index = 0

    def _logical_to_physical(self, logical_index):
        # A matriz física é ligada em "zigue-zague".
        # Esta função converte a posição lógica para a posição real.
        row = logical_index // MATRIX_WIDTH
        col = logical_index % MATRIX_WIDTH
        
        col = MATRIX_WIDTH - 1 - col
        if row % 2 == 1:
            col = MATRIX_WIDTH - 1 - col
        return row * MATRIX_WIDTH + col

    def push_color(self, color_id):
        # Acende o próximo LED da sequência.
        # Quando chega ao fim da matriz, limpa e recomeça.
        if color_id not in COLOR_TABLE:
            return
        if self.next_index >= self.count:
            self.clear()
        physical = self._logical_to_physical(self.next_index)
        self.np[physical] = COLOR_TABLE[color_id]
        self.np.write()
        self.next_index += 1

    def fill_color(self, color):
        # Acende a matriz inteira com uma cor só (usado nos efeitos).
        for i in range(self.count):
            self.np[i] = color
        self.np.write()

    def draw_frame(self, frame):
        # Desenha a matriz inteira a partir de uma lista com 25 cores.
        # A posição lógica i = linha * 5 + coluna (linha 0 = primeira linha).
        for i in range(self.count):
            self.np[self._logical_to_physical(i)] = frame[i]
        self.np.write()


# ============================================================
# REGRAS DA BATALHA NAVAL (não mexe em hardware)
# ============================================================

def rnd(n):
    # Número aleatório de 0 até n-1.
    return random.getrandbits(16) % n


class Battleship:
    # Guarda o estado do jogo de UM jogador.
    #
    # Células são numeradas de 0 a 24:  célula = y * 5 + x
    #   x = coluna (0 a 4), y = linha (0 a 4)

    def __init__(self):
        self.reset()

    def reset(self):
        self.ship_at = [-1] * MATRIX_SIZE      # id do navio em cada célula (-1 = água)
        self.ship_left = []                    # quantas células vivas cada navio ainda tem
        self.own_hit = [False] * MATRIX_SIZE   # células da MINHA frota que o adversário já atacou
        self.enemy_view = [0] * MATRIX_SIZE    # minha mira: 0 = desconhecido, 1 = água, 2 = acerto
        self.own_alive = 0                     # células de navio que ainda me restam
        self.enemy_alive = sum(FLEET_SIZES)    # células de navio que ainda restam ao adversário

    def place_fleet(self):
        # Sorteia a posição dos navios (horizontal ou vertical, sem sobrepor).
        while True:
            self.reset()
            ok = True
            for sid in range(len(FLEET_SIZES)):
                size = FLEET_SIZES[sid]
                cells = None
                for _ in range(200):
                    if rnd(2) == 0:
                        x = rnd(MATRIX_WIDTH - size + 1)
                        y = rnd(MATRIX_WIDTH)
                        trial = [y * MATRIX_WIDTH + x + k for k in range(size)]
                    else:
                        x = rnd(MATRIX_WIDTH)
                        y = rnd(MATRIX_WIDTH - size + 1)
                        trial = [(y + k) * MATRIX_WIDTH + x for k in range(size)]
                    if all(self.ship_at[c] < 0 for c in trial):
                        cells = trial
                        break
                if cells is None:
                    ok = False
                    break
                for c in cells:
                    self.ship_at[c] = sid
                self.ship_left.append(size)
            if ok:
                break
        self.own_alive = sum(FLEET_SIZES)

    def receive_attack(self, cell):
        # O adversário atacou a célula "cell" da minha frota.
        # Devolve (resultado, todos_os_meus_navios_afundaram).
        # Repetir o mesmo ataque devolve a mesma resposta (não conta duas vezes).
        sid = self.ship_at[cell]
        if sid < 0:
            self.own_hit[cell] = True
            return RES_WATER, False
        if not self.own_hit[cell]:
            self.own_hit[cell] = True
            self.ship_left[sid] -= 1
            self.own_alive -= 1
        if self.ship_left[sid] == 0:
            return RES_SUNK, self.own_alive == 0
        return RES_HIT, self.own_alive == 0

    def apply_result(self, cell, result):
        # Eu ataquei a célula "cell" do adversário e ele respondeu "result".
        if result == RES_WATER:
            self.enemy_view[cell] = 1
        elif self.enemy_view[cell] != 2:
            self.enemy_view[cell] = 2
            self.enemy_alive -= 1


def render_fleet(game):
    # Minha frota: azul = navio, vermelho = atingido, branco fraco = tiro na água.
    frame = [COLOR_OFF] * MATRIX_SIZE
    for i in range(MATRIX_SIZE):
        if game.ship_at[i] >= 0:
            frame[i] = COLOR_HIT if game.own_hit[i] else COLOR_SHIP
        elif game.own_hit[i]:
            frame[i] = COLOR_MISS
    return frame


def render_attack(game, cursor, cursor_color):
    # Minha mira: começa apagada e mostra o que já descobri do adversário.
    frame = [COLOR_OFF] * MATRIX_SIZE
    for i in range(MATRIX_SIZE):
        v = game.enemy_view[i]
        if v == 1:
            frame[i] = COLOR_MISS
        elif v == 2:
            frame[i] = COLOR_HIT
    if cursor_color is not None:
        frame[cursor] = cursor_color
    return frame


# ============================================================
# FUNÇÕES AUXILIARES DE ENDEREÇO
# ============================================================

def own_address():
    return ADDR_NODE_1 if NODE_ID == 1 else ADDR_NODE_2


def peer_address():
    return ADDR_NODE_2 if NODE_ID == 1 else ADDR_NODE_1


def peer_id():
    return 2 if NODE_ID == 1 else 1


# ============================================================
# FUNÇÕES DE MONTAGEM DO HARDWARE
# ============================================================

def build_radio():
    # Abre o HC-05 do link (o nome build_radio foi mantido).
    global link
    link = BtRadio(LINK_UART_ID, LINK_TX_PIN, LINK_RX_PIN, LINK_BAUD, PAYLOAD_SIZE)
    return link


def build_oled():
    # Tenta encontrar o OLED no barramento I2C.
    try:
        i2c = I2C(1, scl=Pin(OLED_SCL), sda=Pin(OLED_SDA), freq=400_000)
        devices = i2c.scan()
        if not devices:
            print("OLED: nenhum endereco I2C encontrado")
            return None
        addr = 0x3C if 0x3C in devices else devices[0]
        return SH1107_I2C(OLED_WIDTH, OLED_HEIGHT, i2c, addr=addr)
    except Exception as exc:
        print("OLED erro:", exc)
        return None


def build_buttons():
    return (
        Pin(BUTTON_A_PIN, Pin.IN, Pin.PULL_UP),
        Pin(BUTTON_B_PIN, Pin.IN, Pin.PULL_UP),
        Pin(BUTTON_C_PIN, Pin.IN, Pin.PULL_UP),
    )


def build_outputs():
    # Prepara LED RGB e buzzer.
    green = Pin(LED_GREEN_PIN, Pin.OUT, value=0)
    blue = Pin(LED_BLUE_PIN, Pin.OUT, value=0)
    red = Pin(LED_RED_PIN, Pin.OUT, value=0)
    buzzer = PWM(Pin(BUZZER_PIN))
    buzzer.duty_u16(0)
    return green, blue, red, buzzer


# ============================================================
# SINALIZAÇÃO VISUAL E SONORA
# ============================================================

def outputs_off(green, blue, red, buzzer):
    green.value(0)
    blue.value(0)
    red.value(0)
    buzzer.duty_u16(0)


def pulse_rx_ok(green, blue, red, buzzer):
    # Azul = recebi um pacote com sucesso.
    outputs_off(green, blue, red, buzzer)
    blue.value(1)
    wait_ms(RX_PULSE_MS)
    blue.value(0)


def pulse_tx_ok(green, blue, red, buzzer):
    # Verde = enviei e a outra placa confirmou.
    outputs_off(green, blue, red, buzzer)
    green.value(1)
    wait_ms(TX_OK_PULSE_MS)
    green.value(0)


def pulse_tx_fail(green, blue, red, buzzer):
    # Vermelho + beep suave = falha no envio.
    outputs_off(green, blue, red, buzzer)
    red.value(1)
    buzzer.freq(BEEP_FREQ_HZ)
    buzzer.duty_u16(BEEP_DUTY)
    wait_ms(BEEP_MS)
    buzzer.duty_u16(0)
    if TX_FAIL_PULSE_MS > BEEP_MS:
        wait_ms(TX_FAIL_PULSE_MS - BEEP_MS)
    red.value(0)


def beep(buzzer, freq, ms):
    # Um beep simples com a frequência e a duração desejadas.
    buzzer.freq(freq)
    buzzer.duty_u16(BEEP_DUTY)
    wait_ms(ms)
    buzzer.duty_u16(0)


# ============================================================
# PACOTES DO APLICATIVO
# ============================================================
#
# Pacote de 8 bytes:
#   [0] MAGIC   marca do nosso programa
#   [1] sender  quem enviou (1 ou 2)
#   [2] kind    tipo: 1, 2, 3 = cores | 10 READY | 11 ATTACK | 12 RESULT | 13 RESET
#   [3] a       ATTACK/RESULT: célula (0 a 24) | READY: 1 = "o jogo já começou aqui"
#   [4] seq     número de sequência (byte baixo)
#   [5] seq     número de sequência (byte alto)
#   [6] b       RESULT: 0 água, 1 acerto, 2 afundou
#   [7] c       RESULT: bit 0 = "todos os meus navios afundaram" (fim de jogo)

def build_packet(sender_id, kind, seq, a=0, b=0, c=0):
    packet = bytearray(PAYLOAD_SIZE)
    packet[0] = MAGIC
    packet[1] = sender_id & 0xFF
    packet[2] = kind & 0xFF
    packet[3] = a & 0xFF
    packet[4] = seq & 0xFF
    packet[5] = (seq >> 8) & 0xFF
    packet[6] = b & 0xFF
    packet[7] = c & 0xFF
    return bytes(packet)


def parse_packet(payload):
    # Lê o pacote recebido e devolve: sender, kind, seq, a, b, c
    if not payload or len(payload) < PAYLOAD_SIZE:
        return None
    if payload[0] != MAGIC:
        return None
    seq = payload[4] | (payload[5] << 8)
    return payload[1], payload[2], seq, payload[3], payload[6], payload[7]


# ============================================================
# ENVIO COM NOVAS TENTATIVAS
# ============================================================

def send_with_retry(radio, dest_addr, local_addr, payload):
    # O rádio já tenta algumas retransmissões sozinho.
    # Mesmo assim, aqui o programa faz novas tentativas em nível de aplicação.
    for attempt in range(APP_RETRY_COUNT):
        ok = radio.send_once(dest_addr, payload, timeout_ms=TX_SEND_TIMEOUT_MS)
        radio.start_listening(local_addr)
        if ok:
            return True
        wait_ms(APP_RETRY_BASE_MS + (APP_RETRY_STEP_MS * attempt) + (NODE_ID * 7))
    return False


# ============================================================
# ESPELHO DO OLED NO TABLET (OPCIONAL, precisa de um 3º HC-05 na UART1)
# HC-05 RXD <- GP8 (TX do Pico) | HC-05 TXD -> GP9 (RX do Pico)
# ============================================================

# O espelho precisa de um SEGUNDO HC-05 (o da UART0 já é o link entre as placas).
# Só ligue (True) se houver um terceiro HC-05 na UART1 (GP8 = TX, GP9 = RX).
BT_MIRROR_ENABLE = False
BT_UART_ID = 1
BT_TX_PIN = 8
BT_RX_PIN = 9
BT_BAUD = 9600
BT_MIN_INTERVAL_MS = 500    # intervalo mínimo entre telas enviadas (a 9600 baud, uma tela leva ~200 ms)
BT_REFRESH_MS = 2000        # reenvia a tela de tempos em tempos, mesmo sem mudança


class BtMirror:
    # Copia para o tablet os textos que o programa desenha no OLED.
    # draw_text() avisa cada texto desenhado (add); no fim da tela, end()
    # ordena os textos de cima para baixo e envia uma linha por texto.
    def __init__(self):
        self.uart = None
        self.capture = None
        self.lines = None
        self.last = time.ticks_add(time.ticks_ms(), -BT_REFRESH_MS)
        if not BT_MIRROR_ENABLE:
            return
        try:
            self.uart = UART(
                BT_UART_ID,
                baudrate=BT_BAUD,
                tx=Pin(BT_TX_PIN),
                rx=Pin(BT_RX_PIN),
                txbuf=512,
            )
        except Exception as exc:
            print("BT erro:", exc)

    def begin(self):
        # Chamado antes de desenhar uma tela no OLED.
        self.capture = [] if self.uart is not None else None

    def add(self, x, y, text):
        # Chamado por draw_text() a cada texto desenhado.
        if self.capture is not None:
            self.capture.append((y, x, text))

    def end(self):
        # Chamado depois de desenhar a tela: envia se mudou (ou de tempos em tempos).
        items = self.capture
        self.capture = None
        if not items:
            return
        items.sort()
        lines = [t.strip() for (_y, _x, t) in items if t.strip()]
        now = time.ticks_ms()
        since = time.ticks_diff(now, self.last)
        changed = lines != self.lines
        if (changed and since >= BT_MIN_INTERVAL_MS) or since >= BT_REFRESH_MS:
            try:
                self.uart.write("----- N{} -----\r\n".format(NODE_ID))
                for line in lines:
                    self.uart.write(line + "\r\n")
            except Exception as exc:
                print("BT write erro:", exc)
            self.last = now
            self.lines = lines


bt = BtMirror()


# ============================================================
# FUNÇÕES DE APOIO PARA OLED
# ============================================================

def fmt_num(value):
    return "-" if value is None else str(value)


def fit16(text):
    # O display é pequeno. Esta função corta texto grande.
    return text[:16]


def fmt_ms(us):
    # Converte microssegundos em texto, por exemplo 2300 -> "2.3 ms".
    if us is None:
        return "---"
    return "{}.{} ms".format(us // 1000, (us % 1000) // 100)


def draw_text(oled, text, x, y, scale=1, color=1):
    bt.add(x, y, text)   # copia o texto para o tablet (HC-05)
    # Escreve texto no OLED. scale=1 usa a fonte normal (8x8 pixels).
    # A fonte do framebuf só existe em 8x8; para ampliar, o texto é desenhado
    # num buffer pequeno e cada pixel vira um quadradinho de scale x scale.
    if scale <= 1:
        oled.text(text, x, y, color)
        return
    w = 8 * len(text)
    buf = bytearray(w)
    fb = framebuf.FrameBuffer(buf, w, 8, framebuf.MONO_VLSB)
    fb.text(text, 0, 0, 1)
    for cx in range(w):
        col = buf[cx]
        if col:
            for cy in range(8):
                if col & (1 << cy):
                    oled.fill_rect(x + cx * scale, y + cy * scale, scale, scale, color)


def draw_center(oled, text, y, scale=1, color=1):
    # Escreve o texto centralizado na largura da tela (corta se não couber).
    text = text[:OLED_WIDTH // (8 * scale)]
    x = (OLED_WIDTH - len(text) * 8 * scale) // 2
    draw_text(oled, text, x, y, scale, color)


def draw_band(oled, y, h, text, scale=2):
    # Faixa branca com texto preto (destaque).
    oled.fill_rect(0, y, OLED_WIDTH, h, 1)
    draw_center(oled, text, y + (h - 8 * scale) // 2, scale, 0)


# ============================================================
# APLICATIVO (demo das cores + Batalha Naval)
# ============================================================

class App:
    def __init__(self):
        # Monta todos os periféricos.
        self.radio = build_radio()
        self.oled = build_oled()
        self.matrix = Matrix5x5(MATRIX_PIN, MATRIX_SIZE)
        self.button_a, self.button_b, self.button_c = build_buttons()
        self.green, self.blue, self.red, self.buzzer = build_outputs()

        self.local_addr = own_address()
        self.dest_addr = peer_address()
        self.remote_id = peer_id()

        self.game = Battleship()

        # Contadores e estado de debug.
        self.stats = {
            "sent_ok": 0,
            "sent_fail": 0,
            "recv_ok": 0,
            "recv_dup": 0,
            "recv_gap": 0,
            "last_tx_seq": None,
            "last_rx_seq": None,
            "last_color": COLOR_NONE,
            "state": "BOOT",
        }

        # O número de sequência começa num valor aleatório. Assim, se uma
        # placa reiniciar, a outra não confunde as mensagens novas com antigas.
        self.tx_seq = random.getrandbits(16)

        # Estado do jogo
        self.phase = PH_DEMO
        self.me_ready = False
        self.peer_ready = False
        self.my_turn = False
        self.win = False
        self.view = VIEW_FLEET
        self.aim_state = AIM_MOVE
        self.cursor = 0
        self.pending_cell = 0
        self.wait_deadline = 0
        self.next_ready_tx = 0
        self.msg = ""

        # Botões (com filtro de ruído)
        self.raw_btn = COLOR_NONE
        self.raw_since = 0
        self.stable_btn = COLOR_NONE
        self.stable_since = 0
        self.next_repeat = 0
        self.combo_done = False
        self.seq_buf = []
        self.seq_last = 0

        # Conexão (modo 1)
        self.link_ok = False
        self.ping_fail = 0
        self.next_ping = time.ticks_add(time.ticks_ms(), 300)
        self.last_rtt_us = None
        self.rtt_hist = []
        self.confirm_until = 0
        self.last_heard = None
        self.evt_l1 = ""
        self.evt_l2 = ""
        self.evt_detail = ""
        self.evt_until = 0

        # Texto grande temporário no jogo (acertou, água, afundou...)
        self.fx_l1 = ""
        self.fx_l2 = ""
        self.fx_until = 0

        # Telas
        self.status_until = time.ticks_ms()
        self.last_draw = 0
        self.last_blink = -1
        self.dirty = True

    # --------------------------------------------------------
    # Laço principal
    # --------------------------------------------------------

    def run(self):
        outputs_off(self.green, self.blue, self.red, self.buzzer)

        # A placa começa em modo escuta.
        self.radio.start_listening(self.local_addr)

        print("BitDogLab HC-05 + Batalha Naval")
        print("NODE_ID={}".format(NODE_ID))
        print("A=RED | B=BLUE | C=GREEN")
        print("Jogo: digite A A B B C C nas duas placas")
        print("Local:", self.local_addr, "| Peer:", self.dest_addr)

        while True:
            self.step()
            time.sleep_ms(10)

    def step(self):
        self.poll_radio(time.ticks_ms())
        self.poll_buttons(time.ticks_ms())
        self.timers(time.ticks_ms())
        self.refresh(time.ticks_ms())

    # --------------------------------------------------------
    # Envio
    # --------------------------------------------------------

    def send_packet(self, kind, a=0, b=0, c=0, feedback=True):
        # Envia uma mensagem nova (com número de sequência novo).
        st = self.stats
        seq = self.tx_seq
        self.tx_seq = (self.tx_seq + 1) & 0xFFFF
        payload = build_packet(NODE_ID, kind, seq, a, b, c)

        t0 = time.ticks_us()
        ok = send_with_retry(self.radio, self.dest_addr, self.local_addr, payload)
        dt = time.ticks_diff(time.ticks_us(), t0)

        if ok:
            self.last_rtt_us = dt     # tempo até o ACK chegar
            self.push_rtt(dt)
            st["sent_ok"] += 1
            st["last_tx_seq"] = seq
            if feedback:
                pulse_tx_ok(self.green, self.blue, self.red, self.buzzer)
            print("TX OK  | kind={} a={} b={} c={} seq={} | ok={} fail={}".format(
                kind, a, b, c, seq, st["sent_ok"], st["sent_fail"]))
        else:
            self.push_rtt(-1)
            st["sent_fail"] += 1
            if feedback:
                pulse_tx_fail(self.green, self.blue, self.red, self.buzzer)
            print("TX FAIL| kind={} a={} b={} c={} seq={} | ok={} fail={}".format(
                kind, a, b, c, seq, st["sent_ok"], st["sent_fail"]))
        self.dirty = True
        return ok

    # --------------------------------------------------------
    # Recepção
    # --------------------------------------------------------

    def poll_radio(self, now):
        st = self.stats
        while self.radio.available():
            payload = self.radio.recv()
            parsed = parse_packet(payload)

            if parsed is None:
                st["state"] = "RX INV"
                self.status_until = time.ticks_add(now, 600)
                self.dirty = True
                print("RX INV | payload={}".format(payload))
                continue

            sender, kind, seq, a, b, c = parsed

            # Ignora pacote que veio de um remetente inesperado.
            if sender != self.remote_id:
                st["state"] = "RX OTH"
                self.status_until = time.ticks_add(now, 400)
                self.dirty = True
                print("RX OTH | sender={} seq={}".format(sender, seq))
                continue

            # Teste de conexão: só registra que o adversário está por perto.
            if kind == KIND_PING:
                self.last_heard = now
                self.dirty = True
                continue

            last_rx = st["last_rx_seq"]

            # Mesmo número de sequência: é a mesma mensagem chegando de novo
            # (acontece quando o ACK se perde e o remetente repete o envio).
            if last_rx is not None and seq == last_rx:
                st["recv_dup"] += 1
                st["state"] = "RX DUP"
                self.status_until = time.ticks_add(now, 500)
                self.dirty = True
                print("RX DUP | seq={} | kind={}".format(seq, kind))
                continue

            # Se pulou números, houve perda de pacote.
            if last_rx is not None:
                gap = (seq - last_rx - 1) & 0xFFFF
                if 0 < gap <= GAP_MAX:
                    st["recv_gap"] += gap

            st["last_rx_seq"] = seq
            st["recv_ok"] += 1
            self.dirty = True
            pulse_rx_ok(self.green, self.blue, self.red, self.buzzer)
            print("RX OK  | kind={} a={} b={} c={} seq={} | rx={} dup={} gap={}".format(
                kind, a, b, c, seq, st["recv_ok"], st["recv_dup"], st["recv_gap"]))

            self.handle_message(kind, a, b, c, now, seq)

    def handle_message(self, kind, a, b, c, now, seq=0):
        st = self.stats

        # ----- modo demo: cores -----
        if kind in COLOR_TABLE:
            if self.phase == PH_DEMO:
                self.matrix.push_color(kind)
                st["last_color"] = kind
                st["state"] = "RX {}".format(COLOR_NAME[kind])
                self.status_until = time.ticks_add(now, 700)
                self.set_event("RECEBEU", COLOR_WORD[kind], "de N{} seq {}".format(self.remote_id, seq))
            return

        # ----- jogo -----
        if kind == KIND_READY:
            self.on_ready(a == 1, now)
        elif kind == KIND_ATTACK:
            self.on_attack(a, now)
        elif kind == KIND_RESULT:
            self.on_result(a, b, c)
        elif kind == KIND_RESET:
            if self.phase != PH_DEMO:
                self.reset_to_demo()
            self.peer_ready = False
            st["state"] = "ADV SAIU"
            self.status_until = time.ticks_add(now, 1500)
        else:
            st["state"] = "RX KIND?"
            self.status_until = time.ticks_add(now, 500)

    def on_ready(self, started, now):
        # started = True quando o adversário já está jogando (campo "a" do pacote).
        if self.phase in (PH_DEMO, PH_WAIT):
            self.peer_ready = True
            if self.phase == PH_DEMO:
                self.stats["state"] = "ADV PRONTO"
                self.status_until = time.ticks_add(now, 3000)
            self.try_start()
            if self.phase == PH_PLAY:
                # Avisa o adversário que o jogo já começou aqui (a = 1).
                self.send_packet(KIND_READY, 1, feedback=False)
        elif self.phase == PH_PLAY and not started:
            # O adversário ainda está esperando: o meu READY deve ter se perdido.
            self.send_packet(KIND_READY, 1, feedback=False)

    def on_attack(self, cell, now):
        # O adversário atacou uma célula da minha frota.
        if self.phase not in (PH_PLAY, PH_OVER) or cell >= MATRIX_SIZE:
            return
        game = self.game
        already = game.own_hit[cell]

        # Ataque novo fora de turno é ignorado.
        # Ataque repetido (a resposta anterior se perdeu) é só respondido de novo.
        if not already and (self.phase != PH_PLAY or self.my_turn):
            return

        result, all_sunk = game.receive_attack(cell)
        self.send_packet(KIND_RESULT, cell, result, 1 if all_sunk else 0, feedback=False)

        if already:
            return

        coord = "{},{}".format(cell % MATRIX_WIDTH, cell // MATRIX_WIDTH)
        self.set_msg("ADV {} {}".format(RESULT_WORD[result], coord))
        self.my_turn = True
        self.view = VIEW_FLEET
        self.aim_state = AIM_MOVE

        if all_sunk:
            self.phase = PH_OVER
            self.win = False
            self.fx_l1 = ""
            self.refresh(time.ticks_ms())
            self.anim_lose()
            return

        if result == RES_WATER:
            self.set_fx("ERROU!", "ADV: " + coord)
        elif result == RES_HIT:
            self.set_fx("ATINGIDO", "EM " + coord)
        else:
            self.set_fx("AFUNDADO", "EM " + coord)
        self.refresh(time.ticks_ms())     # o texto aparece antes do efeito na matriz

        if result == RES_WATER:
            self.flash(COLOR_SPLASH, 1, 140, 0)
            beep(self.buzzer, 880, 60)
        elif result == RES_HIT:
            beep(self.buzzer, 400, 150)
            self.flash(COLOR_HIT, 3)
        else:
            beep(self.buzzer, 400, 120)
            wait_ms(40)
            beep(self.buzzer, 300, 200)
            self.flash(COLOR_HIT, 5, 90, 60)

    def on_result(self, cell, result, flags):
        # O adversário respondeu ao meu ataque.
        if self.phase != PH_PLAY or cell >= MATRIX_SIZE:
            return
        game = self.game
        if not (self.my_turn and cell == self.pending_cell and game.enemy_view[cell] == 0):
            return   # resposta repetida ou fora de hora

        game.apply_result(cell, result)
        self.my_turn = False      # a mira some: agora é a vez do adversário
        self.aim_state = AIM_MOVE

        coord = "{},{}".format(cell % MATRIX_WIDTH, cell // MATRIX_WIDTH)
        self.set_msg("{} {}".format(RESULT_WORD.get(result, "?"), coord))

        if flags & 1:
            self.phase = PH_OVER
            self.win = True
            self.fx_l1 = ""
            self.refresh(time.ticks_ms())
            self.anim_win()
            return

        if result == RES_WATER:
            self.set_fx("AGUA...", "EM " + coord)
        elif result == RES_HIT:
            self.set_fx("ACERTOU!", "EM " + coord)
        else:
            self.set_fx("AFUNDOU!", "EM " + coord)
        self.refresh(time.ticks_ms())

        if result == RES_WATER:
            self.flash(COLOR_SPLASH, 1, 140, 0)
        elif result == RES_HIT:
            beep(self.buzzer, 1200, 90)
            self.flash(COLOR_HIT, 3)
        else:
            beep(self.buzzer, 1200, 80)
            wait_ms(40)
            beep(self.buzzer, 1600, 160)
            self.flash(COLOR_HIT, 5, 90, 60)

    # --------------------------------------------------------
    # Botões
    # --------------------------------------------------------

    def read_buttons(self):
        a = self.button_a.value() == 0
        b = self.button_b.value() == 0
        c = self.button_c.value() == 0
        count = a + b + c
        if count == 3:
            return BTN_ALL
        if count == 1:
            if a:
                return COLOR_RED
            if b:
                return COLOR_BLUE
            return COLOR_GREEN
        return COLOR_NONE   # nenhum, ou dois ao mesmo tempo (ignorado)

    def poll_buttons(self, now):
        raw = self.read_buttons()
        if raw != self.raw_btn:
            self.raw_btn = raw
            self.raw_since = now

        event = None

        if raw != self.stable_btn and time.ticks_diff(now, self.raw_since) >= DEBOUNCE_MS:
            # O botão ficou estável: é um toque de verdade.
            self.stable_btn = raw
            self.stable_since = now
            self.combo_done = False
            self.next_repeat = time.ticks_add(now, BTN_REPEAT_DELAY_MS)
            if raw in (COLOR_RED, COLOR_BLUE, COLOR_GREEN):
                event = raw
        elif (
            self.stable_btn == COLOR_BLUE
            and self.phase == PH_PLAY
            and self.view == VIEW_ATTACK
            and self.aim_state == AIM_MOVE
            and time.ticks_diff(now, self.next_repeat) >= 0
        ):
            # Segurando B: a mira continua andando.
            self.next_repeat = time.ticks_add(now, BTN_REPEAT_MS)
            event = COLOR_BLUE

        # A + B + C segurados por um tempo: sair do jogo.
        if (
            self.stable_btn == BTN_ALL
            and not self.combo_done
            and self.phase != PH_DEMO
            and time.ticks_diff(now, self.stable_since) >= COMBO_HOLD_MS
        ):
            self.combo_done = True
            self.leave_game()
            return

        if event is not None:
            self.on_button(event, now)

    def on_button(self, btn, now):
        if self.phase == PH_DEMO:
            self.demo_button(btn, now)
        elif self.phase == PH_PLAY:
            self.play_button(btn, now)
        # PH_WAIT e PH_OVER: só o A+B+C para sair

    # ----- modo demo -----

    def check_start_sequence(self, btn, now):
        if self.seq_buf and time.ticks_diff(now, self.seq_last) > SEQ_TIMEOUT_MS:
            self.seq_buf = []
        self.seq_last = now
        self.seq_buf.append(btn)
        n = len(START_SEQUENCE)
        if len(self.seq_buf) > n:
            self.seq_buf = self.seq_buf[-n:]
        if tuple(self.seq_buf) == START_SEQUENCE:
            self.seq_buf = []
            return True
        return False

    def demo_button(self, btn, now):
        if self.check_start_sequence(btn, now):
            self.enter_ready(now)
            return

        # Comportamento original: manda a cor para a outra placa.
        st = self.stats
        word = COLOR_WORD[btn]
        st["state"] = "TX {}".format(COLOR_NAME[btn])
        self.status_until = time.ticks_add(now, 700)
        self.set_event("ENVIANDO", word, "aguardando ACK", 5000)
        self.refresh(time.ticks_ms())     # mostra "ENVIANDO" antes de bloquear no envio

        ok = self.send_packet(btn)

        if ok:
            # Só acende localmente quando houve confirmação da outra placa.
            self.matrix.push_color(btn)
            st["last_color"] = btn
            st["state"] = "TX OK"
            self.status_until = time.ticks_add(time.ticks_ms(), 700)
            self.set_event("ENVIADO", word, "ACK em " + fmt_ms(self.last_rtt_us))
        else:
            st["state"] = "NO ACK"
            self.status_until = time.ticks_add(time.ticks_ms(), 900)
            self.set_event("SEM ACK", word, "nao chegou!")

    # ----- jogo -----

    def play_button(self, btn, now):
        game = self.game

        # C: alterna entre a minha frota e a mira.
        if btn == COLOR_GREEN:
            self.view = VIEW_ATTACK if self.view == VIEW_FLEET else VIEW_FLEET
            self.dirty = True
            return

        if self.view != VIEW_ATTACK:
            self.set_msg("C = IR P/ MIRA")
            return

        if self.aim_state == AIM_WAIT:
            return   # esperando a resposta do último ataque

        if btn == COLOR_BLUE:
            if self.aim_state == AIM_CONFIRM:
                self.aim_state = AIM_MOVE
                self.set_msg("MIRA LIVRE")
            else:
                self.cursor = (self.cursor + 1) % MATRIX_SIZE
                self.dirty = True
            return

        if btn == COLOR_RED:
            if self.aim_state == AIM_MOVE:
                # 1º toque: escolhe o alvo.
                if not self.my_turn:
                    self.set_msg("VEZ DO ADV")
                elif game.enemy_view[self.cursor] != 0:
                    self.set_msg("JA ATACADO")
                else:
                    self.aim_state = AIM_CONFIRM
                    self.set_msg("A DE NOVO=FOGO")
            else:
                # 2º toque: dispara.
                self.fire()

    def fire(self):
        cell = self.cursor
        self.pending_cell = cell
        x = cell % MATRIX_WIDTH
        y = cell // MATRIX_WIDTH
        self.set_msg("ATACANDO {},{}".format(x, y))
        ok = self.send_packet(KIND_ATTACK, cell)
        if ok:
            self.aim_state = AIM_WAIT
            self.wait_deadline = time.ticks_add(time.ticks_ms(), RESULT_TIMEOUT_MS)
            self.set_msg("ENVIADO {},{}".format(x, y))
        else:
            self.aim_state = AIM_CONFIRM
            self.set_msg("SEM ACK A=REENV")

    # --------------------------------------------------------
    # Fluxo do jogo
    # --------------------------------------------------------

    def set_msg(self, text):
        self.msg = text
        self.dirty = True

    def set_event(self, l1, l2, detail, ms=EVENT_HOLD_MS):
        # Aviso grande do modo 1 (ENVIANDO, ENVIADO, RECEBEU, SEM ACK).
        self.evt_l1 = l1
        self.evt_l2 = l2
        self.evt_detail = detail
        self.evt_until = time.ticks_add(time.ticks_ms(), ms)
        self.dirty = True

    def set_fx(self, l1, l2, ms=2500):
        # Texto grande temporário no jogo (ACERTOU!, AGUA..., AFUNDOU!...).
        self.fx_l1 = l1
        self.fx_l2 = l2
        self.fx_until = time.ticks_add(time.ticks_ms(), ms)
        self.dirty = True

    def push_rtt(self, us):
        # Guarda as últimas medidas de tempo de resposta (-1 = falhou).
        self.rtt_hist.append(us)
        if len(self.rtt_hist) > RTT_HIST:
            self.rtt_hist.pop(0)

    def flash(self, color, times, on_ms=110, off_ms=80):
        # Pisca a matriz inteira (efeito de acerto, água, afundou).
        for _ in range(times):
            self.matrix.fill_color(color)
            wait_ms(on_ms)
            self.matrix.fill_color(COLOR_OFF)
            wait_ms(off_ms)
        self.dirty = True

    def anim_win(self):
        # Vitória: o verde "enche" a matriz linha por linha e pisca.
        for r in range(MATRIX_WIDTH):
            frame = [COLOR_OFF] * MATRIX_SIZE
            for i in range((r + 1) * MATRIX_WIDTH):
                frame[i] = COLOR_WIN
            self.matrix.draw_frame(frame)
            wait_ms(130)
        for f in (880, 1100, 1400):
            beep(self.buzzer, f, 110)
            wait_ms(30)
        self.flash(COLOR_WIN, 3, 150, 100)

    def anim_lose(self):
        # Derrota: vermelho piscando devagar e som grave.
        beep(self.buzzer, 300, 450)
        self.flash(COLOR_HIT, 4, 220, 140)

    def do_ping(self):
        # Testa a conexão: manda um "ping" e mede quanto tempo o ACK demora.
        payload = build_packet(NODE_ID, KIND_PING, self.tx_seq)
        t0 = time.ticks_us()
        ok = self.radio.send_once(self.dest_addr, payload, timeout_ms=TX_SEND_TIMEOUT_MS)
        dt = time.ticks_diff(time.ticks_us(), t0)
        self.radio.start_listening(self.local_addr)
        if ok:
            self.ping_fail = 0
            self.last_rtt_us = dt
            self.push_rtt(dt)
            if not self.link_ok:
                self.link_ok = True
                self.confirm_until = time.ticks_add(time.ticks_ms(), CONFIRM_BANNER_MS)
                print("LINK: conexao confirmada")
                pulse_tx_ok(self.green, self.blue, self.red, self.buzzer)
                beep(self.buzzer, 1200, 60)
        else:
            self.ping_fail += 1
            self.push_rtt(-1)
            if self.ping_fail >= PING_FAILS_TO_LOSE and self.link_ok:
                self.link_ok = False
                print("LINK: conexao perdida")
        self.dirty = True

    def enter_ready(self, now):
        # A sequência foi digitada: sorteia a frota e avisa o adversário.
        random.seed(time.ticks_us())
        self.game.place_fleet()
        self.me_ready = True
        self.phase = PH_WAIT
        self.view = VIEW_FLEET
        self.aim_state = AIM_MOVE
        self.cursor = 0
        self.win = False
        self.matrix.clear()
        self.set_msg("FROTA PRONTA")
        print("JOGO: frota sorteada, aguardando adversario")
        self.send_packet(KIND_READY, feedback=False)
        self.next_ready_tx = time.ticks_add(time.ticks_ms(), READY_RESEND_MS)
        self.try_start()

    def try_start(self):
        if self.phase == PH_WAIT and self.me_ready and self.peer_ready:
            self.phase = PH_PLAY
            self.my_turn = (NODE_ID == 1)
            self.view = VIEW_FLEET
            self.aim_state = AIM_MOVE
            self.cursor = 0
            self.set_msg("VOCE COMECA" if self.my_turn else "ADV COMECA")
            print("JOGO: comecou. my_turn={}".format(self.my_turn))
            beep(self.buzzer, 1000, 100)

    def reset_to_demo(self):
        self.phase = PH_DEMO
        self.me_ready = False
        self.my_turn = False
        self.aim_state = AIM_MOVE
        self.view = VIEW_FLEET
        self.seq_buf = []
        self.game.reset()
        self.matrix.clear()
        outputs_off(self.green, self.blue, self.red, self.buzzer)
        self.msg = ""
        self.fx_l1 = ""
        self.evt_l1 = ""
        self.next_ping = time.ticks_add(time.ticks_ms(), 500)
        self.stats["state"] = "LISTEN"
        self.status_until = time.ticks_ms()
        self.dirty = True

    def leave_game(self):
        # A + B + C: avisa o adversário e volta ao modo demo.
        self.send_packet(KIND_RESET, feedback=False)
        self.peer_ready = False
        self.reset_to_demo()
        print("JOGO: saiu")

    def timers(self, now):
        # Reenvia "estou pronto" enquanto o adversário não responde.
        if self.phase == PH_WAIT and time.ticks_diff(now, self.next_ready_tx) >= 0:
            self.send_packet(KIND_READY, feedback=False)
            self.next_ready_tx = time.ticks_add(time.ticks_ms(), READY_RESEND_MS)

        # Ataque enviado, mas a resposta não voltou.
        if (
            self.phase == PH_PLAY
            and self.aim_state == AIM_WAIT
            and time.ticks_diff(now, self.wait_deadline) >= 0
        ):
            self.aim_state = AIM_CONFIRM
            self.set_msg("SEM RESP A=REENV")

        # Modo 1: testa a conexão de tempos em tempos.
        if self.phase == PH_DEMO and time.ticks_diff(now, self.next_ping) >= 0:
            self.do_ping()
            self.next_ping = time.ticks_add(time.ticks_ms(), PING_MS)

        # Avisos grandes expiram sozinhos.
        if self.evt_l1 and time.ticks_diff(now, self.evt_until) >= 0:
            self.evt_l1 = ""
            self.dirty = True
        if self.fx_l1 and time.ticks_diff(now, self.fx_until) >= 0:
            self.fx_l1 = ""
            self.dirty = True

        # No modo demo, o status volta para LISTEN depois de um tempo.
        if (
            self.phase == PH_DEMO
            and self.stats["state"] != "LISTEN"
            and time.ticks_diff(now, self.status_until) >= 0
        ):
            self.stats["state"] = "LISTEN"
            self.dirty = True

    # --------------------------------------------------------
    # Telas
    # --------------------------------------------------------

    def refresh(self, now):
        if self.phase != PH_DEMO:
            blink = (now // BLINK_MS) & 1
            if self.dirty or blink != self.last_blink:
                self.last_blink = blink
                self.draw_matrix(blink)

        if self.dirty or time.ticks_diff(now, self.last_draw) >= 250:
            self.draw_oled()
            self.last_draw = now

        self.dirty = False

    def draw_matrix(self, blink):
        game = self.game
        if self.phase == PH_OVER:
            # Fim de jogo: a matriz inteira pisca (verde = vitória, vermelho = derrota).
            color = COLOR_WIN if self.win else COLOR_LOSE
            self.matrix.draw_frame([color if blink else COLOR_OFF] * MATRIX_SIZE)
            return
        if self.view == VIEW_FLEET:
            frame = render_fleet(game)
        else:
            # A mira só aparece na SUA vez. Fora dela, o ponteiro some.
            cursor_color = None
            if self.phase == PH_PLAY and self.my_turn:
                if self.aim_state == AIM_MOVE:
                    cursor_color = COLOR_CURSOR if blink else None
                else:
                    cursor_color = COLOR_TARGET
            frame = render_attack(game, self.cursor, cursor_color)
        self.matrix.draw_frame(frame)

    def draw_oled(self):
        oled = self.oled
        if oled is None:
            return
        oled.fill(0)      # sempre limpa a tela antes de escrever
        bt.begin()
        now = time.ticks_ms()
        if self.phase == PH_DEMO:
            self.screen_demo(oled, now)
        elif self.phase == PH_WAIT:
            self.screen_wait(oled, now)
        elif self.phase == PH_PLAY:
            self.screen_play(oled, now)
        else:
            self.screen_over(oled, now)
        oled.show()
        bt.end()

    def screen_demo(self, oled, now):
        st = self.stats
        draw_band(oled, 0, 20, "N{}<>N{}".format(NODE_ID, self.remote_id), 2)

        # Estado da conexão
        if self.link_ok and time.ticks_diff(now, self.confirm_until) < 0:
            oled.fill_rect(0, 24, OLED_WIDTH, 34, 1)
            draw_center(oled, "CONEXAO", 27, 2, 0)
            draw_center(oled, "CONFIRMADA!", 46, 1, 0)
        elif self.link_ok:
            draw_center(oled, "LINK OK", 26, 2)
            draw_center(oled, "conectado a N{}".format(self.remote_id), 46, 1)
        else:
            draw_center(oled, "BUSCANDO", 26, 2)
            dots = "." * (1 + (now // 400) % 3)
            draw_center(oled, "procurando N{}{}".format(self.remote_id, dots), 46, 1)

        # Último envio ou recepção
        if self.evt_l1:
            draw_center(oled, self.evt_l1, 62, 2)
            draw_center(oled, self.evt_l2, 78, 2)
            draw_center(oled, self.evt_detail, 95, 1)
        else:
            draw_center(oled, "APERTE", 62, 2)
            draw_center(oled, "A  B  C", 78, 2)
            draw_center(oled, "TX {} F {} RX {}".format(st["sent_ok"], st["sent_fail"], st["recv_ok"]), 95, 1)

        # Tempo de resposta e gráfico
        draw_center(oled, "RESP: " + fmt_ms(self.last_rtt_us), 104, 1)
        for i in range(len(self.rtt_hist)):
            v = self.rtt_hist[i]
            x = i * 4
            if v < 0:
                oled.fill_rect(x + 1, 112, 1, 16, 1)          # falha: traço fino e alto
            else:
                h = 2 + min(14, v * 14 // 20000)               # 20 ms = barra cheia
                oled.fill_rect(x, 128 - h, 3, h, 1)

    def screen_wait(self, oled, now):
        draw_band(oled, 0, 20, "BATALHA", 2)
        draw_center(oled, "NAVAL", 24, 2)
        draw_center(oled, "FROTA", 52, 2)
        draw_center(oled, "PRONTA!", 68, 2)
        dots = "." * (1 + (now // 400) % 3)
        draw_center(oled, "esperando o", 94, 1)
        draw_center(oled, "adversario" + dots, 104, 1)
        draw_center(oled, "Sair: A+B+C 2s", 118, 1)

    def screen_play(self, oled, now):
        st = self.stats
        game = self.game
        x = self.cursor % MATRIX_WIDTH
        y = self.cursor // MATRIX_WIDTH

        # 1) Qual campo a matriz está mostrando
        if self.view == VIEW_FLEET:
            draw_band(oled, 0, 28, "FROTA", 3)
            draw_center(oled, "matriz=sua frota", 31, 1)
        else:
            draw_band(oled, 0, 28, "MIRA", 3)
            draw_center(oled, "matriz=sua mira", 31, 1)

        # 2) De quem é a vez
        if self.my_turn:
            draw_band(oled, 40, 20, "SUA VEZ!", 2)
        else:
            draw_center(oled, "VEZ ADV", 42, 2)

        # 3) O que fazer agora (ou o resultado da última jogada)
        if self.fx_l1:
            l1, l2 = self.fx_l1, self.fx_l2
        elif not self.my_turn:
            l1, l2 = "AGUARDE", "ADV JOGA"
        elif self.view == VIEW_FLEET:
            l1, l2 = "APERTE C", "P/ MIRAR"
        elif self.aim_state == AIM_MOVE:
            l1, l2 = "MIRA", "x={} y={}".format(x, y)
        elif self.aim_state == AIM_CONFIRM:
            l1, l2 = "ALVO", "x={} y={}".format(x, y)
        else:
            l1, l2 = "ENVIADO", "x={} y={}".format(x, y)
        draw_center(oled, l1, 64, 2)
        draw_center(oled, l2, 80, 2)

        # 4) Dica ou mensagem, placar e comunicação
        hint = self.msg
        if not hint and self.my_turn and self.view == VIEW_ATTACK and self.aim_state == AIM_MOVE:
            hint = "B=MOVE A=ALVO"
        draw_center(oled, hint, 99, 1)
        draw_center(oled, "NAVIOS SEU{} ADV{}".format(game.own_alive, game.enemy_alive), 109, 1)
        draw_center(oled, "TX{} F{} RX{}".format(st["sent_ok"], st["sent_fail"], st["recv_ok"]), 119, 1)

    def screen_over(self, oled, now):
        game = self.game
        blink = (now // 500) & 1
        draw_band(oled, 0, 28, "FIM", 3)
        if self.win:
            if blink:
                draw_band(oled, 36, 20, "VITORIA!", 2)
            else:
                draw_center(oled, "VITORIA!", 40, 2)
            draw_center(oled, "Voce afundou", 66, 1)
            draw_center(oled, "todos os navios", 76, 1)
            draw_center(oled, "do adversario!", 86, 1)
        else:
            if blink:
                draw_band(oled, 36, 20, "DERROTA", 2)
            else:
                draw_center(oled, "DERROTA", 40, 2)
            draw_center(oled, "Seus navios", 66, 1)
            draw_center(oled, "foram afundados", 76, 1)
        draw_center(oled, "NAVIOS SEU{} ADV{}".format(game.own_alive, game.enemy_alive), 100, 1)
        draw_center(oled, "Sair: A+B+C 2s", 118, 1)


# ============================================================
# PROGRAMA PRINCIPAL
# ============================================================

def main():
    if NODE_ID not in (1, 2):
        raise ValueError("NODE_ID deve ser 1 ou 2")
    App().run()


main()
