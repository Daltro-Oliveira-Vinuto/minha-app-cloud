"""Persistência em PostgreSQL. É o único lugar do sistema que guarda estado."""
import os

import psycopg
from psycopg.rows import dict_row

ALERTA_TEMPERATURA_C = 45  # possível princípio de incêndio: aceita a leitura, mas conta o alerta

ESQUEMA = """
CREATE TABLE IF NOT EXISTS eventos (
    event_id         uuid PRIMARY KEY,           -- a chave primária é o que garante a idempotência
    device_id        text NOT NULL,
    instante         timestamptz NOT NULL,
    temperatura_c    double precision NOT NULL,
    umidade_pct      double precision NOT NULL,
    luminosidade_lux double precision NOT NULL,
    movimento        smallint NOT NULL,
    processado_em    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS eventos_por_sensor ON eventos (device_id, instante DESC);
CREATE TABLE IF NOT EXISTS duplicados (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id    uuid NOT NULL,
    recebido_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS invalidos (
    impressao   text PRIMARY KEY,                -- SHA-256 da mensagem: reentrega não conta duas vezes
    motivo      text NOT NULL,
    recebido_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS itens (id text PRIMARY KEY, nome text NOT NULL);
"""


def conectar():
    """Uma conexão por operação. O banco gratuito adormece e derruba conexões paradas, e
    são poucas mensagens por minuto: abrir de novo custa menos do que tratar conexão morta."""
    return psycopg.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row,
        connect_timeout=15,
        client_encoding="UTF8",
        prepare_threshold=None,  # compatível com o pooler do provedor
    )


def preparar(zerar=False):
    with conectar() as con:
        # API e consumidor sobem juntos: a trava impede que os dois criem as tabelas ao mesmo tempo
        con.execute("SELECT pg_advisory_xact_lock(6993)")
        con.execute(ESQUEMA)
        if zerar:
            con.execute("TRUNCATE eventos, duplicados, invalidos, itens")


def grava_evento(e):
    """Grava o evento e devolve (é_novo, total). Um event_id repetido não altera a tabela."""
    with conectar() as con:  # sai do bloco com COMMIT, ou com ROLLBACK se algo falhar
        novo = con.execute(
            """INSERT INTO eventos (event_id, device_id, instante, temperatura_c,
                                    umidade_pct, luminosidade_lux, movimento)
               VALUES (%(event_id)s, %(device_id)s, %(timestamp)s, %(temperatura_c)s,
                       %(umidade_pct)s, %(luminosidade_lux)s, %(movimento)s)
               ON CONFLICT (event_id) DO NOTHING RETURNING event_id""",
            e,
        ).fetchone()
        if novo is None:
            con.execute("INSERT INTO duplicados (event_id) VALUES (%s)", (e["event_id"],))
        total = con.execute("SELECT count(*) AS n FROM eventos").fetchone()["n"]
    return novo is not None, total


def grava_invalido(impressao, motivo):
    with conectar() as con:
        con.execute(
            "INSERT INTO invalidos (impressao, motivo) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (impressao, motivo),
        )


def resumo():
    with conectar() as con:
        r = con.execute(
            """SELECT count(*) AS n, array_agg(DISTINCT device_id) AS sensores,
                      avg(temperatura_c) AS media, min(temperatura_c) AS minima,
                      max(temperatura_c) AS maxima, avg(umidade_pct) AS umidade,
                      avg(luminosidade_lux) AS luz, sum(movimento) AS movimento,
                      count(*) FILTER (WHERE temperatura_c >= %s) AS alertas,
                      min(instante) AS inicio, max(instante) AS fim
               FROM eventos""",
            (ALERTA_TEMPERATURA_C,),
        ).fetchone()
        r["duplicados"] = con.execute("SELECT count(*) AS n FROM duplicados").fetchone()["n"]
        r["invalidos"] = con.execute("SELECT count(*) AS n FROM invalidos").fetchone()["n"]
    return r


def ultimas_leituras(device_id, quantidade):
    with conectar() as con:
        linhas = con.execute(
            """SELECT instante, temperatura_c, luminosidade_lux, movimento FROM eventos
               WHERE device_id = %s ORDER BY instante DESC LIMIT %s""",
            (device_id, quantidade),
        ).fetchall()
    return linhas[::-1]


def grava_item(item_id, nome):
    with conectar() as con:
        return con.execute(
            """INSERT INTO itens VALUES (%s, %s)
               ON CONFLICT (id) DO UPDATE SET nome = excluded.nome RETURNING id, nome""",
            (item_id, nome),
        ).fetchone()


def busca_item(item_id):
    with conectar() as con:
        return con.execute("SELECT id, nome FROM itens WHERE id = %s", (item_id,)).fetchone()


if __name__ == "__main__":
    import sys

    preparar(zerar="--zerar" in sys.argv)
    print("tabelas prontas" + (" e vazias" if "--zerar" in sys.argv else ""))
