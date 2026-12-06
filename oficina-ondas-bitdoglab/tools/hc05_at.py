# hc05_at.py - configura o HC-05 pelo Pico (modo AT)
#
# COMO USAR (faça uma placa de cada vez):
#  1. Desligue a BitDogLab.
#  2. Segure o botão do módulo HC-05 (ou mantenha o pino KEY/EN em 3V3)
#     e ligue a placa. O LED do HC-05 pisca LENTO (~a cada 2 s) = modo AT.
#  3. No Thonny, aperte Stop (para o main.py) e rode este arquivo.
#  4. Digite os comandos abaixo, um por vez (cada um deve responder OK).
#
# --- PLACA ESCRAVA (slave) ---
#   AT                      -> OK
#   AT+ORGL                 -> OK   (volta ao padrão de fábrica)
#   AT+ROLE=0               -> OK   (0 = slave)
#   AT+UART=9600,0,0        -> OK
#   AT+ADDR?                -> +ADDR:98d3:31:fd1234   (ANOTE este endereço)
#
# --- PLACA MESTRE (master) ---
#   AT
#   AT+ORGL
#   AT+ROLE=1               -> OK   (1 = master)
#   AT+CMODE=0              -> OK   (conecta só no endereço ligado abaixo)
#   AT+BIND=98d3,31,fd1234  -> OK   (endereço do slave, com VÍRGULAS no lugar de ":")
#   AT+UART=9600,0,0        -> OK
#
# Depois, desligue as duas placas e ligue de novo (sem segurar o botão).
# O master procura o slave sozinho. Conectado: o LED do HC-05 passa a
# piscar duas vezes a cada ~2 s. No jogo, o OLED mostra "LINK OK".
#
# Se não houver resposta: confira TX/RX (GP0 -> RXD, GP1 <- TXD) e se o
# LED está piscando devagar. Alguns módulos usam 9600 no modo AT; nesse
# caso troque AT_BAUD abaixo para 9600.

from machine import UART, Pin
import time

AT_BAUD = 38400
uart = UART(0, baudrate=AT_BAUD, tx=Pin(0), rx=Pin(1), rxbuf=256)

print("HC-05 modo AT a {} baud. Ctrl+C para sair.".format(AT_BAUD))
while True:
    cmd = input("AT> ").strip()
    if not cmd:
        continue
    uart.write(cmd + "\r\n")
    time.sleep_ms(800)
    resp = uart.read()
    if resp:
        try:
            print(str(resp, "utf-8").strip())
        except Exception:
            print(resp)
    else:
        print("(sem resposta)")
