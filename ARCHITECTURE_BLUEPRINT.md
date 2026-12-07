# Architecture Blueprint — for AI agents building a sibling web app

> **Audience:** AI coding agents asked to build a *new* web application that must look, feel and be
> structured like the **Time Sheet** app in this repository.
>
> **How to use this document:** treat every **MUST** as a hard rule, every **SHOULD** as the default
> unless the user says otherwise. Code templates below are canonical: copy their shape, rename the
> nouns. When this document and the reference code disagree, this document wins (section 9 lists
> known flaws in the reference code that must **not** be copied).

---

## 0. TL;DR

| Concern | Choice |
|---|---|
| Repo layout | Monorepo: `backend/`, `frontend/`, `docker-compose.yml`, `docs/` |
| Backend | Python ≥ 3.11, FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, `uv` |
| Backend architecture | **Modular monolith of bounded contexts**, each with **hexagonal / clean layers**: `api → application → domain ← infrastructure` |
| Use cases | One class per use case (`XxxCommand` / `XxxQuery`) with an async `execute()` |
| Persistence | Repository **ports** (ABC) in domain, SQLAlchemy **adapters** in infrastructure; ORM models ≠ domain models |
| Reporting | Separate read-side context with a **ReadModel** port doing aggregate SQL across other contexts' tables (light CQRS) |
| Auth | Pluggable `IdentityProvider` port (LDAP/AD in prod, in-memory mock in dev) + `TokenService` port (JWT HS256); JIT user provisioning; role-based `Depends` guards |
| DB | SQLite (`aiosqlite`) in dev, PostgreSQL (`asyncpg`) in Docker/prod; same code |
| API contract | OpenAPI from FastAPI, every route has an explicit `operation_id`; TS client **generated** with NSwag |
| Frontend | Angular 21, **standalone components only**, **signals** for state, functional guards/interceptors, lazy-loaded feature routes |
| UI kit | PrimeNG 21 (Aura theme) + PrimeFlex utility classes + PrimeIcons |
| Deploy | `docker compose`: `db` (postgres) + `backend` (uv, runs migrations on start) + `frontend` (nginx serving SPA and proxying `/api/`) |

---

## 1. Repository layout

```
<app-name>/
├── README.md                 # what it is, how to run (docker compose up --build), screenshots, stack
├── docker-compose.yml
├── docs/                     # screenshots + design docs (this file)
├── backend/
│   ├── Dockerfile
│   ├── .env.example          # every setting, with placeholder values — never real secrets
│   ├── pyproject.toml        # deps + [project.scripts] migrate / migrate-down / migrate-create
│   ├── uv.lock
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py            # async engine; imports EVERY *_orm.py module so metadata is complete
│   │   └── versions/
│   └── app/
│       ├── main.py           # FastAPI app, CORS, router registration, OpenAPI post-processing
│       ├── config.py         # pydantic-settings `Settings` singleton
│       ├── scripts.py        # alembic wrappers exposed as console scripts
│       ├── shared/           # cross-context kernel (DB session, ORM Base, shared value types)
│       └── <context>/        # one package per bounded context (see §2)
└── frontend/
    ├── Dockerfile            # node build stage → nginx stage
    ├── nginx.conf            # SPA fallback + /api/ reverse proxy to backend
    ├── apiClient.nswag       # NSwag config: openapi.json → src/app/core/api/api-client.ts
    ├── .prettierrc           # printWidth 100, singleQuote, angular parser for html
    └── src/
        ├── environments/     # environment.ts (apiUrl: 'http://localhost:8000'), environment.production.ts (apiUrl: '')
        ├── styles.scss       # @import primeflex; global font/background only
        └── app/
            ├── app.config.ts # all providers
            ├── app.routes.ts
            ├── core/         # api client, auth service, guards, interceptors, layout service
            ├── layout/       # AppShellComponent (top bar, nav, drawer, <router-outlet>)
            └── features/     # one folder per page/feature (see §5)
```

---

## 2. Backend: bounded contexts and layers

### 2.1 Contexts

Split the domain into **bounded contexts**, one Python package each, directly under `app/`.
Reference app contexts:

| Context | Role |
|---|---|
| `identity` | Employees, roles, login, tokens, auth dependencies (`get_current_employee`, `require_admin`) |
| `projects` | Reference data CRUD (admin-managed) |
| `task_types` | Reference data CRUD (admin-managed) |
| `timelog` | The core write model (an aggregate: `LoggedDay` with child `ActivityEntry` items) |
| `reporting` | Read-only aggregations across the other contexts |
| `shared` | DB engine/session, declarative `Base`, shared Pydantic types (e.g. `Color`) |

**Rule:** a new app MUST have an `identity` context shaped exactly like the reference (it is generic),
plus one context per business concept, plus a `reporting`-style read context if it needs dashboards.

### 2.2 Layer layout inside every context (MUST)

```
app/<context>/
├── __init__.py
├── api/
│   └── <context>_router.py          # FastAPI APIRouter — HTTP only
├── application/
│   ├── commands/<verb>_<noun>.py    # write use cases: CreateProjectCommand, SaveEntryCommand ...
│   ├── queries/get_<noun>s.py       # read use cases: GetProjectsQuery ...
│   └── dto/<context>_dto.py         # Pydantic request/response models (the API contract)
├── domain/
│   ├── models/<noun>.py             # @dataclass entities / value objects, enums — pure Python
│   ├── repositories/<noun>_repository.py   # ABC ports
│   └── services/<thing>.py          # ABC ports for external services (optional)
├── infrastructure/
│   ├── persistence/
│   │   ├── sqlalchemy_<noun>_orm.py         # ORM table classes (inherit shared Base)
│   │   └── sqlalchemy_<noun>_repository.py  # adapter implementing the port
│   └── <other adapters>/                    # e.g. auth/jwt_token_service.py, auth/ldap_..._provider.py
└── dependencies.py                  # FastAPI providers wiring ports → adapters (composition root)
```

Every directory has an empty `__init__.py`.

### 2.3 Dependency rule (MUST)

```
api ──► application ──► domain ◄── infrastructure
 │                                   ▲
 └──────────► dependencies.py ───────┘   (only place that names concrete adapters)
```

- `domain/` imports **nothing** from FastAPI, Pydantic, SQLAlchemy, or other layers. Only stdlib (`dataclasses`, `abc`, `enum`, `uuid`, `datetime`).
- `application/` imports domain models + ports and its own DTOs. It receives ports through its constructor; it never instantiates adapters.
- `infrastructure/` implements domain ports; it may import SQLAlchemy, ldap3, jose…
- `api/` imports application use cases, DTOs, ports (for type hints) and `dependencies.py` providers.
- Cross-context access: **only** `identity.dependencies` (`get_current_employee`, `require_admin`) and the `Employee` domain model are imported by other contexts' routers. The `reporting` read model is the sole exception allowed to import other contexts' **ORM** classes, because it is a read-side projection.

### 2.4 Domain layer

```python
# domain/models/project.py
from dataclasses import dataclass

@dataclass
class Project:
    name: str
    color: str | None = None
    id: int | None = None          # None until persisted
```

- Entities are plain `@dataclass`es; read-side/report objects and query parameters are `@dataclass(frozen=True)`.
- Enums are `StrEnum` (e.g. `class Role(StrEnum): ARTIST = "artist"; ADMIN = "admin"`).
- Derived values are `@property` on the entity (e.g. `LoggedDay.total_hours = sum(a.hours ...)`).
- Invariants that belong to a value object go in `__post_init__` (e.g. `ReportQuery` rejects `end_date < start_date`).
- IDs: `uuid.UUID` (default `uuid.uuid4`) for users/identity; autoincrement `int` for business rows.

```python
# domain/repositories/project_repository.py
from abc import ABC, abstractmethod
from app.projects.domain.models.project import Project

class ProjectRepository(ABC):
    @abstractmethod
    async def get_all_projects(self) -> list[Project]:
        """Return all projects."""

    @abstractmethod
    async def find_project_by_id(self, project_id: int) -> Project | None:
        """Return a single project by id."""

    @abstractmethod
    async def save_project(self, project: Project) -> Project:
        """Insert or update a project. Returns the saved entity."""

    @abstractmethod
    async def delete_project(self, project_id: int) -> None:
        """Delete a project by id."""
```

- Repository methods are `async`, take/return **domain models** (never ORM rows, never DTOs).
- Naming: `find_*` returns `X | None`, `get_all_*`/`find_all` returns `list[X]`, `save` is an upsert returning the saved entity, `delete` returns `None`.
- External services are also ports in `domain/services/` (e.g. `IdentityProvider.authenticate(email, password) -> IdpUserInfo | None`, `TokenService.create_access_token / decode_token`).

### 2.5 Application layer

One class per use case, dependencies injected via `__init__`, single `async def execute(...)`.

```python
# application/commands/update_project.py
class UpdateProjectCommand:
    def __init__(self, repo: ProjectRepository):
        self._repo = repo

    async def execute(self, project_id: int, body: ProjectRequest) -> ProjectResponse | None:
        existing = await self._repo.find_project_by_id(project_id)
        if existing is None:
            return None                       # router turns None into 404
        existing.name = body.name
        existing.color = body.color.root if body.color else None
        saved = await self._repo.save_project(existing)
        return ProjectResponse(id=saved.id, name=saved.name, color=saved.color)
```

- Suffix `Command` for writes, `Query` for reads. File name = snake_case of the use case.
- Commands/queries map domain → response DTO (a private module-level `_to_response(entity)` helper is fine when reused).
- "Not found" is signalled by returning `None` / `False`; the **router** decides the HTTP status. Do not raise `HTTPException` in the application layer.
- Business orchestration lives here (e.g. `AuthenticateCommand`: verify via IdP → find or JIT-create local `Employee` → reject inactive → issue token).

### 2.6 DTOs (`application/dto/`)

```python
from pydantic import BaseModel, Field
from app.shared.types import OptionalColor

class ProjectRequest(BaseModel):          # inbound
    name: str = Field(min_length=1, max_length=255)
    color: OptionalColor = None

class ProjectResponse(BaseModel):         # outbound
    id: int
    name: str
    color: OptionalColor
```

- Suffix `Request` for bodies, `Response` for outputs; group with `# ── Inbound ──` / `# ── Outbound ──` comment banners when a file has both.
- Field names are **snake_case** (they become the TS client property names verbatim).
- Validation lives here via `Field(...)` constraints (`gt=0`, `min_length`, regex patterns).
- Reusable constrained types go in `app/shared/types.py` as `RootModel` subclasses (e.g. `Color`), so they appear as **named schemas** in OpenAPI.

### 2.7 Infrastructure layer

ORM classes — SQLAlchemy 2 typed declarative style, suffix `ORM`, table names plural snake_case, prefixed with the context when not obvious (`timelog_logged_days`, `timelog_activity_entries`):

```python
class ProjectORM(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    color: Mapped[str | None] = mapped_column(String(32), nullable=True)
```

- Aggregates with children: `relationship(..., cascade="all, delete-orphan", lazy="selectin")` so async loading works without lazy-load errors.

Repository adapters:

```python
class SqlAlchemyProjectRepository(ProjectRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def find_project_by_id(self, project_id: int) -> Project | None:
        result = await self._session.execute(select(ProjectORM).where(ProjectORM.id == project_id))
        row = result.scalar_one_or_none()
        return self._to_domain(row) if row else None

    async def save_project(self, project: Project) -> Project:
        ...
        self._session.add(orm)
        await self._session.flush()     # send SQL, get generated ids — NEVER commit here
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: ProjectORM) -> Project:
        return Project(id=orm.id, name=orm.name, color=orm.color)
```

- Class name `SqlAlchemy<Noun>Repository`; ORM↔domain conversion in `@staticmethod _to_domain`.
- Repositories **flush, never commit**. The transaction is owned by the request (see §2.8).
- Aggregate upsert pattern (from `SqlAlchemyTimelogRepository.save`): look up by natural key (e.g. `employee_id + date`), update the parent, **delete and re-insert** children, flush, `refresh(orm, ["children"])`.

Other adapters follow the same naming: `JwtTokenService(TokenService)`, `ActiveDirectoryIdentityProvider(IdentityProvider)`, `MockIdentityProvider(IdentityProvider)`.

### 2.8 Unit of work / session

```python
# app/shared/persistence/sqlalchemy_database.py
engine = create_async_engine(settings.database_url, echo=False)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# app/shared/dependencies.py
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        async with session.begin():      # one transaction per HTTP request
            yield session                # commit on success, rollback on exception
```

FastAPI caches dependencies per request, so every repository in one request shares this session/transaction.

### 2.9 Composition root: `<context>/dependencies.py`

```python
async def get_project_repo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ProjectRepository:                   # return type is the PORT
    return SqlAlchemyProjectRepository(session)
```

- Stateless/singleton adapters (token service, identity provider) are module-level instances returned by `get_xxx()` functions.
- Adapter **selection by configuration** happens here at import time (reference: if AD settings are present use `ActiveDirectoryIdentityProvider`, else log a warning and use `MockIdentityProvider`).
- `identity/dependencies.py` also defines the auth guards:

```python
bearer_scheme = HTTPBearer()

async def get_current_employee(credentials=Depends(bearer_scheme), repo=..., token_service=...) -> Employee:
    # decode token → 401 if invalid → load employee by UUID subject → 401 if missing/inactive

async def require_admin(current_employee: Annotated[Employee, Depends(get_current_employee)]) -> Employee:
    # 403 if role != Role.ADMIN
```

### 2.10 API layer (routers)

```python
router = APIRouter()

@router.put("/projects/{project_id}", response_model=ProjectResponse, operation_id="update_project")
async def update_project(
    project_id: int,
    body: ProjectRequest,
    _: Annotated[Employee, Depends(require_admin)],
    repo: Annotated[ProjectRepository, Depends(get_project_repo)],
):
    result = await UpdateProjectCommand(repo).execute(project_id, body)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return result
```

Rules (MUST):
- Every route declares `response_model` (or `status_code=204` for no-content) **and** a unique snake_case `operation_id` — it becomes the generated TS method name.
- Use `Annotated[Type, Depends(provider)]` for every injected dependency.
- **Every** route declares an auth dependency: `Depends(get_current_employee)` for any logged-in user, `Depends(require_admin)` for admin-only. Unused auth params are named `_`.
- User-scoped data is always filtered by `current_employee.id` taken from the token — never from the request body/query.
- Handlers are thin: build the use case with injected ports, call `execute`, translate `None`/`False` into 404, return the DTO.
- Status codes: `201` for create (`POST`), `204` for delete/patch-without-body, `401` bad/missing token, `403` wrong role, `404` not found.
- File downloads: `StreamingResponse` with `media_type` and `Content-Disposition`, and a `responses={200: {"content": {"text/csv": {}}}}` entry so the OpenAPI doc (and generated client) know it's a blob.
- Date-range query params: `start_date: Annotated[date, Query()]`.

### 2.11 `main.py`

```python
app = FastAPI(title="<App> API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

app.include_router(auth_router,     prefix="/api/v1/auth",      tags=["Auth"])
app.include_router(employee_router, prefix="/api/v1/employees", tags=["Employees"])
app.include_router(projects_router, prefix="/api/v1",           tags=["Projects"])
...
app.openapi = custom_openapi
```

- All routes under `/api/v1/...`. **One tag per router** — NSwag generates one `<Tag>Client` class per tag (`MultipleClientsFromFirstTagAndOperationId`), e.g. tag `"Projects"` → `ProjectsClient`. Prefer single-word or PascalCase tags (a tag `"Task Types"` produced the awkward `Task_TypesClient`).
- Keep the `custom_openapi()` post-processor that rewrites `anyOf: [{$ref}, {type: null}]` into `{$ref, nullable: true}`; without it NSwag emits duplicate types (`Color2`, `Color3`…) for optional named schemas.

### 2.12 Read side / reporting context

When the app needs dashboards or exports, add a context shaped like `reporting/`:

```
reporting/
├── api/reporting_router.py
├── application/{queries,dto}/
├── domain/
│   ├── report_query.py            # frozen dataclass of filter params, validates itself
│   ├── <x>_report.py              # frozen dataclasses describing the report result
│   └── reporting_read_model.py    # ABC port: async get_<x>_report(query) -> XReport
├── infrastructure/persistence/sqlalchemy_reporting_read_model.py
└── dependencies.py
```

- The read model does aggregation **in SQL** (subqueries + `group_by` + `coalesce`), joining ORM classes from other contexts. Comment each subquery step (`# Step 1: ...`).
- Avoid double counting: aggregate parent-level values (e.g. daily overtime) in their own subquery, never after joining to children.
- Dialect-specific SQL is isolated with SQLAlchemy `@compiles` custom `FunctionElement`s (reference: `week_start_monday` compiled separately for `sqlite` and `postgresql`) so the same code runs on dev SQLite and prod Postgres.
- Routers map domain report objects → response DTOs explicitly.

### 2.13 Config, migrations, tooling

- `config.py`: a single `Settings(BaseSettings)` with typed defaults suitable for **local dev** (SQLite URL, dev secret), `model_config = {"env_file": ".env"}`, a validator that **warns** when the dev secret is used; exported as `settings = Settings()`. List-typed settings (CORS origins) are passed as JSON strings via env.
- Alembic: async `env.py` that sets `sqlalchemy.url` from `settings.database_url` and imports every ORM module. Add a migration for **every** schema change; give new boolean/non-null columns a `server_default`. Prefer readable sequential revision ids (`0001_…`, `0002_…`).
- Console scripts in `pyproject.toml`: `migrate`, `migrate-down`, `migrate-create` (autogenerate) wrapping `alembic.command`.
- Dependency management with `uv` (`uv sync`, `uv run ...`); dev extras: `pytest`, `pytest-asyncio`, `httpx`, `aiosqlite`, `ruff`.
- Dev run: `uv run uvicorn app.main:app --reload` with SQLite; no external services needed (mock IdP).

### 2.14 Identity pattern (reuse as-is)

1. `POST /api/v1/auth/login {email, password}` → `IdentityProvider.authenticate` (LDAP bind in prod; bcrypt-checked in-memory users in dev).
2. Find local `Employee` by `idp_sub` (stable IdP id, e.g. AD `objectGUID`); if absent, **JIT-provision** it (first user ever becomes `admin`, others get the default role).
3. Inactive users are refused.
4. Return `{access_token, token_type: "bearer"}`; JWT claims: `sub` = local employee UUID, `role`, `exp`.
5. `GET /api/v1/auth/me` returns the current employee; admin endpoints under `/api/v1/employees` list users and change roles.

---

## 3. API contract & client generation

1. Backend running locally exposes `http://localhost:8000/openapi.json`.
2. `frontend/apiClient.nswag` (template `Angular`, `rxJsVersion 7`, `dateTimeType Date`, `typeStyle Class`, `generateDtoTypes true`, `markOptionalProperties true`, `injectionTokenType InjectionToken`, `baseUrlTokenName API_BASE_URL`, output `src/app/core/api/api-client.ts`).
3. `npm run generate-api` regenerates the client. **Never hand-edit `api-client.ts`.** Regenerate after every backend contract change and commit both together.
4. Generated artefacts used by the app: `<Tag>Client` injectable classes (one method per `operation_id`, returning `Observable<T>`), DTO classes (`new ProjectRequest({ ... })`), and the `API_BASE_URL` token.

---

## 4. Frontend: global setup

### 4.1 Conventions (MUST)

- **Standalone components only** — no NgModules of our own. Each component lists its `imports` (CommonModule/FormsModule + the PrimeNG modules it uses).
- **Signals** for all component and service state: `signal`, `computed`, `effect`, and `input()` for new inputs. Do not use `BehaviorSubject` stores.
- **`inject()`** for DI, not constructor parameters.
- New template control flow only: `@if`, `@for (...; track ...)`, `@else`.
- Functional guards (`CanActivateFn`) and interceptors (`HttpInterceptorFn`).
- Separate files for `.ts`, `.html`, and (optional) `.scss`. Component selector prefix `app-`. File naming `kebab-name.component.ts`, `kebab-name.service.ts`, `kebab-name.guard.ts`, `kebab-name.models.ts`.
- Prettier: `printWidth: 100`, `singleQuote: true`.

### 4.2 `app.config.ts`

```ts
export const appConfig: ApplicationConfig = {
  providers: [
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideRouter(routes),
    provideHttpClient(withInterceptors([authInterceptor])),
    providePrimeNG({ theme: { preset: Aura } }),
    AuthClient, EmployeesClient, ProjectsClient, /* every generated client */
    { provide: API_BASE_URL, useValue: environment.apiUrl },
    provideAppInitializer(initAuth),   // restore session before first route
  ],
};

function initAuth() {
  const authService = inject(AuthService);
  if (!authService.getToken()) return of(null);
  return authService.loadCurrentUser().pipe(
    catchError(() => { localStorage.removeItem('access_token'); return of(null); }),
  );
}
```

- `environment.ts`: `apiUrl: 'http://localhost:8000'` (dev, CORS). `environment.production.ts`: `apiUrl: ''` (same origin, nginx proxies `/api/`).

### 4.3 Routing (`app.routes.ts`)

```ts
export const routes: Routes = [
  {
    path: '',
    component: AppShellComponent,          // layout wraps every page
    children: [
      { path: '', redirectTo: 'timelog', pathMatch: 'full' },
      { path: 'login', component: LoginComponent, canActivate: [guestGuard] },
      { path: 'admin', canActivate: [authGuard, adminGuard],
        loadComponent: () => import('./features/admin/admin.component').then(m => m.AdminComponent) },
      { path: 'timelog', canActivate: [authGuard],
        loadComponent: () => import('./features/timelog/timelog.component').then(m => m.TimelogComponent) },
    ],
  },
];
```

- Feature pages are **lazy** via `loadComponent`; login is eager.
- Guards: `authGuard` (token present & not expired, else `/login`), `adminGuard` (role check, else redirect to role's default route), `guestGuard` (already logged in → default route). Guards return `UrlTree`s, never call `navigate`.

### 4.4 `core/`

| File | Responsibility |
|---|---|
| `core/api/api-client.ts` | Generated. Do not edit. |
| `core/auth/auth.service.ts` | `providedIn: 'root'`. `currentUser = signal<EmployeeResponse \| null>`; `login()` stores token in `localStorage['access_token']` then loads `/me`; `logout()` clears + navigates to `/login`; `isAuthenticated()` decodes JWT `exp`; `hasRole(role)`; `getDefaultRoute()` per role. |
| `core/interceptors/auth.interceptor.ts` | Adds `Authorization: Bearer <token>`; on `401` calls `authService.logout()` and rethrows. |
| `core/guards/*.guard.ts` | See §4.3. |
| `core/layout.service.ts` | `isMobile` / `isTablet` signals from CDK `BreakpointObserver` (add `@angular/cdk` explicitly to `package.json`). |

### 4.5 `layout/AppShellComponent`

Top bar (brand title, nav links on desktop, user `p-menu` popup with Logout), hamburger + `p-drawer` on mobile/tablet, `<main><router-outlet /></main>`. Nav items are a `computed<MenuItem[]>` that adds admin-only entries when `authService.hasRole('admin')`. Uses BEM-ish SCSS classes (`topbar__nav-link--active`).

---

## 5. Frontend: features

### 5.1 Folder shape

```
features/<feature>/
├── <feature>.component.ts|.html     # the routed "page" (container)
├── services/<feature>.service.ts    # feature state + API orchestration (signals)   [if stateful]
├── models/<feature>.models.ts       # UI-side interfaces (camelCase) distinct from API DTOs
└── components/<part>/<part>.component.ts|.html|.scss   # presentational children
```

Smaller features may put the service at the feature root (`reporting/reporting.service.ts`).

### 5.2 Container / presentational split

- **Page component** (container): injects the feature service, triggers loads in `ngOnInit`, passes signals down as inputs, handles child outputs, owns transient UI flags (`saving = signal(false)`).
- **Presentational children**: receive data through inputs (`input()` / `@Input({ required: true })`), emit through outputs, hold only local form state in signals. Small read-only widgets may `inject()` the feature service directly to read its computed signals (e.g. `WeekSummaryComponent`).

### 5.3 Feature service pattern (stateful features)

```ts
@Injectable({ providedIn: 'root' })
export class TimelogService {
  private readonly timelogClient = inject(TimelogClient);

  private loggedDays = signal<LoggedDay[]>([]);            // private source of truth
  readonly loading = signal(false);
  readonly currentWeek = signal<Date>(this.getStartOfWeek(new Date()));

  readonly weekDays   = computed(() => this.getWeekDays(this.currentWeek(), this.loggedDays()));
  readonly weekTotal  = computed(() => /* derived */);

  constructor() {
    effect(() => {                                          // refetch when a key signal changes
      const weekStart = this.currentWeek();
      this.loading.set(true);
      this.timelogClient.get_entries(weekStart).subscribe(entries => {
        this.loggedDays.set(entries.map(e => this.mapResponse(e)));
        this.loading.set(false);
      });
    });
  }

  saveEntry(entry: TimeEntry): Observable<LoggedDay> {     // returns Observable; caller subscribes
    return this.timelogClient.save_entry(new SaveEntryRequest({ ... })).pipe(
      map(r => this.mapResponse(r)),
      tap(day => this.loggedDays.update(days => /* immutable replace-or-prepend */)),
    );
  }

  private mapResponse(r: LoggedDayResponse): LoggedDay { /* snake_case DTO → camelCase UI model */ }
}
```

- API DTOs (snake_case, generated) are mapped to UI models (camelCase interfaces in `models/`) at the service boundary for anything non-trivial. Simple reference-data screens may use DTOs directly.
- Update signals immutably (`update(arr => [...])`).
- Combine parallel calls with `forkJoin` and shape a view model in `map` (reference: `ReportingService.getReportData`).
- Date-only params: normalise to `YYYY-MM-DDT00:00:00.000Z` before passing to the client to avoid timezone drift.

### 5.4 Admin CRUD card pattern (reference data)

One `<noun>s-card` component per entity, placed in `features/admin/components/`, rendered stacked in `AdminComponent` (which provides `ConfirmationService` + `MessageService` and hosts `<p-toast position="top-center" />` and `<p-confirmDialog />`).

Each card:
- `items = signal<XResponse[]>([])`, `dialogVisible = signal(false)`, `editing = signal<XResponse | null>(null)`, `form = signal({ ...fields })`.
- `load()` → client `get_xs()`; `openNew()` / `openEdit(x)` reset the form and show the dialog; `save()` chooses `create_x` vs `update_x(editing.id, body)`, toasts, closes, reloads; `confirmDelete(x)` uses `confirmationService.confirm` with danger accept button, then `delete_x`, toast, reload.
- `updateForm(field, value)` does `form.update(f => ({ ...f, [field]: value }))`; template binds `[ngModel]="form().name" (ngModelChange)="updateForm('name', $event)"`.
- Template: `p-card header="…"` → right-aligned "New X" `p-button` (icon `pi pi-plus`, `size="small"`) → `p-table stripedRows` with `header`/`body`/`emptymessage` templates and text icon buttons (`pi pi-pencil`, `pi pi-trash` severity danger) → `p-dialog [modal]="true"` with Cancel/Save footer (Save disabled while invalid).
- Errors: `toast('error', 'Failed to …')` via a private helper; success messages `'X created' / 'X updated' / 'X deleted'`, `life: 3000`.

### 5.5 Forms

- Login uses **Reactive Forms** (`FormBuilder`, `Validators`, `markAllAsTouched` on invalid submit, `errorMessage` signal showing `err.error?.detail ?? 'fallback'`).
- Other forms use `FormsModule` + signal-held state (one-way `[ngModel]` + `(ngModelChange)` handlers).

### 5.6 UI conventions

- Page header block: `<div class="flex align-items-center justify-content-between mb-4"><h1 class="text-3xl font-bold m-0">Title</h1></div>`; page root `<div class="flex flex-column gap-4">`.
- Section separators in templates and TS: `<!-- ── SECTION NAME ───── -->` / `// ── Section ──`.
- Layout only through **PrimeFlex** utility classes; component SCSS only for things utilities can't express.
- Loading: `p-progressSpinner` centered in a flex container, driven by a `loading` signal with `@if / @else`.
- Charts: PrimeNG `p-chart` (Chart.js) with data built in `computed()` signals; colour from entity `color` with an HSL fallback `hsl(${(i * 47) % 360}, 65%, 55%)`.
- Icons: PrimeIcons (`pi pi-*`). Theme: Aura. Global font Inter, body background `var(--p-gray-50)`.

---

## 6. Deployment

`docker-compose.yml` — three services:

```yaml
services:
  db:        # postgres:16-alpine, named volume, pg_isready healthcheck
  backend:   # build ./backend; env: DATABASE_URL=postgresql+asyncpg://..., SECRET_KEY, IdP settings,
             # ALLOWED_ORIGINS='["http://localhost:80","http://frontend"]'; depends_on db (service_healthy)
  frontend:  # build ./frontend; ports 80:80; depends_on backend
volumes:
  pgdata:
```

- `backend/Dockerfile`: `FROM ghcr.io/astral-sh/uv:python3.12-alpine`, copy `pyproject.toml uv.lock` first, `uv sync --frozen --no-dev`, copy `alembic/ alembic.ini app/`, `CMD sh -c "uv run alembic upgrade head && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000"`.
- `frontend/Dockerfile`: `node:22-alpine` build (`npm ci`, `npm run build -- --configuration production`) → `nginx:alpine` serving `dist/<name>/browser`.
- `nginx.conf`: `location /api/ { proxy_pass http://backend:8000/api/; ...forwarded headers }` and `location / { try_files $uri $uri/ /index.html; }`.
- Secrets: in a new app, reference them from an untracked `.env` file (`env_file:` or `${VAR}` interpolation). **Do not hard-code real credentials in `docker-compose.yml`.**

---

## 7. Recipe: adding a new CRUD entity end-to-end

Example noun: `client` (plural `clients`).

**Backend**
1. `app/clients/domain/models/client.py` — `@dataclass Client`.
2. `app/clients/domain/repositories/client_repository.py` — ABC port.
3. `app/clients/infrastructure/persistence/sqlalchemy_client_orm.py` — `ClientORM(Base)`.
4. `app/clients/infrastructure/persistence/sqlalchemy_client_repository.py` — adapter with `_to_domain`.
5. `app/clients/application/dto/clients_dto.py` — `ClientRequest`, `ClientResponse`.
6. `app/clients/application/queries/get_clients.py`, `commands/{create,update,delete}_client.py`.
7. `app/clients/dependencies.py` — `get_client_repo`.
8. `app/clients/api/clients_router.py` — 4 routes, `operation_id`s `get_clients/create_client/update_client/delete_client`, auth deps.
9. `app/main.py` — `include_router(clients_router, prefix="/api/v1", tags=["Clients"])`.
10. `alembic/env.py` — import the new ORM module; then `uv run migrate-create "clients table"`, review the file, `uv run migrate`.

**Frontend**
11. Start backend, `npm run generate-api` → `ClientsClient`, `ClientRequest`, `ClientResponse` appear.
12. Register `ClientsClient` in `app.config.ts` providers.
13. `features/admin/components/clients-card/` following §5.4; add `<app-clients-card />` to `admin.component.html` (or create a new lazy route + nav item if it's a page).

**Verify**: `docker compose up --build`, log in, exercise create/edit/delete, check 401/403 behaviour for a non-admin.

---

## 8. Definition of done checklist

- [ ] Domain layer has zero framework imports.
- [ ] Every router endpoint has `operation_id`, `response_model`/`status_code`, and an auth dependency.
- [ ] Repositories flush but never commit; session-per-request via `get_db_session`.
- [ ] New ORM module imported in `alembic/env.py`; migration created and applied; non-null new columns have `server_default`.
- [ ] `api-client.ts` regenerated, not hand-edited; new clients registered in `app.config.ts`.
- [ ] Components are standalone, use signals + `inject()`, `@if/@for` control flow; feature routes lazy-loaded and guarded.
- [ ] No secrets in tracked files; `.env.example` updated with placeholders for any new setting.
- [ ] No `print()` debugging left in code; use `logging.getLogger(__name__)`.
- [ ] Tests added under `backend/tests/` (pytest + pytest-asyncio + httpx `AsyncClient`, SQLite in-memory, mock IdP) for each use case and router.

---

## 9. Known flaws in the reference app — do NOT replicate

| Flaw in reference | Do this instead |
|---|---|
| `reporting_router.py` endpoints have **no auth dependency** | Add `Depends(require_admin)` to every reporting/export route. |
| `docker-compose.yml` contains real `SECRET_KEY` and LDAP bind password | Load from an untracked `.env`; commit only `.env.example`. |
| `ChangeEmployeeRoleCommand` raises `HTTPException` from the application layer | Return `None`/raise a domain exception; map to HTTP in the router. |
| `delete_entry` route calls the repository directly (no use case) | Wrap in a `DeleteXCommand` like the other contexts. |
| `print(">>", saved)` in `UpdateProjectCommand` | Use `logging`. |
| `CreateProjectCommand` does `body.color.root` although `color` is optional | Guard: `body.color.root if body.color else None`. |
| `ProjectHoursSummary.project_color: str` while the column is nullable | Keep domain types aligned with nullability (`str \| None`). |
| `timelog_logged_days` has no unique constraint on `(employee_id, date)` although `save` treats it as the natural key | Declare the `UniqueConstraint` in ORM + migration. |
| `ReportQuery` raises `ValueError` → surfaces as 500 | Catch in router (or validate in DTO) and return 422/400. |
| Mixed revision ids (`0001…0003` then an autogenerated hash) | Keep one scheme (sequential ids preferred). |
| Hard-coded business constants in the frontend (`DEFAULT_HOURS = 8`, `expectedHours = 40`) | Serve them from a backend settings endpoint or `environment`. |
| Mix of `@Input/@Output` decorators and `input()` | Use `input()`, `input.required()`, `output()`, `model()` in new code. |
| Tag `"Task Types"` → generated `Task_TypesClient` | Use single-word/PascalCase tags (`"TaskTypes"`). |
| `@angular/cdk` used but not declared in `package.json` | Declare it explicitly. |
| No automated tests (pytest dev deps are declared but there is no test suite) | Ship tests (see §8). |
| "First user to log in becomes admin" (flagged FIXME) | Acceptable for internal tools; otherwise seed the admin via config/CLI. |
