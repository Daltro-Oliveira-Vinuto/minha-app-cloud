"""Mostra as mensagens da DLQ sem retirá-las de lá."""
import json

import fila

with fila.conectar() as conexao:
    canal = conexao.channel()
    fila.declarar(canal)
    n = 0
    ultima = None
    while True:
        metodo, prop, corpo = canal.basic_get(fila.FILA_DLQ)
        if metodo is None:
            break
        n, ultima = n + 1, metodo.delivery_tag
        morte = (prop.headers or {}).get("x-death", [{}])[0]
        print(json.dumps({"fila_de_origem": morte.get("queue"), "motivo_do_broker": morte.get("reason"),
                          "mensagem": corpo.decode(errors="replace")}, ensure_ascii=False))
    if ultima:
        canal.basic_nack(ultima, multiple=True, requeue=True)  # devolve: foi só uma consulta
    print(f"mensagens na DLQ: {n}")
