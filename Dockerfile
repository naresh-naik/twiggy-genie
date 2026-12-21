FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m twiggy && chown twiggy /app
COPY --chown=twiggy . .
USER twiggy
EXPOSE 8000
CMD ["sh","-ec","export MCP_INTERNAL_URL=http://127.0.0.1:${PORT:-8000}/mcp; alembic upgrade head && python -m twiggy.seed && exec uvicorn twiggy.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
