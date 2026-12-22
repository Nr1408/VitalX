FROM node:22-bookworm-slim AS dashboard
WORKDIR /web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright \
    VITALX_DATABASE_URL=sqlite:////data/vitalx.db \
    VITALX_WEB_DIR=/app/web \
    VITALX_SEED_DEMO=0
WORKDIR /app
COPY apps/api/requirements.txt apps/api/requirements-hevy-links.txt apps/api/requirements-cloud.txt ./
RUN pip install --no-cache-dir -r requirements-cloud.txt \
    && python -m playwright install --with-deps chromium --only-shell \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 vitalx \
    && mkdir -p /data \
    && chown vitalx:vitalx /data
COPY apps/api/app/ ./app/
COPY --from=dashboard /web/dist/ ./web/
USER vitalx
EXPOSE 7860
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
