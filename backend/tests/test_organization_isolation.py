"""Two organizations, each with one of everything: no route lets the admin of one reach the data of the other.

Every route is listed below. A new route fails `test_every_route_is_covered` until it is: that makes every
way to someone's data a checked one."""

import re
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import select

from app.identity.infrastructure.persistence.sqlalchemy_user_orm import MembershipORM
from app.shared.persistence.organization_scope import enter_organization, owned_tables
from app.shared.persistence.sqlalchemy_database import Base
from tests.conftest import ADMIN, ALL_ROLES, MEMBER, NEWCOMER, TREASURER, login, mjml, png_bytes
from tests.organization_data import DEFINITION, MOODBOARD_FRAME, fill
from tests.test_openapi import EXPECTED_ACCESS, PUBLIC

Ids = dict[str, Any]
Call = tuple[str, str, Callable[[Ids], dict] | None]

PROOF = {"amount": 1, "date": "2026-03-01", "description": "x"}
EMOJI = "⭐"


def _expense(i: Ids) -> dict:
    ids = {"event_id": i["event"], "edition_id": i["edition"], "department_id": i["department"]}
    return {**PROOF, **ids, "expense_type_id": i["expense_type"]}


def _income(i: Ids) -> dict:
    ids = {"event_id": i["event"], "edition_id": i["edition"], "department_id": i["department"]}
    return {**PROOF, **ids, "income_type_id": i["income_type"]}


def _invitees(i: Ids) -> dict:
    return {"invitee_ids": [i["invitee"]]}


def _campaign(i: Ids) -> dict:
    return {
        "recipient_filter": {"edition_id": i["edition"]},
        "template_id": i["mail_template"],
        "expected_recipient_count": 5,
        "client_request_id": "another-request",
    }


# Routes about something in particular: (method, address, body), with the ids of the data of one organization.
# Its own admin may call them, that of another organization is told it does not exist. What deletes or closes
# comes last, for the calls of its own admin.
ABOUT_ONE_THING: dict[str, Call] = {
    "update_user": ("PUT", "/users/{user}", lambda i: {"name": "X", "surname": "Y", "roles": ALL_ROLES}),
    "update_event": ("PUT", "/events/{event}", lambda i: {"name": "X", "emoji": "✨"}),
    "get_edition": ("GET", "/editions/{edition}", None),
    "update_edition": (
        "PUT",
        "/editions/{edition}",
        lambda i: {"name": "X", "date": "2026-03-14", "helloasso_slugs": ["demo-week-end"]},
    ),
    "create_edition": ("POST", "/events/{event}/editions", lambda i: {"name": "Z", "date": "2027-03-14"}),
    "set_edition_helloasso_slugs": (
        "PUT",
        "/editions/{edition}/helloasso",
        lambda i: {"helloasso_slugs": ["demo-week-end"]},
    ),
    "update_department": ("PUT", "/departments/{department}", lambda i: {"name": "X", "emoji": EMOJI}),
    "get_department_budgets": ("GET", "/editions/{edition}/department-budgets", None),
    "save_department_budget": (
        "PUT",
        "/editions/{edition}/department-budgets/{department}",
        lambda i: {"allocated_budget": 1, "chief_user_id": i["user"]},
    ),
    "update_expense_type": ("PUT", "/expense-types/{expense_type}", lambda i: {"name": "X", "emoji": EMOJI}),
    "update_income_type": ("PUT", "/income-types/{income_type}", lambda i: {"name": "X", "emoji": EMOJI}),
    "update_proof_state": (
        "PUT",
        "/proof-states/{state}",
        lambda i: {"name": "X", "editable_by_owner": True, "valid_for_report": True},
    ),
    "submit_expense_proof": ("FORM", "/expense-proofs", _expense),
    "update_expense_proof": ("PUT", "/expense-proofs/{expense}", _expense),
    "review_expense_proof": ("PUT", "/expense-proofs/{expense}/review", lambda i: {"state_id": i["state"]}),
    "get_expense_proof_page": ("GET", "/expense-proofs/{expense}/pages/0", None),
    "get_expense_proof_file": ("GET", "/expense-proofs/{expense}/file", None),
    "submit_income_proof": ("FORM", "/income-proofs", _income),
    "update_income_proof": ("PUT", "/income-proofs/{income}", _income),
    "get_income_proof_page": ("GET", "/income-proofs/{income}/pages/0", None),
    "get_income_proof_file": ("GET", "/income-proofs/{income}/file", None),
    "generate_expense_report": (
        "POST",
        "/expense-reports",
        lambda i: {"user_id": i["user"], "edition_id": i["edition"]},
    ),
    "send_expense_report_email": ("POST", "/expense-reports/{report}/send-email", None),
    "get_expense_report_pdf": ("GET", "/expense-reports/{report}/pdf", None),
    "get_attendees": ("GET", "/editions/{edition}/attendees", None),
    "update_attendees": (
        "PATCH",
        "/editions/{edition}/attendees",
        lambda i: {"attendee_ids": [i["attendee"]], "team_id": i["team"]},
    ),
    "update_attendee": (
        "PUT",
        "/editions/{edition}/attendees/{attendee}",
        lambda i: {"is_staff": False, "team_id": i["team"]},
    ),
    "assign_random_teams": ("POST", "/editions/{edition}/attendees/assign-random-teams", None),
    "export_attendees_csv": ("GET", "/editions/{edition}/attendees/csv", None),
    "get_teams": ("GET", "/editions/{edition}/teams", None),
    "create_team": ("POST", "/editions/{edition}/teams", lambda i: {"name": "Z", "color": "#00aa00"}),
    "update_team": ("PUT", "/teams/{team}", lambda i: {"name": "X", "color": "#00aa00"}),
    "get_ticket_sales": ("GET", "/editions/{edition}/ticket-sales", None),
    "get_option_sales": ("GET", "/editions/{edition}/option-sales", None),
    "get_invitees": ("GET", "/editions/{edition}/invitees", None),
    "import_invitees": ("POST", "/editions/{edition}/invitees/import", lambda i: {"text": "z@example.org"}),
    "invite_holders": (
        "POST",
        "/editions/{edition}/invitees/from-holders",
        lambda i: {"attendee_ids": [i["attendee"]]},
    ),
    "join_waitlist": ("POST", "/editions/{edition}/invitees/waitlist", _invitees),
    "leave_waitlist": ("POST", "/editions/{edition}/invitees/waitlist/remove", _invitees),
    "mark_offered": ("POST", "/editions/{edition}/invitees/offered", _invitees),
    "set_declined": (
        "POST",
        "/editions/{edition}/invitees/declined",
        lambda i: {**_invitees(i), "declined": False},
    ),
    "set_group": ("POST", "/editions/{edition}/invitees/group", lambda i: {**_invitees(i), "group": "X"}),
    "update_invitee": ("PUT", "/invitees/{invitee}", lambda i: {"email": "x@example.org"}),
    "link_invitee": ("PUT", "/invitees/{invitee}/link", lambda i: {"attendee_id": i["attendee"]}),
    "set_invitee_not_holders": (
        "POST",
        "/invitees/{invitee}/not-holders",
        lambda i: {"attendee_ids": [i["attendee"]]},
    ),
    "get_surveys": ("GET", "/editions/{edition}/surveys", None),
    "create_survey": (
        "POST",
        "/surveys",
        lambda i: {"slug": "z", "title": "Z", "edition_id": i["edition"], "definition": DEFINITION},
    ),
    "get_survey": ("GET", "/surveys/{survey}", None),
    "update_survey": (
        "PUT",
        "/surveys/{survey}",
        lambda i: {"title": "X", "edition_id": i["edition"], "definition": DEFINITION},
    ),
    "set_survey_lock": ("PUT", "/surveys/{survey}/answers-lock", lambda i: {"answers_locked": False}),
    "get_survey_answers": ("GET", "/surveys/{survey}/answers", None),
    "export_survey_answers_csv": ("GET", "/surveys/{survey}/answers/csv", None),
    "get_survey_missing_answers": ("GET", "/surveys/{survey}/missing-answers", None),
    "export_survey_missing_answers_csv": ("GET", "/surveys/{survey}/missing-answers/csv", None),
    "get_edition_budget": ("GET", "/reporting/editions/{edition}/budget", None),
    "export_edition_budget_csv": ("GET", "/reporting/editions/{edition}/budget/csv", None),
    "get_budget_items": (
        "GET",
        "/reporting/editions/{edition}/departments/{department}/budget-items",
        None,
    ),
    "get_general_income_items": ("GET", "/reporting/editions/{edition}/general-income-items", None),
    "get_planning": ("GET", "/editions/{edition}/planning", None),
    "create_mission": (
        "POST",
        "/editions/{edition}/missions",
        lambda i: {"title": "Z", "department_id": i["department"]},
    ),
    "create_mission_series": (
        "POST",
        "/editions/{edition}/missions/series",
        lambda i: {
            "title": "Z",
            "department_id": i["department"],
            "day": "2026-03-14",
            "start": "10:00",
            "end": "12:00",
            "every_minutes": 60,
        },
    ),
    "update_mission": ("PUT", "/missions/{mission}", lambda i: {"title": "X"}),
    "add_template_items": (
        "POST",
        "/editions/{edition}/template-items",
        lambda i: {"tasks": [{"title": "Z", "department_id": i["department"]}]},
    ),
    "set_assignment_note": (
        "PUT",
        "/missions/{mission}/assignments/{volunteer}",
        lambda i: {"note": "X"},
    ),
    "unassign_volunteer": ("DELETE", "/missions/{mission}/assignments/{volunteer}", None),
    "assign_volunteer": (
        "POST",
        "/missions/{mission}/assignments",
        lambda i: {"volunteer_id": i["volunteer"]},
    ),
    "get_tasks": ("GET", "/editions/{edition}/tasks", None),
    "create_task": (
        "POST",
        "/editions/{edition}/tasks",
        lambda i: {"title": "Z", "department_id": i["department"]},
    ),
    "update_task": ("PUT", "/tasks/{task}", lambda i: {"title": "X"}),
    "set_task_assignee": (
        "PUT",
        "/tasks/{task}/assignee",
        lambda i: {"assignee": {"volunteer_id": i["volunteer"]}},
    ),
    "set_task_done": ("PUT", "/tasks/{task}/done", lambda i: {"is_done": True}),
    "update_event_template": ("PUT", "/event-templates/{event_template}", lambda i: {"name": "X"}),
    "update_volunteer": ("PUT", "/volunteers/{volunteer}", lambda i: {"name": "X"}),
    "get_mail_template": ("GET", "/mail-templates/{mail_template}", None),
    "update_mail_template": (
        "PUT",
        "/mail-templates/{mail_template}",
        lambda i: {"name": "X", "subject": "X", "body_mjml": mjml("X")},
    ),
    "preview_mail_template": (
        "POST",
        "/mail-templates/preview",
        lambda i: {"subject": "X", "body_mjml": mjml("X"), "edition_id": i["edition"]},
    ),
    "preview_mail_content": (
        "POST",
        "/mail-templates/preview-content",
        lambda i: {"edition_id": i["edition"], "scope": "edition", "content": {}},
    ),
    "get_mail_variables": ("GET", "/mail-variables?edition_id={edition}", None),
    "get_mail_recipients_summary": (
        "POST",
        "/mail-campaigns/recipients-summary",
        lambda i: {"recipient_filter": {"edition_id": i["edition"]}, "template_id": i["mail_template"]},
    ),
    "send_test_mail": (
        "POST",
        "/mail-campaigns/test",
        lambda i: {"template_id": i["mail_template"], "edition_id": i["edition"]},
    ),
    "create_mail_campaign": ("POST", "/mail-campaigns", _campaign),
    "get_mail_campaign": ("GET", "/mail-campaigns/{campaign}", None),
    "get_mail_delivery": ("GET", "/mail-campaigns/{campaign}/deliveries/{delivery}", None),
    "get_mail_follow_up_summary": ("POST", "/mail-campaigns/{campaign}/follow-up/summary", None),
    "create_mail_follow_up": (
        "POST",
        "/mail-campaigns/{campaign}/follow-up",
        lambda i: {"expected_recipient_count": 1, "client_request_id": "follow-up"},
    ),
    "retry_mail_campaign": ("POST", "/mail-campaigns/{campaign}/retry", None),
    "cancel_mail_campaign": ("POST", "/mail-campaigns/{campaign}/cancel", None),
    "get_mail_series": ("GET", "/editions/{edition}/mail-series", None),
    "get_mail_contacts": ("GET", "/editions/{edition}/mail-contacts", None),
    "get_edition_content": ("GET", "/editions/{edition}/content", None),
    "save_edition_content": ("PUT", "/editions/{edition}/content", lambda i: {"name": "X"}),
    "get_content_fields": ("GET", "/editions/{edition}/content-fields", None),
    "save_content_fields": ("PUT", "/editions/{edition}/content-fields", lambda i: {"fields": []}),
    "get_media_files": ("GET", "/editions/{edition}/media", None),
    "upload_media_file": ("FORM", "/editions/{edition}/media", lambda i: {}),
    "delete_media_file": ("DELETE", "/media/{media}", None),
    "get_moodboard": ("GET", "/editions/{edition}/moodboard", None),
    "add_moodboard_image": ("FORM", "/editions/{edition}/moodboard/images", lambda i: MOODBOARD_FRAME),
    "add_moodboard_rectangle": (
        "POST",
        "/editions/{edition}/moodboard/rectangles",
        lambda i: {"frame": MOODBOARD_FRAME, "color": "#ec4899"},
    ),
    "add_moodboard_text": (
        "POST",
        "/editions/{edition}/moodboard/texts",
        lambda i: {"frame": MOODBOARD_FRAME, "text": "X", "text_size": "small"},
    ),
    "save_moodboard_color": (
        "PUT",
        "/moodboard-items/{moodboard_rectangle}/color",
        lambda i: {"color": "#000000"},
    ),
    "save_moodboard_text": (
        "PUT",
        "/moodboard-items/{moodboard_text}/text",
        lambda i: {"text": "X", "text_size": "large"},
    ),
    "move_moodboard_items": (
        "PUT",
        "/editions/{edition}/moodboard/frames",
        lambda i: {"items": [{"id": i["moodboard_item"], **MOODBOARD_FRAME}]},
    ),
    "mark_moodboard_items_deleted": (
        "POST",
        "/editions/{edition}/moodboard/mark-deleted",
        lambda i: {"ids": [i["moodboard_item"]]},
    ),
    "restore_moodboard_items": (
        "POST",
        "/editions/{edition}/moodboard/restore",
        lambda i: {"ids": [i["moodboard_item"]]},
    ),
    "mark_expense_proof_deleted": ("POST", "/expense-proofs/{expense}/mark-deleted", None),
    "restore_expense_proof": ("POST", "/expense-proofs/{expense}/restore", None),
    "mark_income_proof_deleted": ("POST", "/income-proofs/{income}/mark-deleted", None),
    "restore_income_proof": ("POST", "/income-proofs/{income}/restore", None),
    "mark_survey_deleted": ("POST", "/surveys/{survey}/mark-deleted", None),
    "restore_survey": ("POST", "/surveys/{survey}/restore", None),
    "delete_mission": ("DELETE", "/missions/{mission}", None),
    "delete_task": ("DELETE", "/tasks/{task}", None),
    "delete_event_template": ("DELETE", "/event-templates/{event_template}", None),
    "delete_mail_template": ("DELETE", "/mail-templates/{mail_template}", None),
    "delete_invitee": ("DELETE", "/invitees/{invitee}", None),
    "delete_invitees": (
        "POST",
        "/editions/{edition}/invitees/remove",
        _invitees,
    ),
    "delete_edition_invitees": ("DELETE", "/editions/{edition}/invitees", None),
    "remove_mail_suppression": ("DELETE", "/mail-suppressions/{suppression}", None),
    "delete_team": ("DELETE", "/teams/{team}", None),
    "mark_edition_deleted": ("POST", "/editions/{edition}/mark-deleted", None),
    "restore_edition": ("POST", "/editions/{edition}/restore", None),
}

# Routes that list what the organization has: they must not show anything of another one.
LISTS = {
    "get_users": "/users",
    "get_user_names": "/users/names",
    "get_events": "/events",
    "get_editions": "/editions?include_deleted=true",
    "get_departments": "/departments",
    "get_expense_types": "/expense-types",
    "get_income_types": "/income-types",
    "get_proof_states": "/proof-states",
    "get_expense_proofs": "/expense-proofs",
    "get_my_expense_proofs": "/expense-proofs/mine",
    "get_income_proofs": "/income-proofs",
    "get_expense_reports": "/expense-reports",
    "get_edition_balances": "/reporting/edition-balances?start_date=2020-01-01&end_date=2030-01-01",
    "get_my_missions": "/my-missions",
    "get_my_tasks": "/my-tasks",
    "get_event_templates": "/event-templates",
    "get_volunteers": "/volunteers",
    "get_mail_templates": "/mail-templates",
    "get_mail_campaigns": "/mail-campaigns",
    "get_mail_suppressions": "/mail-suppressions",
    "get_join_link": "/organization/join-link",
    "get_service_accounts": "/organization/service-accounts",
    "get_branding": "/organization/branding",
}

# Routes that take no id and show nothing stored: they only write in the organization of the request, which
# `test_an_organization_cannot_change_another` checks for those that write.
WITHOUT_IDS: dict[str, Call] = {
    "create_event": ("POST", "/events", lambda i: {"name": "New", "emoji": "✨"}),
    "create_department": ("POST", "/departments", lambda i: {"name": "New", "emoji": EMOJI}),
    "create_expense_type": ("POST", "/expense-types", lambda i: {"name": "New", "emoji": EMOJI}),
    "create_income_type": ("POST", "/income-types", lambda i: {"name": "New", "emoji": EMOJI}),
    "create_proof_state": ("POST", "/proof-states", lambda i: {"name": "New"}),
    "create_event_template": ("POST", "/event-templates", lambda i: {"name": "New"}),
    "create_volunteer": ("POST", "/volunteers", lambda i: {"name": "New"}),
    "create_mail_template": (
        "POST",
        "/mail-templates",
        lambda i: {"name": "New", "subject": "New", "body_mjml": mjml("New")},
    ),
    "get_mail_style": ("GET", "/mail-style", None),
    "save_mail_style": (
        "PUT",
        "/mail-style",
        lambda i: {
            "font": "Georgia",
            "text_size": 15,
            "color": "#112233",
            "background_color": "#ffffff",
            "text_color": "#000000",
        },
    ),
    "add_mail_suppression": ("POST", "/mail-suppressions", lambda i: {"email": "new@example.org"}),
    "replace_join_link": ("POST", "/organization/join-link/replace", None),
    "save_service_accounts": (
        "PUT",
        "/organization/service-accounts",
        lambda i: {"treasurer_email": "new@example.org"},
    ),
    "save_organization_color": ("PUT", "/organization/branding/color", lambda i: {"color": "#123456"}),
    "save_organization_logo": ("LOGO", "/organization/branding/logo", lambda i: {}),
    "remove_organization_logo": ("DELETE", "/organization/branding/logo", None),
    "send_test_email": ("POST", "/users/test-email", None),
    "get_seasons": ("GET", "/reporting/seasons", None),
    "get_mail_sender": ("GET", "/mail-sender", None),
    "get_helloasso_events": ("GET", "/helloasso/events", None),
}

# Not about the data of an organization one is in: see test_organizations.py and test_unsubscribe.py.
ELSEWHERE = (PUBLIC, "get_current_user", "require_superuser", "require_superuser_download_link")

FIRST, SECOND = "ALPHA", "BRAVO"
NOTHING = {
    **dict.fromkeys(
        ("event", "edition", "department", "expense_type", "income_type", "state", "expense", "income"), 99999
    ),
    **dict.fromkeys(("report", "team", "invitee", "volunteer", "mission", "task", "event_template"), 99999),
    **dict.fromkeys(("media", "mail_template", "campaign", "delivery"), 99999),
    **dict.fromkeys(("moodboard_item", "moodboard_rectangle", "moodboard_text"), 99999),
    "user": "00000000-0000-0000-0000-000000000000",
    "attendee": "nobody",
    "survey": "nothing",
    "suppression": "nobody@example.org",
}  # ids of no organization
FIRST_PEOPLE, SECOND_PEOPLE = (ADMIN, MEMBER), (NEWCOMER, TREASURER)


@pytest.fixture
async def both(client, admin, member, app_session_factory):
    """The admin of each organization, and the ids of its data."""
    created = await client.post(
        "/api/v1/admin/organizations", headers=admin, json={"name": "Autre", "slug": "autre"}
    )
    assert created.status_code == 201, created.text
    secret = created.json()["join_secret"]
    other_admin, other_member = [
        {**await login(client, address), "X-Organization": "autre"} for address in SECOND_PEOPLE
    ]
    for headers in (other_admin, other_member):
        joined = await client.post(f"/api/v1/join/{secret}", headers=headers)
        assert joined.status_code == 200, joined.text
    async with app_session_factory() as session, session.begin():
        enter_organization(session, created.json()["id"])
        for membership in await session.scalars(select(MembershipORM)):
            membership.roles = ALL_ROLES
    first = (admin, await fill(client, admin, member, FIRST))
    second = (other_admin, await fill(client, other_admin, other_member, SECOND))
    for name in ("event", "edition", "department", "mission", "task", "campaign"):
        assert first[1][name] != second[1][name], name
    return first, second


async def _call(client, headers, call: Call, ids: Ids):
    method, path, body = call
    url = "/api/v1" + path.format(**ids)
    if method in ("FORM", "LOGO"):
        files = {"file": ("x.png", png_bytes(), "image/png")}
        return await client.request(
            "POST" if method == "FORM" else "PUT", url, headers=headers, data=body(ids), files=files
        )
    return await client.request(method, url, headers=headers, json=body(ids) if body else None)


def _without_ids(text: str) -> str:
    return re.sub(r'"edition_id":\d+', "", text)


async def _rows(session_factory, organization_id: int) -> dict[str, list]:
    """Everything stored for an organization."""
    tables = owned_tables(Base.metadata.tables)
    async with session_factory.kw["bind"].connect() as connection:
        rows = {
            table.name: (
                await connection.execute(select(table).where(table.c.organization_id == organization_id))
            ).all()
            for table in tables
        }
        table = Base.metadata.tables["organizations"]
        rows[table.name] = (
            await connection.execute(select(table).where(table.c.id == organization_id))
        ).all()
    return rows


async def _assert_no_link_between_organizations(session_factory) -> None:
    async with session_factory.kw["bind"].connect() as connection:
        for table in owned_tables(Base.metadata.tables):
            for key in table.foreign_keys:
                target = key.column.table
                if key.parent.name == "organization_id" or "organization_id" not in target.c:
                    continue
                other = target.alias()
                query = (
                    select(table)
                    .join(other, other.c[key.column.name] == key.parent)
                    .where(other.c.organization_id != table.c.organization_id)
                )
                assert (await connection.execute(query)).all() == [], f"{table.name}.{key.parent.name}"


def test_every_route_is_covered():
    expected = {
        operation
        for access, operations in EXPECTED_ACCESS.items()
        if access not in ELSEWHERE
        for operation in operations
    }
    covered = [*ABOUT_ONE_THING, *LISTS, *WITHOUT_IDS]
    assert len(covered) == len(set(covered)), "Listed twice"
    assert set(covered) == expected


async def test_every_table_is_filled(client, both, session_factory):
    """Otherwise the tests below would miss some data."""
    rows = await _rows(session_factory, 1)
    empty = {name for name, content in rows.items() if not content}
    # Nothing in them until someone saves them; each is reached through what is checked here.
    assert empty <= {
        "mail_style",
        "survey_responses",
        "content_fields",
        "edition_contents",
        "event_template_missions",
    }


async def test_the_data_of_another_organization_does_not_exist(client, both, session_factory):
    (_, theirs), (headers, _) = both
    before = await _rows(session_factory, 1)
    reached = {}
    for operation, call in ABOUT_ONE_THING.items():
        response = await _call(client, headers, call, theirs)
        # 400: some commands say that an id of the form is unknown.
        if response.status_code not in (400, 404):
            # Some lists are empty for an edition that does not exist: then the same for this one.
            nobody = await _call(client, headers, call, NOTHING)
            if _without_ids(response.text) != _without_ids(nobody.text):
                reached[operation] = (response.status_code, response.text[:200])
        assert FIRST.lower() not in response.text.lower(), operation
    assert reached == {}
    assert await _rows(session_factory, 1) == before


async def test_its_own_admin_reaches_the_same_data(client, both):
    """The calls above are refused because of the organization, not because they are wrong."""
    (headers, ids), _ = both
    refused = {}
    for operation, call in ABOUT_ONE_THING.items():
        response = await _call(client, headers, call, ids)
        unknown = re.search("not found|introuvable", response.text)
        business_rule = response.status_code in (400, 409, 423) and not unknown
        if not response.is_success and not business_rule:
            refused[operation] = (response.status_code, response.text[:200])
    assert refused == {}


async def test_ids_of_another_organization_are_refused_within_ones_own(client, both, session_factory):
    """One's own edition with the department, the volunteer, the member... of another organization."""
    (_, theirs), (headers, ours) = both
    calls = {**ABOUT_ONE_THING}
    before = await _rows(session_factory, 1)
    for operation, call in calls.items():
        body = call[2]
        if body is None:
            continue
        for name in theirs:
            mixed = {**ours, name: theirs[name]}
            if body(mixed) == body(ours):
                continue
            response = await _call(client, headers, (call[0], call[1].format(**ours), body), mixed)
            assert response.status_code < 500, (operation, name, response.text)
            assert FIRST.lower() not in response.text.lower(), (operation, name)
            if name != "attendee":  # the demo tickets are the same in both
                assert not response.is_success or operation in _IGNORES_UNKNOWN_IDS, (operation, name)
    assert await _rows(session_factory, 1) == before
    await _assert_no_link_between_organizations(session_factory)


# These skip the invitees they do not know, instead of refusing.
_IGNORES_UNKNOWN_IDS = {
    "join_waitlist",
    "leave_waitlist",
    "mark_offered",
    "set_declined",
    "set_group",
    "delete_invitees",
}


async def test_lists_only_show_ones_own_organization(client, both):
    (first, _), (second, _) = both
    for operation, path in LISTS.items():
        for headers, people, other in ((first, FIRST_PEOPLE, SECOND), (second, SECOND_PEOPLE, FIRST)):
            response = await client.get(f"/api/v1{path}", headers=headers)
            assert response.status_code == 200, (operation, response.text)
            assert other.lower() not in response.text.lower(), operation
            if operation == "get_users":
                assert {user["email"] for user in response.json()} == set(people)
            if operation == "get_user_names":
                assert len(response.json()) == len(people)
    links = [
        (await client.get("/api/v1/organization/join-link", headers=headers)).json()
        for headers in (first, second)
    ]
    assert links[0] != links[1]


async def test_an_organization_cannot_change_another(client, both, session_factory):
    (_, theirs), (headers, _) = both
    before = await _rows(session_factory, 1)
    for operation, call in WITHOUT_IDS.items():
        response = await _call(client, headers, call, theirs)
        assert response.is_success, (operation, response.text)
        assert FIRST.lower() not in response.text.lower(), operation
    assert await _rows(session_factory, 1) == before


async def test_membership_is_checked_on_every_route(client, both):
    """The admin of one, naming the other organization in the header."""
    (first, theirs), (second, _) = both
    intruder = {**second, "X-Organization": first["X-Organization"]}
    calls = {**ABOUT_ONE_THING, **WITHOUT_IDS, **{name: ("GET", path, None) for name, path in LISTS.items()}}
    for operation, call in calls.items():
        assert (await _call(client, intruder, call, theirs)).status_code == 403, operation
