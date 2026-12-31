import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.config import settings
from app.content.api.content_router import content_router
from app.departments.api.departments_router import department_budgets_router, departments_router
from app.erasure.api.erasure_router import router as erasure_router
from app.events.api.events_router import editions_router, events_router
from app.finance.api.expense_proofs_router import router as expense_proofs_router
from app.finance.api.expense_reports_router import router as expense_reports_router
from app.finance.api.income_proofs_router import router as income_proofs_router
from app.finance.api.reference_data_router import (
    expense_types_router,
    income_types_router,
    proof_states_router,
)
from app.identity.api.auth_router import router as auth_router
from app.identity.api.users_router import router as users_router
from app.legacy_import.api.legacy_import_router import router as legacy_import_router
from app.mailing.api.mailing_router import campaigns_router as mail_campaigns_router
from app.mailing.api.mailing_router import public_unsubscribe_router
from app.mailing.api.mailing_router import templates_router as mail_templates_router
from app.mailing.dependencies import build_delivery_worker
from app.maintenance.api.maintenance_router import router as maintenance_router
from app.media.api.media_router import media_router, public_media_router
from app.moodboard.api.live_router import live_moodboard_router
from app.moodboard.api.moodboard_router import moodboard_router, public_moodboard_router
from app.organizations.api.organizations_router import (
    join_router,
    organization_router,
    organizations_router,
    public_logos_router,
)
from app.planning.api.event_templates_router import event_templates_router
from app.planning.api.planning_router import planning_router
from app.planning.api.tasks_router import tasks_router
from app.reporting.api.reporting_router import router as reporting_router
from app.sandbox.api.sandboxes_router import router as sandboxes_router
from app.shared.http_errors import add_error_handlers
from app.surveys.api.surveys_router import public_surveys_router, surveys_router
from app.ticketing.api.ticketing_router import (
    attendees_router,
    invitees_router,
    teams_router,
    ticketing_router,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Each worker process sends queued campaign emails in the background (see `DeliveryWorker`)."""
    worker = build_delivery_worker() if settings.mailing_worker_enabled else None
    if worker:
        worker.start()
    yield
    if worker:
        await worker.stop()


app = FastAPI(
    lifespan=_lifespan,
    title="Quel Talent ! API",
    version="1.0.0",
    docs_url="/api/docs" if settings.expose_docs else None,
    # Under /api like every route: behind the reverse proxy, only /api/* reaches this container.
    openapi_url="/api/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

# ── Routers (one tag each → one generated <Tag>Client) ─────────
app.include_router(auth_router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(users_router, prefix="/api/v1", tags=["Users"])
app.include_router(organizations_router, prefix="/api/v1", tags=["Organizations"])
app.include_router(erasure_router, prefix="/api/v1", tags=["Organizations"])
app.include_router(sandboxes_router, prefix="/api/v1", tags=["Sandboxes"])
app.include_router(organization_router, prefix="/api/v1", tags=["Organization"])
app.include_router(join_router, prefix="/api/v1", tags=["Join"])
app.include_router(public_logos_router, prefix="/api/v1", tags=["PublicLogos"])
app.include_router(events_router, prefix="/api/v1", tags=["Events"])
app.include_router(editions_router, prefix="/api/v1", tags=["Editions"])
app.include_router(departments_router, prefix="/api/v1", tags=["Departments"])
app.include_router(department_budgets_router, prefix="/api/v1", tags=["DepartmentBudgets"])
app.include_router(expense_types_router, prefix="/api/v1", tags=["ExpenseTypes"])
app.include_router(income_types_router, prefix="/api/v1", tags=["IncomeTypes"])
app.include_router(proof_states_router, prefix="/api/v1", tags=["ProofStates"])
app.include_router(expense_proofs_router, prefix="/api/v1", tags=["ExpenseProofs"])
app.include_router(income_proofs_router, prefix="/api/v1", tags=["IncomeProofs"])
app.include_router(expense_reports_router, prefix="/api/v1", tags=["ExpenseReports"])
app.include_router(attendees_router, prefix="/api/v1", tags=["Attendees"])
app.include_router(teams_router, prefix="/api/v1", tags=["Teams"])
app.include_router(ticketing_router, prefix="/api/v1", tags=["Ticketing"])
app.include_router(invitees_router, prefix="/api/v1", tags=["Invitees"])
app.include_router(surveys_router, prefix="/api/v1", tags=["Surveys"])
app.include_router(public_surveys_router, prefix="/api/v1", tags=["PublicSurveys"])
app.include_router(reporting_router, prefix="/api/v1", tags=["Reporting"])
app.include_router(planning_router, prefix="/api/v1", tags=["Planning"])
app.include_router(tasks_router, prefix="/api/v1", tags=["Tasks"])
app.include_router(event_templates_router, prefix="/api/v1/event-templates", tags=["EventTemplates"])
app.include_router(legacy_import_router, prefix="/api/v1", tags=["LegacyImport"])
app.include_router(maintenance_router, prefix="/api/v1", tags=["Maintenance"])
app.include_router(mail_templates_router, prefix="/api/v1", tags=["MailTemplates"])
app.include_router(mail_campaigns_router, prefix="/api/v1", tags=["MailCampaigns"])
app.include_router(public_unsubscribe_router, prefix="/api/v1", tags=["PublicUnsubscribe"])
app.include_router(content_router, prefix="/api/v1", tags=["Content"])
app.include_router(media_router, prefix="/api/v1", tags=["Media"])
app.include_router(public_media_router, prefix="/api/v1", tags=["PublicMedia"])
app.include_router(moodboard_router, prefix="/api/v1", tags=["Moodboard"])
app.include_router(live_moodboard_router, prefix="/api/v1")
app.include_router(public_moodboard_router, prefix="/api/v1", tags=["PublicMoodboard"])


add_error_handlers(app)


@app.get("/api/v1/health", operation_id="get_health", tags=["Health"], response_model=dict[str, str])
async def get_health() -> dict[str, str]:
    """Liveness probe (deliberately public)."""
    return {"status": "ok"}


# ── OpenAPI post-processing ───────────────────────────────────
def _rewrite_nullable_refs(node: Any) -> None:
    """`anyOf: [X, {type: null}]` → `{...X, nullable: true}` (X a `$ref`, a primitive or an array) so
    NSwag emits one type per schema instead of duplicates (`Color2`) or wrappers (`Event_id`)."""
    if isinstance(node, dict):
        any_of = node.get("anyOf")
        if isinstance(any_of, list) and len(any_of) == 2 and {"type": "null"} in any_of:
            other = next(item for item in any_of if item != {"type": "null"})
            if isinstance(other, dict):
                del node["anyOf"]
                node.update({key: value for key, value in other.items() if key not in node})
                node["nullable"] = True
        for value in node.values():
            _rewrite_nullable_refs(value)
    elif isinstance(node, list):
        for item in node:
            _rewrite_nullable_refs(item)


def _close_objects(schema: dict[str, Any]) -> None:
    """Without this, NSwag lets every generated type accept any property (`[key: string]: any`), and
    TypeScript no longer sees a field that is misspelt or gone."""
    for component in schema.get("components", {}).get("schemas", {}).values():
        if "properties" in component:
            component.setdefault("additionalProperties", False)


def _inline_multipart_bodies(schema: dict[str, Any]) -> None:
    """NSwag only declares `FileParameter` when the multipart body schema is inline (not a `$ref`)."""
    components = schema.get("components", {}).get("schemas", {})
    for operations in schema.get("paths", {}).values():
        for operation in operations.values():
            content = operation.get("requestBody", {}).get("content", {}).get("multipart/form-data")
            if content and "$ref" in content.get("schema", {}):
                name = content["schema"]["$ref"].rsplit("/", 1)[-1]
                content["schema"] = components.pop(name)


def custom_openapi() -> dict[str, Any]:
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    _rewrite_nullable_refs(schema)
    # After the rewrite the document only uses 3.0 constructs (`nullable`); declaring 3.0.3 makes NSwag
    # emit `FileParameter` for multipart uploads.
    schema["openapi"] = "3.0.3"
    _inline_multipart_bodies(schema)
    _close_objects(schema)
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi
