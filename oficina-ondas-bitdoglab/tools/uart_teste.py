# uart_teste.py - testa a conversa entre os dois HC-05/HC-06, sem o jogo
#
# COMO USAR:
#  1. Nas DUAS placas, aperte Stop no Thonny (para o main.py) e rode este arquivo.
#     (Abra duas janelas do Thonny, uma para cada placa.)
#  2. Troque NOME abaixo: "MESTRE" na placa do HC-05 e "ESCRAVA" na do HC-06.
#  3. Cada placa envia uma mensagem por segundo e mostra o que recebe.
#
# O QUE ESPERAR (em cada janela):
#   enviei MESTRE 1 ...        <- o que a própria placa mandou
#   RECEBI: b'ESCRAVA 7\n'     <- o que chegou da outra placa
#
# Se uma placa mostra "enviei" mas a outra nunca mostra "RECEBI" dela,
# o caminho daquela placa para a outra está com problema.

from machine import UART, Pin
import time

NOME = "MESTRE"      # troque para "ESCRAVA" na placa do HC-06

uart = UART(0, baudrate=9600, tx=Pin(0), rx=Pin(1), rxbuf=256)
n = 0
last = time.ticks_ms()
print("Teste do link como", NOME, "- Ctrl+C para sair")
while True:
    if time.ticks_diff(time.ticks_ms(), last) >= 1000:
        last = time.ticks_ms()
        n += 1
        uart.write("{} {}\n".format(NOME, n))
        print("enviei", NOME, n)
    if uart.any():
        print("RECEBI:", uart.read())
    time.sleep_ms(10)
