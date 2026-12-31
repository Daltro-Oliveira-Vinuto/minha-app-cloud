#!/usr/bin/env bash
# Prova que o ACK só sai depois de gravar: derruba o banco, publica 14 mensagens, religa e confere.
# Use depois do testar_pipeline.sh, com os contêineres de pé.
set -euo pipefail
cd "$(dirname "$0")/.."
unset DATABASE_URL

roda() { echo; echo "\$ $*"; "$@"; }

roda docker compose exec -T api python3 banco.py --zerar
roda docker compose stop banco
roda docker compose run --rm --no-deps simulador
sleep 8
echo; echo "Com o banco parado:"
roda curl -sS -w 'HTTP %{http_code}\n' http://localhost:8080/health
roda curl -sS -w 'HTTP %{http_code}\n' http://localhost:8080/resumo
roda docker inspect -f 'reinicios do consumidor sem o banco: {{.RestartCount}}' consumidor-6993
roda docker compose start banco
echo; echo "Banco de volta. Esperando o consumidor processar o que ficou na fila..."
for _ in $(seq 120); do
  curl -s http://localhost:8080/resumo | grep -q '"invalidos_isolados":1' && break
  sleep 1
done
roda curl -sS http://localhost:8080/resumo
curl -sf http://localhost:8080/resumo | grep -q '"eventos_processados":12,"duplicados_ignorados":1,"invalidos_isolados":1'
echo; echo "NENHUMA MENSAGEM PERDIDA"
