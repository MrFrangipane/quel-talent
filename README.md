# Quel Talent !

Management app for the association: expense and income proofs, expense reports (PDF + email),
event budgets, HelloAsso ticket sales, attendee teams and public questionnaires.

This is the rewrite of `legacy/` following `ARCHITECTURE_BLUEPRINT.md`:

| Part | Stack |
|---|---|
| `backend/` | FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, uv, Python 3.12. Hexagonal bounded contexts. |
| `frontend/` | Angular 21 (standalone, signals), PrimeNG 21 (Aura, pink preset), PrimeFlex, NSwag-generated client. |
| `docker-compose.yml` | PostgreSQL 16 + backend + nginx-served frontend. |

What changed compared with the legacy app is listed in [`docs/migration-notes.md`](docs/migration-notes.md).

## Run locally (development)

Requirements: [uv](https://docs.astral.sh/uv/), Node.js ≥ 22.12 (Angular 21), optionally the ASP.NET Core 10 runtime
for regenerating the API client.

```bash
# Backend — http://localhost:8000 (Swagger UI on /api/docs)
cd backend
cp .env.example .env          # every external service is optional in development
uv sync
uv run migrate                # SQLite by default
uv run uvicorn app.main:app --reload

# Frontend — http://localhost:4200
cd frontend
npm install
npm start
```

Without Auth0 settings the backend uses a mock login. Every mock account has the password `quel-talent`:

| Email | Notes |
|---|---|
| `admin@quel-talent.local` | Log in first: the first user to log in gets every role. |
| `tresorier@quel-talent.local`, `membre@quel-talent.local`, `nouveau@quel-talent.local` | No role until an admin grants one (Configuration → Utilisateurs). |

Without HelloAsso settings, ticketing uses demo events `demo-week-end` and `demo-soiree` (orders 1001–1005).
Associate one of them with an occurrence in *Gérer un évènement → HelloAsso*. Without SMTP settings, emails
are written to the backend log.

## Tests and checks

```bash
cd backend && uv run pytest && uv run ruff check app tests alembic && uv run ruff format --check app tests alembic
cd frontend && npm run build
```

GitHub runs them before every release, plus the migrations on PostgreSQL (`.github/workflows/checks.yml`).
To run them on a branch: *Actions → Checks → Run workflow*.

## API client

`frontend/src/app/core/api/api-client.ts` is generated: do not edit it. After a backend change:

```bash
cd backend && uv run export-openapi ../frontend/openapi.json
cd ../frontend && npm run generate-api
```

## Backend commands (`cd backend`)

| Command | Purpose |
|---|---|
| `uv run migrate` / `uv run migrate-down` | Apply / roll back one Alembic migration. |
| `uv run migrate-create "message"` | Autogenerate the next sequential migration (`000N_…`); review it before applying. |
| `uv run backup out.zip` | Zip a database dump (pg_dump or the SQLite file) and the uploads folder. |
| `uv run delete-attendees <occurrence_id>` | Forget staff flags and team assignments of an occurrence. |
| `uv run send-mailing <template> --from-email … --from-name … --recipients-csv …` | Brevo mailing. Dry run by default; add `--send` to actually send. |

## Production

The app is deployed to the VPS managed by `MrFrangipane/infra-frangitron-vps`. Every pushed version tag
(`git tag v1.2.0 && git push origin v1.2.0`) runs the checks above and, only if they pass, builds `ghcr.io/mrfrangipane/quel-talent-{api,web}` (`.github/workflows/build-images.yml`) and asks
that repo to deploy them (needs the `INFRA_DISPATCH_TOKEN` secret). There, Caddy routes `/api/*` to
the backend, the web image only serves the app (`frontend/nginx.conf`), and settings and secrets
come from that repo's `vars.yml` and vault, not from a `.env` here.

## Docker (local, all-in-one)

```bash
cp .env.example .env      # fill in POSTGRES_PASSWORD, SECRET_KEY, Auth0, HelloAsso, SMTP…
docker compose up --build -d
```

The backend refuses to start on PostgreSQL with the placeholder `SECRET_KEY` (generate one with
`openssl rand -hex 32`) or without Auth0. To try the app without Auth0, set `ALLOW_MOCK_LOGIN=true`:
the mock accounts above are public, so never do it on a server.

The frontend is served on port 80; nginx proxies `/api/` to the backend (`frontend/nginx.local.conf`,
mounted over the image's config). The backend runs `alembic upgrade head` on start, as uid 10001.
Uploaded proofs are stored in the `uploads` volume. Never commit `.env` files.

To move from the legacy app, import its backup zip in *Configuration → Maintenance* (see
[`docs/migration-notes.md`](docs/migration-notes.md#data)). It replaces the events, proofs and surveys.
