# Sala A1: do sensor à previsão (6993)

Projeto final do Módulo 4 (Computação em Nuvem) do EmpreendAIoT. Um simulador faz o papel dos
sensores da sala A1, uma fila recebe as leituras, um consumidor grava cada uma uma única vez e uma
API publica o resumo e a previsão de ocupação para daqui a 30 minutos, com o modelo treinado no
Módulo 3. Os dados são sintéticos.

![Arquitetura](docs/arquitetura.png)

## Rotas

| Rota | Resposta |
|---|---|
| `GET /health` | 200 se o processo está de pé (não consulta o banco) |
| `GET /resumo` | 200 com contagens, médias e alertas do que o pipeline gravou |
| `GET /previsao` | 200 com a previsão a partir da última hora gravada; 404 sem leituras; 409 com histórico incompleto |
| `POST /prever` | 200 com a previsão para 12 leituras enviadas no corpo; 400 com o motivo se algo estiver errado |
| `PUT /itens/<id>` | 200; 400 sem `nome` |
| `GET /itens/<id>` | 200 ou 404 |

Qualquer rota que dependa do banco responde 503 se ele estiver fora do ar.

## Rodar tudo

```bash
./scripts/testar_pipeline.sh   # sobe a pilha, publica 14 mensagens e confere 12 + 1 + 1
./scripts/testar_queda.sh      # derruba o banco no meio e mostra que nada se perde
docker compose down -v
```

Testes de unidade: `pip install -r requirements.txt pytest && pytest -v`

## Arquivos

| Arquivo | Papel |
|---|---|
| `simulador_iot.py` | publica 12 leituras, 1 repetida e 1 inválida |
| `fila.py` | declara a fila `telemetria` e a DLQ `telemetria.dlq` |
| `consumidor.py` | valida, grava e só então confirma (ACK) |
| `validacao.py` | faixas físicas dos sensores, usadas pela API e pelo consumidor |
| `banco.py` | tabelas e consultas; `event_id` é a chave primária |
| `previsao.py` | features e modelo do Módulo 3 |
| `app.py` | API REST |
| `render.yaml` | publicação no Render |

## Publicação

O Render constrói a imagem deste Dockerfile e só publica commits que passaram no GitHub Actions. O
banco é um PostgreSQL gerenciado no Neon. O endereço dele entra pela variável `DATABASE_URL`,
digitada no painel: não há senha neste repositório.
