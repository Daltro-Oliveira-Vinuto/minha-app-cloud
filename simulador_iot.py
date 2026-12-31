"""Simulador do sensor da sala A1.

Reproduz a última hora de leituras de 31/03/2026, das 9h às 9h55, do dataset sintético do
Módulo 3, e coloca dois problemas de propósito: um evento repetido e um evento inválido.
"""
import csv
import json
import logging
import os
import sys
import time
import uuid
from pathlib import Path

import pika

import fila

DEVICE_ID = "sensor-6993"
INTERVALO_S = float(os.environ.get("INTERVALO_S", "0.5"))  # na sala seriam 300 s
ARQUIVO = Path(__file__).parent / "dados" / "leituras_sala_a1.csv"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(asctime)s INGESTAO      %(message)s")
logging.getLogger("pika").setLevel(logging.WARNING)
log = logging.getLogger("simulador")


def gerar_evento(linha):
    instante = linha["timestamp"].replace(" ", "T") + ":00-03:00"
    return {
        # uuid5: o mesmo sensor no mesmo instante gera sempre o mesmo id. Se o aparelho reiniciar
        # e reenviar a leitura, ela continua reconhecível; com uuid4 pareceria um evento novo.
        "event_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{DEVICE_ID}/{instante}")),
        "device_id": DEVICE_ID,
        "timestamp": instante,
        "temperatura_c": float(linha["temperatura_c"]),
        "umidade_pct": float(linha["umidade_pct"]),
        "luminosidade_lux": float(linha["luminosidade_lux"]),
        "movimento": int(linha["movimento"]),
    }


def montar_fluxo():
    """Devolve a lista de (tipo, evento) na ordem em que será publicada."""
    with ARQUIVO.open(newline="") as f:
        eventos = [gerar_evento(l) for l in csv.DictReader(f)]
    fluxo = [("normal", e) for e in eventos]
    fluxo.insert(6, ("DUPLICADO", eventos[5]))  # reenvio do 6º evento, com o mesmo event_id
    invalido = gerar_evento({"timestamp": "2026-03-31 10:00", "temperatura_c": 500, "umidade_pct": 55,
                             "luminosidade_lux": 700, "movimento": 1})
    fluxo.append(("INVALIDO", invalido))        # 500 °C: defeito do sensor
    return fluxo


def main():
    with fila.conectar() as conexao:
        canal = conexao.channel()
        fila.declarar(canal)
        canal.confirm_delivery()  # publish só retorna depois que o broker guardou a mensagem
        fluxo = montar_fluxo()
        for n, (tipo, evento) in enumerate(fluxo, start=1):
            canal.basic_publish("", fila.FILA, json.dumps(evento),
                                pika.BasicProperties(content_type="application/json", delivery_mode=2,
                                                     message_id=evento["event_id"]))
            log.info("%02d/%d %-9s %s", n, len(fluxo), tipo, json.dumps(evento))
            time.sleep(INTERVALO_S)
        log.info("fim: %d mensagens publicadas por %s", len(fluxo), DEVICE_ID)


if __name__ == "__main__":
    main()
