FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.7 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY horizon ./horizon
COPY scripts/container-entrypoint.sh ./scripts/container-entrypoint.sh
RUN useradd --create-home demo && mkdir runtime && chown demo:demo runtime
USER demo
ENV PATH="/app/.venv/bin:$PATH" HORIZON_BACKEND=replay HORIZON_RETRIEVAL=lexical
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
ENTRYPOINT ["sh", "scripts/container-entrypoint.sh"]
