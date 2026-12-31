from fastapi.routing import APIRoute, RouteContext, iter_route_contexts

from app.identity import dependencies as identity
from app.identity.domain.models.permission import ROLE_PERMISSIONS, Permission
from app.identity.domain.models.role import Role
from app.main import app
from app.maintenance.dependencies import require_superuser_download_link

PUBLIC = "public"

# The permission each route needs. A new route, or a changed guard, fails the test below until it is written
# here: that makes every change of access a deliberate one.
EXPECTED_ACCESS = {
    # No account needed.
    PUBLIC: {
        "login",
        "get_google_authorize_url",
        "login_with_code",
        "google_mock_consent",
        "get_unsubscribe",
        "unsubscribe",
        "get_moodboard_image",  # shown by <img>; its address cannot be guessed
        "get_public_media",  # shown in emails; its address cannot be guessed
        "get_public_survey",
        "lookup_survey_order",
        "load_survey_answers",
        "save_survey_answers",
        "get_health",
        "get_public_logo",
        "get_join_preview",
    },
    # Followed by the browser itself: authenticated by its signed link token.
    "require_superuser_download_link": {
        "download_backup",
    },
    # Any account, even in no organization.
    "get_current_user": {
        "get_me",
        "update_me",
        "join_organization",
        "get_my_todo_counts",
    },
    Permission.SUBMIT_EXPENSES: {
        "submit_expense_proof",
        "get_my_expense_proofs",
    },
    Permission.ACCESS_OWN_EXPENSES: {
        "update_expense_proof",
        "mark_expense_proof_deleted",
        "restore_expense_proof",
        "get_expense_proof_page",
        "get_expense_proof_file",
        "get_expense_report_pdf",
    },
    Permission.REVIEW_EXPENSES: {
        "get_expense_proofs",
        "review_expense_proof",
        "generate_expense_report",
        "send_expense_report_email",
        "get_expense_reports",
    },
    Permission.MANAGE_INCOMES: {
        "submit_income_proof",
        "get_income_proofs",
        "update_income_proof",
        "mark_income_proof_deleted",
        "restore_income_proof",
        "get_income_proof_page",
        "get_income_proof_file",
    },
    Permission.READ_BUDGETS: {
        "get_department_budgets",
        "get_seasons",
        "get_edition_balances",
        "get_edition_budget",
    },
    Permission.READ_BUDGET_DETAILS: {
        "export_edition_budget_csv",
        "get_budget_items",
        "get_general_income_items",
    },
    Permission.ASSIGN_CHIEFS: {
        "save_department_budget",
    },
    Permission.READ_EVENTS: {
        "get_events",
        "get_editions",
        "get_edition",
        "get_departments",
        "get_expense_types",
        "get_income_types",
        "get_proof_states",
        "get_teams",
        "get_user_names",
        "get_ticketed_events",
        "get_option_sales",
        "get_planning",
        "get_my_missions",
        "get_volunteers",
        "get_tasks",
        "get_my_tasks",
        "get_event_templates",
        "get_moodboard",
        # Then only for the departments one leads, unless one manages the planning: see test_planning.py.
        "create_mission",
        "create_mission_series",
        "add_template_items",
        "update_mission",
        "delete_mission",
        "assign_volunteer",
        "set_assignment_note",
        "unassign_volunteer",
        "create_task",
        "update_task",
        "delete_task",
        "set_task_assignee",
        "set_task_done",  # also whoever is in charge of it
    },
    Permission.CREATE_EVENTS: {
        "create_event",
        "update_event",
        "create_edition",
    },
    Permission.MANAGE_EDITIONS: {
        "update_edition",
        "set_edition_helloasso_slugs",
        "mark_edition_deleted",
        "restore_edition",
    },
    Permission.MANAGE_PLANNING: {
        "create_volunteer",
        "update_volunteer",
        "create_event_template",
        "update_event_template",
        "delete_event_template",
    },
    Permission.READ_SALES: {
        "get_ticket_sales",
    },
    Permission.WRITE_CONTENT: {
        "preview_mail_content",
        "get_edition_content",
        "save_edition_content",
        "get_content_fields",
        "get_media_files",
        "upload_media_file",
        "delete_media_file",
    },
    Permission.MANAGE_MOODBOARD: {
        "add_moodboard_image",
        "add_moodboard_rectangle",
        "add_moodboard_text",
        "save_moodboard_color",
        "save_moodboard_text",
        "move_moodboard_items",
        "mark_moodboard_items_deleted",
        "restore_moodboard_items",
    },
    Permission.READ_ATTENDEES: {
        "get_attendees",
    },
    Permission.EXPORT_ATTENDEES: {
        "export_attendees_csv",
    },
    Permission.MANAGE_TEAMS: {
        "update_attendee",
        "update_attendees",
        "assign_random_teams",
        "create_team",
        "update_team",
        "delete_team",
    },
    Permission.READ_SURVEYS: {
        "get_surveys",
        "get_survey",
    },
    Permission.MANAGE_SURVEYS: {
        "create_survey",
        "update_survey",
        "mark_survey_deleted",
        "restore_survey",
    },
    Permission.MANAGE_SURVEY_ANSWERS: {
        "set_survey_lock",
        "get_survey_answers",
        "export_survey_answers_csv",
        "get_survey_missing_answers",
        "export_survey_missing_answers_csv",
    },
    Permission.MANAGE_INVITEES: {
        "get_invitees",
        "import_invitees",
        "invite_holders",
        "join_waitlist",
        "leave_waitlist",
        "mark_offered",
        "set_declined",
        "set_group",
        "delete_invitees",
        "delete_edition_invitees",
        "update_invitee",
        "link_invitee",
        "set_invitee_not_holders",
        "delete_invitee",
    },
    Permission.MANAGE_MAILING: {
        "get_mail_templates",
        "get_mail_template",
        "create_mail_template",
        "update_mail_template",
        "delete_mail_template",
        "preview_mail_template",
        "get_mail_variables",
        "get_mail_style",
        "save_mail_style",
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
    },
    Permission.READ_USERS: {
        "get_users",
    },
    Permission.MANAGE_USERS: {
        "update_user",
        "send_test_email",
    },
    Permission.MANAGE_CONFIGURATION: {
        "create_department",
        "update_department",
        "create_expense_type",
        "update_expense_type",
        "create_income_type",
        "update_income_type",
        "create_proof_state",
        "update_proof_state",
        "save_content_fields",
    },
    Permission.MANAGE_ORGANIZATION: {
        "get_join_link",
        "replace_join_link",
        "get_service_accounts",
        "save_service_accounts",
        "get_branding",
        "save_organization_color",
        "save_organization_logo",
        "remove_organization_logo",
    },
    # The whole server, and no organization's data.
    "require_superuser": {
        "get_organizations",
        "create_organization",
        "update_organization",
        "delete_organization",
        "get_organization_members",
        "appoint_organization_admin",
        "create_sandbox",
        "reset_sandbox",
        "import_legacy_backup",
        "create_backup_link",
    },
}

# The roles that have each permission.
EXPECTED_ROLES = {
    Permission.SUBMIT_EXPENSES: {Role.STAFF, Role.ADMIN},
    Permission.ACCESS_OWN_EXPENSES: {Role.STAFF, Role.ACCOUNTANT, Role.ADMIN},
    Permission.REVIEW_EXPENSES: {Role.ACCOUNTANT, Role.ADMIN},
    Permission.MANAGE_INCOMES: {Role.ACCOUNTANT, Role.ADMIN},
    Permission.READ_BUDGETS: {Role.STAFF, Role.ORGANIZER, Role.ACCOUNTANT, Role.ADMIN},
    Permission.READ_BUDGET_DETAILS: {Role.ACCOUNTANT, Role.ADMIN},
    Permission.ALLOCATE_BUDGETS: {Role.ACCOUNTANT, Role.ADMIN},
    Permission.ASSIGN_CHIEFS: {Role.ORGANIZER, Role.ACCOUNTANT, Role.ADMIN},
    Permission.READ_EVENTS: {Role.STAFF, Role.ORGANIZER, Role.COMMUNICATION, Role.ACCOUNTANT, Role.ADMIN},
    Permission.CREATE_EVENTS: {Role.ADMIN},
    Permission.MANAGE_EDITIONS: {Role.ORGANIZER, Role.ACCOUNTANT, Role.ADMIN},
    Permission.MANAGE_PLANNING: {Role.ORGANIZER, Role.ACCOUNTANT, Role.ADMIN},
    Permission.READ_SALES: {Role.ACCOUNTANT, Role.ADMIN},
    Permission.WRITE_CONTENT: {Role.ORGANIZER, Role.COMMUNICATION, Role.ACCOUNTANT, Role.ADMIN},
    Permission.MANAGE_MOODBOARD: {Role.ORGANIZER, Role.COMMUNICATION, Role.ACCOUNTANT, Role.ADMIN},
    Permission.READ_ATTENDEES: {Role.ORGANIZER, Role.COMMUNICATION, Role.ACCOUNTANT, Role.ADMIN},
    Permission.EXPORT_ATTENDEES: {Role.ACCOUNTANT, Role.ADMIN},
    Permission.MANAGE_TEAMS: {Role.ORGANIZER, Role.COMMUNICATION, Role.ACCOUNTANT, Role.ADMIN},
    Permission.READ_SURVEYS: {Role.ORGANIZER, Role.ACCOUNTANT, Role.ADMIN},
    Permission.MANAGE_SURVEYS: {Role.ORGANIZER, Role.ACCOUNTANT, Role.ADMIN},
    Permission.MANAGE_SURVEY_ANSWERS: {Role.ORGANIZER, Role.ACCOUNTANT, Role.ADMIN},
    Permission.MANAGE_INVITEES: {Role.COMMUNICATION, Role.ADMIN},
    Permission.MANAGE_MAILING: {Role.COMMUNICATION, Role.ADMIN},
    Permission.READ_USERS: {Role.ORGANIZER, Role.ACCOUNTANT, Role.ADMIN},
    Permission.MANAGE_USERS: {Role.ADMIN},
    Permission.MANAGE_CONFIGURATION: {Role.ADMIN},
    Permission.MANAGE_ORGANIZATION: {Role.ADMIN},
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
    guards = [call.permission for call in calls if hasattr(call, "permission")]
    if require_superuser_download_link in calls:
        guards.append("require_superuser_download_link")
    if identity.require_superuser in calls:
        guards.append("require_superuser")
    if guards:
        return " + ".join(sorted(guards))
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


def test_every_permission_belongs_to_the_expected_roles():
    assert set(ROLE_PERMISSIONS) == set(Role)
    actual = {p: {role for role in Role if p in ROLE_PERMISSIONS[role]} for p in Permission}
    assert actual == EXPECTED_ROLES


def test_generated_types_only_accept_the_fields_they_declare():
    schemas = app.openapi()["components"]["schemas"]
    assert not [
        name for name, item in schemas.items() if "properties" in item and "additionalProperties" not in item
    ]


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
