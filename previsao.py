"""IA do projeto: a sala A1 vai estar ocupada daqui a 30 minutos?

O modelo é a floresta de 200 árvores treinada no Módulo 3 (projeto_ia_sala_a1.ipynb).
As features são as mesmas do notebook, calculadas aqui sem pandas para caber nos 512 MB
do plano gratuito.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import numpy as np

from validacao import erro_de_medidas

JANELA = 12  # a maior janela do modelo é de 1 hora: 12 leituras de 5 em 5 minutos
PASSO = timedelta(minutes=5)
HORIZONTE = timedelta(minutes=30)
LIMIAR = 0.57  # maior limiar que ainda dava 90% de recall na validação
VERSAO = "3.8-floresta-200-janelas-v1"
FUSO_DA_SALA = timezone(timedelta(hours=-3))  # Brasília, sem horário de verão

_modelo = joblib.load(Path(__file__).parent / "modelo" / "modelo.joblib")
_modelo.set_params(n_jobs=1)  # para responder uma linha, paralelizar só atrapalha
del _modelo.feature_names_in_  # o treino usou nomes de coluna; aqui vai só a lista, na mesma ordem


def features(leituras):
    """Na ordem do treino: hora, dia_semana, temp_media_1h, temp_desvio_1h,
    temp_diff_30min, lux_media_30min, movimento_media_30min."""
    t = np.array([l["temperatura_c"] for l in leituras], dtype=float)
    lux = np.array([l["luminosidade_lux"] for l in leituras], dtype=float)
    mov = np.array([l["movimento"] for l in leituras], dtype=float)
    agora = leituras[-1]["instante"]
    return [agora.hour, agora.weekday(), t.mean(), t.std(ddof=1), t[-1] - t[-7],
            lux[-6:].mean(), mov[-6:].mean()]


def regra_do_calendario(agora):
    """Dia útil, das 8h às 18h, menos o almoço. No teste do Módulo 3 ela errou menos que o
    modelo (64 leituras contra 88), por isso as duas respostas saem juntas."""
    t = agora + HORIZONTE
    return t.weekday() < 5 and 8 <= t.hour < 18 and t.hour != 12


def erro_de_sequencia(leituras):
    if len(leituras) != JANELA:
        return f"sao necessarias {JANELA} leituras, recebidas {len(leituras)}"
    instantes = [l["instante"] for l in leituras]
    if any(b - a != PASSO for a, b in zip(instantes, instantes[1:])):
        return "as leituras devem estar em ordem, de 5 em 5 minutos, sem buracos"
    return None


def le_corpo(corpo):
    """Converte o JSON de POST /prever. Devolve (leituras, None) ou (None, motivo do erro)."""
    if not isinstance(corpo, dict) or not isinstance(corpo.get("leituras"), list):
        return None, "o corpo deve ser um objeto JSON com a lista leituras"
    leituras = []
    for i, item in enumerate(corpo["leituras"], start=1):
        if not isinstance(item, dict):
            return None, f"leitura {i}: deve ser um objeto com os campos do sensor"
        try:
            instante = datetime.strptime(item["timestamp"], "%Y-%m-%d %H:%M")
        except (KeyError, ValueError, TypeError):
            return None, f"leitura {i}: timestamp ausente ou invalido, use AAAA-MM-DD HH:MM"
        erro = erro_de_medidas(item)
        if erro:
            return None, f"leitura {i}: {erro}"
        leituras.append({**item, "instante": instante})
    erro = erro_de_sequencia(leituras)
    return (None, erro) if erro else (leituras, None)


def prever(leituras):
    p = float(_modelo.predict_proba(np.array([features(leituras)]))[0, 1])
    return {
        "ocupada_em_30min": p >= LIMIAR,
        "probabilidade": round(p, 3),
        "limiar": LIMIAR,
        "modelo_versao": VERSAO,
        "regra_calendario": regra_do_calendario(leituras[-1]["instante"]),
    }
