# FastAPI image. Listens on :8000 and runs as uid 10001, which owns the uploads folder on the server.
FROM ghcr.io/astral-sh/uv:python3.12-alpine

# pg_dump for the backup download and `backup`. Its major version must be >= the server's
# (postgres:18 on the VPS): pg_dump refuses to dump a newer server.
RUN apk add --no-cache postgresql18-client

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic/ alembic/
COPY resources/ resources/
COPY app/ app/
RUN uv sync --frozen --no-dev

# The venv's commands (alembic, uvicorn, backup, send-mailing...) run directly, without `uv run`,
# which would try to write to the venv and uv's cache as the unprivileged user.
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    UPLOAD_PATH=/app/uploads

# /app/uploads is replaced by the host folder (VPS) or a named volume (local compose).
RUN adduser -D -H -u 10001 -s /sbin/nologin app \
 && mkdir -p /app/uploads && chown app:app /app/uploads
USER 10001

EXPOSE 8000

# Workers come from WEB_CONCURRENCY (read by uvicorn). Migrations run once, before the workers start.
# --proxy-headers: trust X-Forwarded-* from the reverse proxy (the only thing that reaches this port).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
