"""API REST do Lab 1: um processo Flask com verificação de saúde e um recurso (itens)."""
from flask import Flask, jsonify, request

ALUNO_ID = "aluno-6993"

app = Flask(__name__)
app.json.ensure_ascii = False
app.json.sort_keys = False

# Só para o laboratório: some quando o processo reinicia. Na etapa final os itens
# vão para o banco, porque um serviço stateless não pode guardar dado na memória.
ITENS = {}


@app.get("/health")
def health():
    return jsonify({"status": "ok", "aluno_id": ALUNO_ID}), 200


@app.put("/itens/<item_id>")
def upsert_item(item_id):
    dados = request.get_json(silent=True)
    # isinstance: um JSON como "nome" ou ["nome"] passaria no teste do "in" e quebraria depois
    if not isinstance(dados, dict) or "nome" not in dados:
        return jsonify({"erro": "campo 'nome' obrigatorio"}), 400
    ITENS[item_id] = {"id": item_id, "nome": dados["nome"]}
    return jsonify(ITENS[item_id]), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
