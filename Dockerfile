FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 NINA_DADOS=/app/dados
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8501
# padrão: teste no navegador (recria o exemplo da Dona Maria e abre a Nina com cara de Telegram)
CMD ["sh", "-c", "python -m nina.seed && streamlit run app.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true"]
