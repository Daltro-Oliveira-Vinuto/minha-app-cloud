# Uma imagem só, com três papéis: API (padrão), consumidor e simulador. O Compose troca o comando.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Dependências antes do código: mudar um .py não invalida o cache do pip install.
# Todas têm pacote pronto (wheel), então não há compilação que justifique multi-stage.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Usuário sem privilégios: uma falha na API não vira root dentro do contêiner
RUN useradd --create-home --uid 10001 appuser

# O modelo muda menos que o código, por isso vem antes
COPY modelo/ modelo/
COPY dados/ dados/
COPY *.py ./
USER appuser

EXPOSE 8080
# exec: o gunicorn vira o processo 1 e recebe o sinal de parada da plataforma.
# 1 processo com 4 threads: cada processo a mais carregaria outra cópia do modelo na memória.
# PORT vem do Render; fora dele vale 8080.
CMD ["sh", "-c", "exec gunicorn app:app --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 60 --access-logfile -"]
