FROM ghcr.io/astral-sh/uv:python3.12-alpine

# pg_dump for `uv run backup`
RUN apk add --no-cache postgresql16-client

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic/ alembic/
COPY resources/ resources/
COPY app/ app/
RUN uv sync --frozen --no-dev

ENV UPLOAD_PATH=/data/uploads
VOLUME ["/data"]
EXPOSE 8000

CMD ["sh", "-c", "uv run alembic upgrade head && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
