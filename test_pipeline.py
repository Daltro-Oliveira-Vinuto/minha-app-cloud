"""Regras do consumidor, com um banco e um canal de mentira. O caminho com RabbitMQ e
PostgreSQL de verdade é testado por scripts/testar_pipeline.sh."""
import json
from types import SimpleNamespace

import pytest

import consumidor
import simulador_iot
from validacao import erro_de_evento


class CanalFalso:
    def __init__(self):
        self.acoes = []

    def basic_ack(self, tag):
        self.acoes.append("ack")

    def basic_reject(self, tag, requeue):
        self.acoes.append(f"reject requeue={requeue}")


@pytest.fixture
def gravados(monkeypatch):
    ids, invalidos = [], []

    def grava_evento(e):
        novo = e["event_id"] not in ids
        if novo:
            ids.append(e["event_id"])
        return novo, len(ids)

    monkeypatch.setattr(consumidor.banco, "grava_evento", grava_evento)
    monkeypatch.setattr(consumidor.banco, "grava_invalido", lambda *a: invalidos.append(a))
    return SimpleNamespace(ids=ids, invalidos=invalidos)


def entrega(canal, corpo):
    consumidor.ao_receber(canal, SimpleNamespace(delivery_tag=1), None, corpo)


def test_fluxo_completo_grava_12_ignora_1_e_isola_1(gravados):
    canal = CanalFalso()
    for _, evento in simulador_iot.montar_fluxo():
        entrega(canal, json.dumps(evento).encode())
    assert len(gravados.ids) == 12
    assert len(gravados.invalidos) == 1
    assert canal.acoes == ["ack"] * 13 + ["reject requeue=False"]


def test_se_o_banco_falha_a_mensagem_nao_recebe_ack(monkeypatch):
    def falha(_):
        raise RuntimeError("banco fora")
    monkeypatch.setattr(consumidor.banco, "grava_evento", falha)
    canal = CanalFalso()
    evento = simulador_iot.montar_fluxo()[0][1]
    with pytest.raises(RuntimeError):
        entrega(canal, json.dumps(evento).encode())
    assert canal.acoes == []


def test_reenvio_do_sensor_gera_o_mesmo_event_id():
    a, b = simulador_iot.montar_fluxo(), simulador_iot.montar_fluxo()
    assert [e["event_id"] for _, e in a] == [e["event_id"] for _, e in b]


@pytest.mark.parametrize("campo,valor,trecho", [
    ("event_id", "123", "event_id"),
    ("device_id", "", "device_id"),
    ("timestamp", "2026-03-31T09:00:00", "fuso"),
    ("temperatura_c", "quente", "deve ser numero"),
    ("temperatura_c", 500, "fora da faixa"),
    ("movimento", 0.5, "0 ou 1"),
])
def test_motivo_de_cada_evento_invalido(campo, valor, trecho):
    evento = {**simulador_iot.montar_fluxo()[0][1], campo: valor}
    assert trecho in erro_de_evento(evento)


def test_45_graus_e_aceito(gravados):
    evento = {**simulador_iot.montar_fluxo()[0][1], "temperatura_c": 45}
    assert erro_de_evento(evento) is None


@pytest.mark.parametrize("corpo", [b"isto nao e json", b"\xff\xfe\x00", b"[]", b"null"])
def test_mensagem_ilegivel_vai_para_a_dlq(gravados, corpo):
    canal = CanalFalso()
    entrega(canal, corpo)
    assert canal.acoes == ["reject requeue=False"]
