"""Consumidor idempotente: valida, grava uma única vez e só então confirma (ACK)."""
import hashlib
import json
import logging
import sys

import banco
import fila
from validacao import erro_de_evento

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(asctime)s PROCESSAMENTO %(message)s")
logging.getLogger("pika").setLevel(logging.WARNING)
log = logging.getLogger("consumidor")


def processar(corpo):
    """Trata uma mensagem e devolve (aceita, texto do log). Não conhece a fila."""
    try:
        evento = json.loads(corpo)
        motivo = erro_de_evento(evento)
    except ValueError:
        evento, motivo = None, "a mensagem nao e um JSON valido"
    event_id = evento.get("event_id") if isinstance(evento, dict) else None
    if motivo:
        banco.grava_invalido(hashlib.sha256(corpo).hexdigest(), motivo)
        return False, f"INVALIDO  event_id={event_id} motivo='{motivo}'"
    novo, total = banco.grava_evento(evento)
    if novo:
        return True, f"GRAVADO   event_id={event_id} total={total}"
    return True, f"DUPLICADO event_id={event_id} ignorado, total continua {total}"


def ao_receber(canal, metodo, _propriedades, corpo):
    # Se o banco falhar aqui, a exceção encerra o processo SEM ACK: o broker devolve a mensagem
    # para a fila, o Compose reinicia o consumidor e nenhum dado se perde.
    aceita, texto = processar(corpo)
    if aceita:
        canal.basic_ack(metodo.delivery_tag)
        log.info("%s -> ACK", texto)
    else:
        canal.basic_reject(metodo.delivery_tag, requeue=False)
        log.info("%s -> DLQ (%s)", texto, fila.FILA_DLQ)


def main():
    banco.preparar()
    conexao = fila.conectar()
    canal = conexao.channel()
    fila.declarar(canal)
    canal.basic_qos(prefetch_count=1)  # uma por vez: preserva a ordem e limita o que volta em uma queda
    canal.basic_consume(fila.FILA, ao_receber)
    log.info("aguardando mensagens em '%s'", fila.FILA)
    canal.start_consuming()


if __name__ == "__main__":
    main()
