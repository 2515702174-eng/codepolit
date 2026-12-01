# Full application image: preserve existing Playwright + axe webpage scanning.
FROM node:22-bookworm-slim AS axe
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts

FROM python:3.13.9-slim-bookworm
WORKDIR /app
COPY requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN python -m playwright install --with-deps chromium \
    && useradd --create-home --uid 10001 codepilot \
    && mkdir /data && chown codepilot:codepilot /data
COPY --from=axe /build/node_modules/axe-core /app/node_modules/axe-core
COPY backend/ /app/backend/
COPY frontend/ /app/frontend/
ENV CODEPILOT_DATA_DIR=/data
USER codepilot
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
