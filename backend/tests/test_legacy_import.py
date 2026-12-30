import io
import zipfile

import pymupdf
import pytest

from app.identity.dependencies import get_identity_provider
from app.identity.domain.services.identity_provider import IdpRole
from app.identity.infrastructure.auth.mock_identity_provider import MockIdentityProvider
from app.legacy_import.dependencies import get_upload_root
from app.legacy_import.infrastructure.pg_dump_parser import parse_pg_dump_inserts
from app.mailing.infrastructure.persistence.sqlalchemy_mailing_orm import (
    MailCampaignORM,
    MailDeliveryORM,
    MailTemplateORM,
)
from app.main import app
from app.ticketing.infrastructure.persistence.sqlalchemy_attendee_repository import (
    SqlAlchemyAttendeeAssignmentRepository,
)
from tests.conftest import ADMIN, TREASURER, grant, join, png_bytes

LEGACY_SUB = "google-oauth2|1234"  # a legacy member who never logged into the new app
TREASURER_SUB = "mock|tresorier"  # the mock IdP subject of TREASURER

DUMP = f"""
--
-- PostgreSQL database dump
--
\\restrict abc
SET standard_conforming_strings = on;
CREATE TABLE public.events (id integer NOT NULL, name character varying NOT NULL, emoji character varying);
INSERT INTO public.alembic_version (version_num) VALUES ('338838c1da00');
INSERT INTO public.events (id, name, emoji) VALUES (4, 'Tomorolland', '🌈');
INSERT INTO public.events (id, name, emoji) VALUES (1, 'Frais Généraux', '👛');
INSERT INTO public.event_occurrences (id, name, date, event_id, attendance_limit, ticket_price, budget_security_margin_as_percent, marked_as_deleted, helloasso_slug) VALUES (20, 'Festival 2025', '2025-07-25', 4, 150, 45, 10, false, '["demo-week-end"]');
INSERT INTO public.event_occurrences (id, name, date, event_id, attendance_limit, ticket_price, budget_security_margin_as_percent, marked_as_deleted, helloasso_slug) VALUES (2, '2025', '2025-01-01', 1, 0, 0, 10, true, '[]');
INSERT INTO public.departments (id, name, icon) VALUES (3, 'Catering', 'pi pi-bars');
INSERT INTO public.departments (id, name, icon) VALUES (8, 'Scénographie', NULL);
INSERT INTO public.departments_occurrences (id, chief_user_id, department_id, deputy_chief_user_id, occurrence_id, allocated_budget, deputy_chief_2_user_id) VALUES (12, '{LEGACY_SUB}', 3, '', 20, 500, '');
INSERT INTO public.expense_types (id, name, icon) VALUES (1, 'Achat', 'pi pi-credit-card');
INSERT INTO public.income_types (id, name, icon) VALUES (1, 'Vente', 'pi pi-credit-card');
INSERT INTO public.expense_proof_states (id, name, description, color, icon, mark_as_paid, require_comment, valid_for_report, valid_for_budget, allow_manual_assignation) VALUES (1, 'En attente', '', 'secondary', 'pi pi-clock', false, false, false, true, true);
INSERT INTO public.expense_proof_states (id, name, description, color, icon, mark_as_paid, require_comment, valid_for_report, valid_for_budget, allow_manual_assignation) VALUES (3, 'Payé', '', 'success', 'pi pi-check', true, false, true, true, false);
INSERT INTO public.expense_reports (id, date, occurrence_id, user_id) VALUES (1, '2025-04-24 16:20:52.905996', 20, '{LEGACY_SUB}');
INSERT INTO public.expense_reports (id, date, occurrence_id, user_id) VALUES (7, '2025-08-01 10:00:00', 20, '{TREASURER_SUB}');
INSERT INTO public.expense_proofs (id, amount, date, department_id, description, expense_type_id, occurrence_id, event_id, user_id, state_id, comment, upload_folder, upload_page_count, filename, is_internal, report_id, marked_as_deleted) VALUES (217, 300, '2026-04-27', 3, 'Presta DJ l''après-midi
sur deux lignes', 1, 20, 4, '{LEGACY_SUB}', 1, '', 'hkxbjwjc', 1, 'F2600001.pdf', true, NULL, false);
INSERT INTO public.expense_proofs (id, amount, date, department_id, description, expense_type_id, occurrence_id, event_id, user_id, state_id, comment, upload_folder, upload_page_count, filename, is_internal, report_id, marked_as_deleted) VALUES (12, 20.5, '2025-07-20', 8, E'Bois \\\\ d\\'œuvre', 1, 20, 4, '{TREASURER_SUB}', 3, 'ok', 'aktdbijf', 1, 'bois.jpg', false, 7, false);
INSERT INTO public.income_proofs (id, amount, date, department_id, description, income_type_id, filename, occurrence_id, event_id, upload_folder, upload_page_count, user_id, marked_as_deleted) VALUES (3, 13119.42, '2025-07-30', 3, 'Vente des places', 1, 'ventes.png', 20, 4, 'eyowxbno', 1, '{TREASURER_SUB}', false);
INSERT INTO public.attendee_teams (id, name, color, occurrence_id, headcount) VALUES (5, 'Amperion', '#db6bdb', 20, 36);
INSERT INTO public.attendees (id, is_staff, occurrence_id, team_id, prim) VALUES ('hash-a', false, 20, 5, 341);
INSERT INTO public.attendees (id, is_staff, occurrence_id, team_id, prim) VALUES ('hash-b', true, 20, -1, 70);
INSERT INTO public.surveys (id, slug, title, definition, occurrence_id, created_at, updated_at, marked_as_deleted, answers_locked) VALUES (1, 'tmrld26-inscription', 'Inscription', '{{"description": "Inscription", "pages": []}}', 20, '2026-06-16 21:36:34.051903+00', '2026-06-16 21:36:34.051903+00', false, true);
INSERT INTO public.survey_responses (id, survey_id, attendee_id, answers, created_at, updated_at) VALUES (32, 1, 'hash-a', '{{"regime": "J''aime les betteraves"}}', '2026-06-19 22:22:22.706088+00', '2026-06-19 22:22:22.706088+00');
SELECT pg_catalog.setval('public.events_id_seq', 4, true);
\\unrestrict abc
"""


def _report_pdf(total: str) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((50, 72), "Note de frais n°1")
    page.insert_text((50, 100), "TOTAL")
    page.insert_text((50, 120), f"{total} €", fontname="helv")
    return document.tobytes()


def _uploads_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as uploads:
        for folder in ("hkxbjwjc", "aktdbijf", "eyowxbno"):
            uploads.writestr(f"{folder}/page000.jpg", png_bytes())
            uploads.writestr(f"{folder}/page000s.jpg", png_bytes(10, 8))
            uploads.writestr(f"{folder}/metadata.json", '{"page_count": 1}')
        uploads.writestr(
            "generated-reports/Note de Frais 0001-Tomorolland-Festival 2025-Lou-2025-04-24.pdf",
            _report_pdf("69.65"),
        )
        uploads.writestr(
            "generated-reports/Note de Frais 0007-Tomorolland-Festival 2025-Théo-2025-08-01.pdf",
            _report_pdf("99.00"),
        )
        uploads.writestr("logo.png", png_bytes())
        uploads.writestr("../escape.txt", "nope")
        uploads.writestr("csv-exports/participants.csv", "a;b")
    return buffer.getvalue()


def legacy_backup(dump: str = DUMP, with_uploads: bool = True) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as backup:
        backup.writestr("git-commit.txt", "a0264f9ca10e\n")
        backup.writestr("database.sql", dump)
        if with_uploads:
            backup.writestr("uploads.zip", _uploads_zip())
    return buffer.getvalue()


@pytest.fixture
def identity_provider() -> MockIdentityProvider:
    provider = MockIdentityProvider()
    provider.legacy_roles[LEGACY_SUB] = [IdpRole(id="r1", name="Staff"), IdpRole(id="r2", name="Bénévole")]
    return provider


@pytest.fixture
def upload_root(client, tmp_path, identity_provider):
    app.dependency_overrides[get_upload_root] = lambda: tmp_path / "uploads"
    app.dependency_overrides[get_identity_provider] = lambda: identity_provider
    return tmp_path / "uploads"


async def _import(client, headers, content: bytes):
    return await client.post(
        "/api/v1/admin/organizations/1/legacy-import",
        headers=headers,
        files={"file": ("backup.zip", content, "application/zip")},
    )


async def test_import_replaces_data_with_the_legacy_backup(
    client, admin, setup_data, upload_root, session_factory
):
    await join(client, TREASURER)  # exists before the import: reused, not duplicated

    response = await _import(client, admin, legacy_backup())

    assert response.status_code == 200, response.text
    report = response.json()
    assert report["legacy_commit"] == "a0264f9ca10e"
    assert report["legacy_revision"] == "338838c1da00"
    assert report["users_created"] == 1
    assert report["rows"]["expense_proofs"] == 2
    assert report["rows"]["attendees"] == 2
    assert report["files_restored"] == 11
    assert report["warnings"] == [
        "1 utilisateur(s) créé(s) sans email ni nom : profil Auth0 introuvable ou inaccessible "
        "(autre tenant, droit read:users manquant ou migration des rôles désactivée). "
        "Ils seront complétés à leur première connexion",
        "2 fichier(s) ignoré(s) : ../escape.txt, csv-exports/participants.csv",
    ]
    assert not (upload_root.parent / "escape.txt").exists()
    assert not (upload_root / "logo.png").exists()

    # Previous data is gone, legacy ids are kept.
    events = (await client.get("/api/v1/events", headers=admin)).json()
    assert sorted((e["id"], e["name"]) for e in events) == [(1, "Frais Généraux"), (4, "Tomorolland")]
    departments = (await client.get("/api/v1/departments", headers=admin)).json()
    assert {d["name"]: d["icon"] for d in departments} == {
        "Catering": "pi pi-bars",
        "Scénographie": "pi pi-users",
    }

    # Users: the legacy member is provisioned with the legacy roles the IdP knows; the treasurer is reused.
    users = (await client.get("/api/v1/users", headers=admin)).json()
    assert len(users) == 3
    legacy_user = next(u for u in users if u["email"] == "")
    assert legacy_user["roles"] == ["staff"]
    treasurer_id = next(u["id"] for u in users if u["email"] == TREASURER)

    proofs = {p["id"]: p for p in (await client.get("/api/v1/expense-proofs", headers=admin)).json()}
    assert proofs[217]["description"] == "Presta DJ l'après-midi\nsur deux lignes"
    assert proofs[217]["user_id"] == legacy_user["id"]
    assert proofs[217]["state"]["name"] == "En attente"
    assert proofs[12]["description"] == "Bois \\ d'œuvre"
    assert proofs[12]["user_id"] == treasurer_id
    assert proofs[12]["state"]["name"] == "Payé"
    assert proofs[12]["report_id"] == 7
    page = await client.get("/api/v1/expense-proofs/12/pages/0", headers=admin)
    assert page.status_code == 200
    assert page.content == png_bytes()

    reports = {r["id"]: r for r in (await client.get("/api/v1/expense-reports", headers=admin)).json()}
    assert reports[7]["total_amount"] == 20.5  # sum of its proofs
    assert reports[1]["total_amount"] == 69.65  # no linked proof: read from the PDF
    pdf = await client.get("/api/v1/expense-reports/7/pdf", headers=admin)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    budgets = (await client.get("/api/v1/editions/20/department-budgets", headers=admin)).json()
    catering = next(b for b in budgets if b["department_id"] == 3)
    assert catering["allocated_budget"] == 500
    assert catering["chief_user_id"] == legacy_user["id"]

    teams = (await client.get("/api/v1/editions/20/teams", headers=admin)).json()
    assert [(t["id"], t["name"]) for t in teams] == [(5, "Amperion")]
    async with session_factory() as session:
        assignments = await SqlAlchemyAttendeeAssignmentRepository(session).get_all_assignments(20)
    assert sorted((a.attendee_id, a.is_staff, a.team_id) for a in assignments) == [
        ("hash-a", False, 5),
        ("hash-b", True, None),
    ]

    # Ids continue after the imported ones.
    created = await client.post("/api/v1/events", headers=admin, json={"name": "Nouveau", "emoji": "✨"})
    assert created.status_code == 201, created.text
    assert created.json()["id"] == 5


async def test_import_deletes_campaigns_and_invitees_and_keeps_templates(
    client, admin, setup_data, upload_root, session_factory
):
    """Campaigns and invite lists belong to editions the import replaces; templates do not depend on one."""
    invited = await client.post(
        f"/api/v1/editions/{setup_data['edition_id']}/invitees/import",
        headers=admin,
        json={"text": "zoe@example.org"},
    )
    assert invited.json()["added"] == 1
    async with session_factory() as session, session.begin():
        template = MailTemplateORM(name="Équipes", subject="Objet", body_mjml="<p>Bonjour</p>")
        session.add(template)
        await session.flush()
        campaign = MailCampaignORM(
            edition_id=setup_data["edition_id"],
            template_id=template.id,
            template_name="Équipes",
            subject_source="Objet",
            body_source="<p>Bonjour</p>",
            recipient_filter={},
            created_by_email=ADMIN,
            client_request_id="legacy-import-test",
            status="done",
            series_id=0,
        )
        session.add(campaign)
        await session.flush()
        session.add(
            MailDeliveryORM(
                campaign_id=campaign.id,
                contact_key="attendee:hash-a",
                attendee_id="hash-a",
                email="a@example.org",
                full_name="A",
                subject="Objet",
                html="<p>Bonjour</p>",
                text="Bonjour",
                status="sent",
            )
        )

    response = await _import(client, admin, legacy_backup())

    assert response.status_code == 200, response.text
    assert (await client.get("/api/v1/mail-campaigns", headers=admin)).json() == []
    templates = (await client.get("/api/v1/mail-templates", headers=admin)).json()
    assert [t["name"] for t in templates] == ["Équipes"]


async def test_imported_user_without_profile_gets_it_at_first_login(
    client, admin, upload_root, identity_provider
):
    async def no_profile(_sub: str):
        return None

    identity_provider.get_user_profile = no_profile  # the IdP cannot tell (e.g. Management API denied)
    dump = DUMP.replace(LEGACY_SUB, "google-oauth2|mock-gaby")
    assert (await _import(client, admin, legacy_backup(dump))).status_code == 200

    login = await client.post("/api/v1/auth/google/callback", json={"code": "mock-google:gaby@gmail.test"})

    assert login.status_code == 200, login.text
    users = (await client.get("/api/v1/users", headers=admin)).json()
    assert [
        (u["email"], u["name"], u["surname"]) for u in users if u["email"] != ADMIN and u["email"] != ""
    ] == [("gaby@gmail.test", "Gaby", "Google")]


async def test_only_superusers_import(client, admin, upload_root):
    other_admin = await grant(client, admin, TREASURER, ["admin"])
    assert (await _import(client, other_admin, legacy_backup())).status_code == 403


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"not a zip", "n'est pas une archive zip"),
        (
            legacy_backup(dump="SELECT 1;").replace(b"database.sql", b"databaseXsql"),
            "database.sql est absent",
        ),
        (legacy_backup(dump="SELECT 1;"), "tables absentes"),
        (legacy_backup(dump=DUMP.replace("'Payé'", "'Remboursé'")), "« Remboursé » n'existe pas"),
    ],
)
async def test_invalid_backup_leaves_data_untouched(client, admin, setup_data, upload_root, content, message):
    response = await _import(client, admin, content)

    assert response.status_code == 400
    assert message in response.json()["detail"]
    events = (await client.get("/api/v1/events", headers=admin)).json()
    assert [e["name"] for e in events] == ["Festival"]


def test_parser_reads_pg_dump_literals():
    tables = parse_pg_dump_inserts(
        "INSERT INTO public.t (a, b, c, d, e, f) VALUES (-1.5e2, NULL, true, 'it''s', E'a\\nb\\\\', '{}'::json);\n"
        "INSERT INTO \"t\" (\"a\", b, c, d, e, f) VALUES (7, 0, false, '', 'x);y', '[1]');"
    )
    assert tables == {
        "t": [
            {"a": -150.0, "b": None, "c": True, "d": "it's", "e": "a\nb\\", "f": "{}"},
            {"a": 7, "b": 0, "c": False, "d": "", "e": "x);y", "f": "[1]"},
        ]
    }
