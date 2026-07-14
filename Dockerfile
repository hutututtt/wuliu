FROM node:22-slim AS frontend-builder

WORKDIR /src

COPY admin-vue/package.json admin-vue/package-lock.json /src/admin-vue/
RUN cd /src/admin-vue && npm ci

COPY admin-vue /src/admin-vue
RUN cd /src/admin-vue && npm run build


FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV APP_ENV=production

WORKDIR /app

COPY pyproject.toml README.md /app/
COPY app /app/app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates gcc g++ make libstdc++6 \
    && pip install --no-cache-dir -U pip \
    && pip install --no-cache-dir . \
    && apt-get purge -y --auto-remove gcc g++ make \
    && rm -rf /var/lib/apt/lists/*

COPY alembic.ini /app/alembic.ini
COPY migrations /app/migrations
COPY static /app/static
COPY --from=frontend-builder /src/static/admin-vue /app/static/admin-vue

RUN mkdir -p /app/data/runtime /app/uploads

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
