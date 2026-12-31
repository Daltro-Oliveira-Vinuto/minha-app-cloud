"""API de disponibilização. Não guarda nada na memória: todo o estado está no PostgreSQL,
então qualquer cópia do processo responde a qualquer requisição."""
import logging
import os

import psycopg
from flask import Flask, jsonify, request

import banco
import previsao

ALUNO_ID = "aluno-6993"
SENSOR_PADRAO = "sensor-6993"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
app = Flask(__name__)
app.json.ensure_ascii = False
app.json.sort_keys = False


def erro(mensagem, status):
    return jsonify({"erro": mensagem}), status


def arredonda(valor, casas=2):
    return None if valor is None else round(float(valor), casas)


def local(instante):
    return None if instante is None else instante.astimezone(previsao.FUSO_DA_SALA).isoformat()


@app.errorhandler(psycopg.OperationalError)
def banco_fora(_):
    # O detalhe da exceção traz o endereço do banco, por isso não vai para a resposta nem para o log
    app.logger.error("banco indisponivel")
    return erro("banco de dados indisponivel, tente de novo", 503)


@app.get("/health")
def health():
    # Não consulta o banco de propósito: se ele cair, reiniciar a API não resolve nada
    return jsonify({"status": "ok", "aluno_id": ALUNO_ID}), 200


@app.put("/itens/<item_id>")
def upsert_item(item_id):
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict) or not isinstance(dados.get("nome"), str) or not dados["nome"].strip():
        return erro("campo 'nome' obrigatorio", 400)
    return jsonify(banco.grava_item(item_id, dados["nome"])), 200


@app.get("/itens/<item_id>")
def le_item(item_id):
    item = banco.busca_item(item_id)
    return (jsonify(item), 200) if item else erro("item nao encontrado", 404)


@app.get("/resumo")
def resumo():
    r = banco.resumo()
    return jsonify({
        "aluno_id": ALUNO_ID,
        "sensores": r["sensores"] or [],
        "eventos_processados": r["n"],
        "duplicados_ignorados": r["duplicados"],
        "invalidos_isolados": r["invalidos"],
        "temperatura_c": {"media": arredonda(r["media"]), "minima": r["minima"], "maxima": r["maxima"]},
        "umidade_media_pct": arredonda(r["umidade"]),
        "luminosidade_media_lux": arredonda(r["luz"]),
        "leituras_com_movimento": r["movimento"] or 0,
        "alertas_de_temperatura": r["alertas"],
        "periodo": {"inicio": local(r["inicio"]), "fim": local(r["fim"])},
    }), 200


@app.get("/previsao")
def previsao_da_sala():
    """Usa a última hora de leituras que o pipeline gravou."""
    sensor = request.args.get("device_id", SENSOR_PADRAO)
    leituras = [{**l, "instante": l["instante"].astimezone(previsao.FUSO_DA_SALA)}
                for l in banco.ultimas_leituras(sensor, previsao.JANELA)]
    if not leituras:
        return erro(f"nenhuma leitura do sensor {sensor}", 404)
    problema = previsao.erro_de_sequencia(leituras)
    if problema:
        # O pedido está certo; é o histórico gravado que ainda não permite prever
        return erro(problema, 409)
    return jsonify({"aluno_id": ALUNO_ID, "device_id": sensor,
                    "ultima_leitura": leituras[-1]["instante"].isoformat(),
                    **previsao.prever(leituras)}), 200


@app.post("/prever")
def prever():
    """Mesmo contrato do serviço do Módulo 3: 12 leituras no corpo da requisição."""
    leituras, problema = previsao.le_corpo(request.get_json(silent=True))
    if problema:
        return erro(problema, 400)
    return jsonify(previsao.prever(leituras)), 200


if os.environ.get("DATABASE_URL"):
    try:
        banco.preparar()
    except psycopg.OperationalError:
        app.logger.error("banco indisponivel na partida; /health responde assim mesmo")
