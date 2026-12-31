import csv
from pathlib import Path

import psycopg
import pytest

import banco
from app import app


@pytest.fixture
def client():
    return app.test_client()


@pytest.fixture
def corpo():
    """As 12 leituras de 31/03, das 9h às 9h55, que o relatório do Módulo 3 usou."""
    with (Path(__file__).parent / "dados" / "leituras_sala_a1.csv").open() as f:
        return {"leituras": [{"timestamp": l["timestamp"], "temperatura_c": float(l["temperatura_c"]),
                              "luminosidade_lux": float(l["luminosidade_lux"]),
                              "movimento": int(l["movimento"])} for l in csv.DictReader(f)]}


def test_health_responde_ok_com_o_meu_id(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "aluno_id": "aluno-6993"}


@pytest.mark.parametrize("invalido", [{}, {"valor": 1}, ["nome"], "nome", {"nome": ""}, {"nome": 5}])
def test_put_sem_nome_devolve_400(client, invalido):
    assert client.put("/itens/1", json=invalido).status_code == 400


def test_prever_repete_a_resposta_do_modulo_3(client, corpo):
    resp = client.post("/prever", json=corpo)
    assert resp.status_code == 200
    r = resp.get_json()
    assert (r["ocupada_em_30min"], r["probabilidade"], r["limiar"]) == (True, 0.99, 0.57)
    assert r["regra_calendario"] is True


def test_prever_recusa_leitura_incompleta(client, corpo):
    del corpo["leituras"][2]["luminosidade_lux"]
    resp = client.post("/prever", json=corpo)
    assert (resp.status_code, resp.get_json()["erro"]) == (400, "leitura 3: falta o campo luminosidade_lux")


def test_prever_recusa_temperatura_absurda(client, corpo):
    corpo["leituras"][-1]["temperatura_c"] = 500
    resp = client.post("/prever", json=corpo)
    assert (resp.status_code, resp.get_json()["erro"]) == (
        400, "leitura 12: temperatura_c = 500 fora da faixa de -10 a 60")


@pytest.mark.parametrize("ruim", [None, [], {}, {"leituras": "x"}, {"leituras": [1] * 12}])
def test_prever_recusa_corpo_malformado(client, ruim):
    assert client.post("/prever", json=ruim).status_code == 400


def test_prever_recusa_buraco_no_tempo(client, corpo):
    corpo["leituras"][-1]["timestamp"] = "2026-03-31 11:00"
    assert client.post("/prever", json=corpo).status_code == 400


def test_banco_fora_do_ar_vira_503_sem_vazar_detalhe(client, monkeypatch):
    def cai():
        raise psycopg.OperationalError("host=segredo password=segredo")
    monkeypatch.setattr(banco, "resumo", cai)
    resp = client.get("/resumo")
    assert resp.status_code == 503
    assert "segredo" not in resp.get_data(as_text=True)
    assert client.get("/health").status_code == 200
