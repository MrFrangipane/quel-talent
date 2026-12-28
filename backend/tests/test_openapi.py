from fastapi.routing import APIRoute, RouteContext, iter_route_contexts

from app.identity import dependencies as identity
from app.main import app
from app.maintenance.dependencies import require_admin_download_link

PUBLIC = "public"

# Compared by identity: every guard made by `require_roles` has the same `__name__`.
_GUARDS = {
    identity.require_staff: "require_staff",
    identity.require_accountant: "require_accountant",
    identity.require_admin: "require_admin",
    identity.require_staff_or_accountant: "require_staff_or_accountant",
    require_admin_download_link: "require_admin_download_link",
}

# Who may call each route (admins pass every role check). A new route, or a changed guard, fails the
# test below until it is written here: that makes every change of access a deliberate one.
EXPECTED_ACCESS = {
    # No account needed.
    PUBLIC: {
        "login",
        "get_google_authorize_url",
        "login_with_code",
        "google_mock_consent",
        "get_unsubscribe",
        "unsubscribe",
        "get_public_media",  # shown in emails; its address cannot be guessed
        "get_public_survey",
        "lookup_survey_order",
        "load_survey_answers",
        "save_survey_answers",
        "get_health",
    },
    # Followed by the browser itself: authenticated by its signed link token.
    "require_admin_download_link": {
        "download_backup",
    },
    # Any account, even without a role.
    "get_current_user": {
        "get_me",
        "update_me",
    },
    "require_staff": {
        "submit_expense_proof",
        "get_my_expense_proofs",
    },
    "require_staff_or_accountant": {
        "get_edition_content",
        "save_edition_content",
        "get_content_fields",
        "get_departments",
        "get_department_budgets",
        "save_department_budget",
        "get_events",
        "get_occurrences",
        "get_occurrence",
        "update_expense_proof",
        "mark_expense_proof_deleted",
        "restore_expense_proof",
        "get_expense_proof_page",
        "get_expense_proof_file",
        "get_expense_report_pdf",
        "get_expense_types",
        "get_income_types",
        "get_proof_states",
        "get_users",
        "preview_mail_content",
        "get_media_files",
        "upload_media_file",
        "delete_media_file",
        "get_seasons",
        "get_occurrence_balances",
        "get_occurrence_budget",
        "get_surveys",
        "create_survey",
        "get_survey",
        "update_survey",
        "mark_survey_deleted",
        "restore_survey",
        "get_attendees",
        "update_attendee",
        "update_attendees",
        "assign_random_teams",
        "get_teams",
        "create_team",
        "update_team",
        "delete_team",
        "get_helloasso_events",
        "get_option_sales",
    },
    "require_accountant": {
        "update_occurrence",
        "set_occurrence_helloasso_slugs",
        "mark_occurrence_deleted",
        "restore_occurrence",
        "get_expense_proofs",
        "review_expense_proof",
        "generate_expense_report",
        "send_expense_report_email",
        "get_expense_reports",
        "submit_income_proof",
        "get_income_proofs",
        "update_income_proof",
        "mark_income_proof_deleted",
        "restore_income_proof",
        "get_income_proof_page",
        "get_income_proof_file",
        "export_occurrence_budget_csv",
        "get_budget_items",
        "get_general_income_items",
        "set_survey_lock",
        "get_survey_answers",
        "export_survey_answers_csv",
        "get_survey_missing_answers",
        "export_survey_missing_answers_csv",
        "export_attendees_csv",
        "get_ticket_sales",
    },
    "require_admin": {
        "save_content_fields",
        "create_department",
        "update_department",
        "create_event",
        "update_event",
        "create_occurrence",
        "create_expense_type",
        "update_expense_type",
        "create_income_type",
        "update_income_type",
        "create_proof_state",
        "update_proof_state",
        "update_user",
        "send_test_email",
        "import_legacy_backup",
        "get_mail_templates",
        "get_mail_template",
        "create_mail_template",
        "update_mail_template",
        "delete_mail_template",
        "preview_mail_template",
        "get_mail_variables",
        "get_mail_recipients_summary",
        "get_mail_sender",
        "send_test_mail",
        "create_mail_campaign",
        "get_mail_campaigns",
        "get_mail_campaign",
        "get_mail_delivery",
        "retry_mail_campaign",
        "cancel_mail_campaign",
        "get_mail_follow_up_summary",
        "create_mail_follow_up",
        "get_mail_series",
        "get_mail_contacts",
        "get_mail_suppressions",
        "add_mail_suppression",
        "remove_mail_suppression",
        "create_backup_link",
        "get_invitees",
        "import_invitees",
        "invite_holders",
        "join_waitlist",
        "leave_waitlist",
        "mark_offered",
        "set_declined",
        "set_group",
        "delete_invitees",
        "delete_occurrence_invitees",
        "update_invitee",
        "link_invitee",
        "set_invitee_not_holders",
        "delete_invitee",
    },
}


def _api_routes() -> list[RouteContext]:
    """Every API route, including those of the included routers (`app.routes` does not list them)."""
    return [
        context for context in iter_route_contexts(app.routes) if isinstance(context.original_route, APIRoute)
    ]


def _dependency_calls(dependant) -> set:
    calls = set()
    for dependency in dependant.dependencies:
        calls.add(dependency.call)
        calls |= _dependency_calls(dependency)
    return calls


def _access(route: RouteContext) -> str:
    calls = _dependency_calls(route.dependant)
    guards = sorted(name for guard, name in _GUARDS.items() if guard in calls)
    if guards:
        return " + ".join(guards)
    return "get_current_user" if identity.get_current_user in calls else PUBLIC


def test_every_route_has_an_operation_id_and_a_response():
    routes = _api_routes()
    for route in routes:
        assert route.operation_id, route.path
        assert (
            route.response_model is not None or route.status_code == 204 or route.response_class is not None
        ), route.path
    operation_ids = [route.operation_id for route in routes]
    assert len(operation_ids) == len(set(operation_ids))


def test_every_route_has_the_expected_access():
    expected = {
        operation: access for access, operations in EXPECTED_ACCESS.items() for operation in operations
    }
    assert len(expected) == sum(len(operations) for operations in EXPECTED_ACCESS.values()), "Listed twice"
    assert {route.operation_id: _access(route) for route in _api_routes()} == expected


def test_openapi_has_no_nullable_anyof_refs(client=None):
    schema = app.openapi()
    text = str(schema)
    assert "'anyOf': [{'$ref'" not in text
    assert {tag for path in schema["paths"].values() for op in path.values() for tag in op["tags"]} >= {
        "Auth",
        "ExpenseProofs",
        "PublicSurveys",
        "Reporting",
    }
