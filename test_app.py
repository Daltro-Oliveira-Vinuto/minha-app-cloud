import pytest

from app import app


@pytest.fixture
def client():
    return app.test_client()


def test_health_responde_ok_com_o_meu_id(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"
    assert resp.get_json()["aluno_id"] == "aluno-6993"


def test_put_valido_devolve_200(client):
    resp = client.put("/itens/1", json={"nome": "Sensor-A"})
    assert resp.status_code == 200
    assert resp.get_json() == {"id": "1", "nome": "Sensor-A"}


@pytest.mark.parametrize("corpo", [{}, {"valor": 1}, ["nome"], "nome"])
def test_put_sem_nome_devolve_400(client, corpo):
    resp = client.put("/itens/1", json=corpo)
    assert resp.status_code == 400
    assert "nome" in resp.get_json()["erro"]
