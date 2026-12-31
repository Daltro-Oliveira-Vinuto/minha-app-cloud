"""Topologia do RabbitMQ: a fila principal e a fila de mensagens mortas (DLQ)."""
import os
import time

import pika

FILA = "telemetria"
FILA_DLQ = "telemetria.dlq"
MAX_ENTREGAS = 5  # uma mensagem que derruba o consumidor 5 vezes também vai para a DLQ


def conectar(tentativas=30):
    parametros = pika.ConnectionParameters(host=os.environ.get("AMQP_HOST", "localhost"), heartbeat=60)
    for n in range(1, tentativas + 1):
        try:
            return pika.BlockingConnection(parametros)
        except pika.exceptions.AMQPConnectionError:
            if n == tentativas:
                raise
            time.sleep(2)


def declarar(canal):
    canal.queue_declare(FILA_DLQ, durable=True, arguments={"x-queue-type": "quorum"})
    canal.queue_declare(FILA, durable=True, arguments={
        "x-queue-type": "quorum",               # só a quorum conta quantas vezes entregou
        "x-delivery-limit": MAX_ENTREGAS,
        "x-dead-letter-exchange": "",           # exchange padrão: entrega direto na fila de mesmo nome
        "x-dead-letter-routing-key": FILA_DLQ,
    })
