# Image du backend. Construite depuis la racine du dépôt (voir docker-compose.yml) :
# migrate.py et seed.py lisent schema.sql, seed.sql et data/demo/ à la racine.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app/backend

COPY backend/requirements.lock ./
RUN pip install -r requirements.lock

COPY schema.sql seed.sql /app/
COPY data/demo /app/data/demo
COPY backend/ ./

# Les fichiers modifiés sous Windows peuvent avoir des fins de ligne CRLF.
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["./docker-entrypoint.sh"]
