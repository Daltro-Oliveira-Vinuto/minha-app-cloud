FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Dependências antes do código: mudar o app.py não invalida o cache do pip install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Usuário sem privilégios: uma falha na API não vira root dentro do contêiner
RUN useradd --create-home --uid 10001 appuser

COPY app.py .
USER appuser

EXPOSE 8080
CMD ["python3", "app.py"]
