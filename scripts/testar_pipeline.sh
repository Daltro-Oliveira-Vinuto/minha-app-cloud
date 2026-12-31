#!/usr/bin/env bash
# Sobe o pipeline inteiro com o banco local, publica 14 mensagens e confere o resultado.
# É o mesmo teste no Cloud Shell e no GitHub Actions.
set -euo pipefail
cd "$(dirname "$0")/.."
unset DATABASE_URL   # garante o banco local, nunca o da nuvem

roda() { echo; echo "\$ $*"; "$@"; }

roda docker compose down -v --remove-orphans
roda docker compose up -d --build --wait fila banco api consumidor
roda docker compose run --rm simulador

echo; echo "Esperando o consumidor esvaziar a fila..."
for _ in $(seq 60); do
  curl -sf http://localhost:8080/resumo | grep -q '"invalidos_isolados":1' && break
  sleep 1
done
# o contador de filas do RabbitMQ atualiza com alguns segundos de atraso
for _ in $(seq 30); do
  docker compose exec -T fila rabbitmqctl -q list_queues name messages | grep -Eq 'dlq[[:space:]]+1' && break
  sleep 1
done

roda docker compose logs --no-log-prefix consumidor
roda docker compose exec -T fila rabbitmqctl -q list_queues name messages
roda docker compose exec -T consumidor python3 ver_dlq.py
roda curl -sS http://localhost:8080/resumo
roda curl -sS http://localhost:8080/previsao

echo; echo "Conferência: 14 publicadas = 12 gravadas + 1 duplicada + 1 inválida"
curl -sf http://localhost:8080/resumo | python3 -c '
import json, sys
r = json.load(sys.stdin)
obtido = (r["eventos_processados"], r["duplicados_ignorados"], r["invalidos_isolados"])
print("obtido:", obtido)
sys.exit(obtido != (12, 1, 1))'
echo "PIPELINE OK"
