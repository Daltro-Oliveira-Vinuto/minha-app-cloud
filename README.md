# minha-app-cloud (6993)

API REST em Flask, feita no Google Cloud Shell para o Módulo 4 do EmpreendAIoT.

| Rota | O que faz |
|---|---|
| `GET /health` | diz se o processo está de pé |
| `PUT /itens/<id>` | cria ou substitui um item; sem `nome`, responde 400 |

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python3 app.py
curl -v http://localhost:8080/health
```
