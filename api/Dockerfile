FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Build context is the repo root (docker build -f api/Dockerfile .)
COPY api/ /app
WORKDIR /app

# All deps ship manylinux wheels (asyncpg, psycopg[binary], argon2-cffi): no compiler needed.
RUN pip install --no-cache-dir . \
 && chmod +x entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["./entrypoint.sh"]
