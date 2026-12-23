# FastAPI image. Listens on :8000 and runs as uid 10001, which owns the uploads folder on the server.
# Debian (glibc), not Alpine: pymupdf and its onnxruntime dependency publish no musl wheels.
FROM ghcr.io/astral-sh/uv:python3.12-trixie-slim

# pg_dump for the backup download and `backup`. Its major version must be >= the server's
# (postgres:18 in docker-compose.yml): pg_dump refuses to dump a newer server. Debian only ships 17, so the
# client comes from the PostgreSQL project's apt repository.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && install -d /usr/share/postgresql-common/pgdg \
 && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc \
 && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt $(. /etc/os-release && echo "$VERSION_CODENAME")-pgdg main" \
      > /etc/apt/sources.list.d/pgdg.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client-18 \
 && apt-get purge -y --auto-remove curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic/ alembic/
COPY resources/ resources/
COPY app/ app/
RUN uv sync --frozen --no-dev

# Release tag (v1.2.0) passed by the CI, to check which build runs (`docker exec … env`).
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION

# The venv's commands (alembic, uvicorn, backup, send-mailing...) run directly, without `uv run`,
# which would try to write to the venv and uv's cache as the unprivileged user.
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    UPLOAD_PATH=/app/uploads

# /app/uploads is replaced by a mounted host folder or a named volume (docker compose).
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app \
 && mkdir -p /app/uploads && chown app:app /app/uploads
USER 10001

EXPOSE 8000

# Workers come from WEB_CONCURRENCY (read by uvicorn). Migrations run once, before the workers start.
# --proxy-headers: trust X-Forwarded-* from the reverse proxy (the only thing that reaches this port).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
