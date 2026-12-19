FROM node:22-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --fetch-retries=5 --no-audit
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim@sha256:61e01f72680f86a5279ad510818ab7b2ee9f049822589d4e34e33e044360356c
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never
ENV PATH="/app/.venv/bin:$PATH"
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN --mount=type=cache,target=/root/.cache/pip pip install --retries 5 uv==0.11.32
COPY pyproject.toml uv.lock requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/uv UV_HTTP_RETRIES=5 uv sync --locked --no-dev --no-install-project
COPY app/ app/
COPY data/knowledge/ data/knowledge/
COPY --from=web /web/dist/ frontend/dist/
RUN useradd --create-home jobpilot && mkdir -p /app/log /app/data/private && chown jobpilot:jobpilot /app/log /app/data/private
USER jobpilot
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
