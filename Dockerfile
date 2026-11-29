# Untested in the build sandbox (no registry access). Standard multi-stage build.
FROM node:22-slim AS web
WORKDIR /app/apps/web
COPY apps/web/package.json ./
RUN npm install --no-audit --no-fund
COPY apps/web ./
COPY packages /app/packages
RUN node build.mjs

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services ./services
COPY db ./db
COPY packages/i18n ./packages/i18n
COPY --from=web /app/apps/web/dist ./apps/web/dist
ENV PYTHONPATH=/app/services/engine:/app/services/ai:/app/services/api \
    DATABASE_PATH=/data/caelum.db APP_ENV=production COOKIE_SECURE=true
RUN useradd -r -u 10001 caelum && mkdir /data && chown caelum /data
USER caelum
EXPOSE 8080
CMD ["uvicorn", "caelum_api.app:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
