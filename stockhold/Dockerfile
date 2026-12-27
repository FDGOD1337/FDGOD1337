FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --no-create-home app
COPY stockhold ./stockhold
COPY sql ./sql
USER app
EXPOSE 8000
CMD ["sh", "-ec", "python -m stockhold.database && exec python -m uvicorn stockhold.api:from_env --factory --host 0.0.0.0 --port 8000 --workers 2 --no-proxy-headers"]
