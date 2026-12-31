"""Regras que uma leitura do sensor precisa cumprir. A API e o consumidor usam as mesmas."""
import math
from datetime import datetime
from numbers import Real
from uuid import UUID

# Limites físicos dos sensores, não os do dataset: 45 °C é raro, mas pode ser um princípio
# de incêndio e não deve ser recusado. Já 500 °C só pode ser defeito.
FAIXAS = {
    "temperatura_c": (-10, 60),
    "luminosidade_lux": (0, 100_000),
    "movimento": (0, 1),
}
FAIXAS_EVENTO = {**FAIXAS, "umidade_pct": (0, 100)}


def erro_de_medidas(leitura, faixas=FAIXAS):
    """Devolve None se as medidas estiverem certas, ou o motivo do primeiro erro."""
    for campo, (minimo, maximo) in faixas.items():
        if campo not in leitura:
            return f"falta o campo {campo}"
        valor = leitura[campo]
        # True e False contam como número em Python, por isso são barrados à parte
        if isinstance(valor, bool) or not isinstance(valor, Real) or not math.isfinite(valor):
            return f"{campo} deve ser numero, recebido {valor!r}"
        if not minimo <= valor <= maximo:
            return f"{campo} = {valor} fora da faixa de {minimo} a {maximo}"
    if leitura["movimento"] not in (0, 1):
        return f"movimento deve ser 0 ou 1, recebido {leitura['movimento']}"
    return None


def erro_de_evento(evento):
    """Valida um evento inteiro do pipeline: identificação, instante e medidas."""
    if not isinstance(evento, dict):
        return "o evento deve ser um objeto JSON"
    try:
        UUID(evento["event_id"])
    except (KeyError, ValueError, TypeError, AttributeError):
        return "event_id ausente ou fora do formato UUID"
    if not isinstance(evento.get("device_id"), str) or not evento["device_id"].strip():
        return "device_id ausente"
    try:
        instante = datetime.fromisoformat(evento["timestamp"])
    except (KeyError, ValueError, TypeError):
        return "timestamp ausente ou fora do formato ISO 8601"
    if instante.tzinfo is None:
        return "timestamp sem fuso horario"
    return erro_de_medidas(evento, FAIXAS_EVENTO)
