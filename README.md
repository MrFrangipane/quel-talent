# Quel Talent !

Management app for organizations, each with its own people and data: expense and income proofs, expense reports (PDF + email),
event budgets, HelloAsso ticket sales, attendee teams, public questionnaires and email campaigns to attendees.

| Part | Stack |
|---|---|
| `backend/` | FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, uv, Python 3.12. Hexagonal bounded contexts. |
| `frontend/` | Angular 21 (standalone, signals), PrimeNG 21 (Aura, pink preset), PrimeFlex, NSwag-generated client. |
| `docker-compose.yml` | PostgreSQL 18 + backend + nginx-served frontend. |

| Read | To |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | Find your way in the code, add a feature |
| [`frontend/help/`](frontend/help/README.md) | Write the help of the app (*Aide*, at `/help/`), take its screenshots |
| [`docs/ui-guidelines.md`](docs/ui-guidelines.md) | Keep pages, dialogs and messages consistent |
| [`docs/deploy.md`](docs/deploy.md) | Install on a server, update, release |
| [`docs/restore.md`](docs/restore.md) | Back up, restore, import the legacy app's data |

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
| `admin@quel-talent.local` | Log in first: the first user to log in becomes superuser. |
| `tresorier@`, `organisateur@`, `communication@`, `membre@` and `nouveau@quel-talent.local` | Nothing until they open an organization's link and one of its admins gives them a role. |

A new database has no organization: create one in *Gérer les organisations*, open its link to join it, then appoint yourself
admin there (see [Add an organization](docs/deploy.md#add-an-organization)).

Without a HelloAsso account (*Configuration → Organization*), ticketing uses demo events `demo-week-end` and `demo-soiree` (orders 1001–1005).
Associate one of them with an edition in *Gérer un évènement → HelloAsso*. Without SMTP settings, emails
are written to the backend log.

Email campaigns (*Mailing*, for the communication role) are sent through the Brevo account of the organization. Without
one they are only written to the backend log, and the *Mailing* pages say so. With one, the attendees really receive them.

A new organization has no event or department: create them in *Configuration* before submitting an expense.

## Run locally (Docker, all-in-one)

```bash
cp .env.example .env      # fill in POSTGRES_PASSWORD, SECRET_KEY and ENCRYPTION_KEY, and Auth0 or ALLOW_MOCK_LOGIN=true
docker compose up --build -d
```

The app is on <http://localhost>; nginx proxies `/api/` to the backend. `ALLOW_MOCK_LOGIN=true` accepts the mock
accounts above, which are public: never use it on a server. Never commit `.env` files.

## Tests and checks

```bash
cd backend && uv run pytest && uv run ruff check app tests alembic && uv run ruff format --check app tests alembic
cd frontend && npm run lint && npm test && npm run build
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
| `uv run delete-attendees <edition_id>` | Forget staff flags, team assignments and the invite list of an edition. |
| `uv run make-superuser <email>` | Let someone who already logged in manage the organizations and the backups. |

## Production

See [`docs/deploy.md`](docs/deploy.md) to install the app on a server or release a version.

## License

[GNU AGPL v3.0](LICENSE). If you run a modified version for others, you must offer them its source code.
