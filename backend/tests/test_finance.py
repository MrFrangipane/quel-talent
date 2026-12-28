from typing import Annotated

import pymupdf
import pytest
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.dependencies import get_document_storage
from app.main import app
from app.shared.dependencies import get_db_session, get_email_sender, get_unit_of_work
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.persistence.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWork
from tests.conftest import NEWCOMER, grant, png_bytes


async def submit_expense(
    client, headers, data, amount=12.5, description="Glaçons", is_internal=False, filename="ticket.png"
):
    return await client.post(
        "/api/v1/expense-proofs",
        headers=headers,
        data={
            "event_id": data["event_id"],
            "occurrence_id": data["occurrence_id"],
            "department_id": data["bar_id"],
            "expense_type_id": data["expense_type_id"],
            "amount": amount,
            "date": "2026-03-01",
            "description": description,
            "is_internal": str(is_internal).lower(),
        },
        files={"file": (filename, png_bytes(), "image/png")},
    )


async def test_submit_list_and_page_images(client, member, treasurer, setup_data):
    response = await submit_expense(client, member, setup_data)
    assert response.status_code == 201, response.text
    proof = response.json()
    assert proof["state"]["name"] == "En attente" and proof["page_count"] == 1

    mine = (await client.get("/api/v1/expense-proofs/mine", headers=member)).json()
    assert [p["id"] for p in mine] == [proof["id"]]

    page = await client.get(f"/api/v1/expense-proofs/{proof['id']}/pages/0?thumbnail=true", headers=member)
    assert page.status_code == 200 and page.headers["content-type"] == "image/jpeg"
    missing = await client.get(f"/api/v1/expense-proofs/{proof['id']}/pages/5", headers=treasurer)
    assert missing.headers["content-type"] == "image/png"  # placeholder


async def test_internal_proofs_are_hidden_from_my_expenses(client, member, setup_data):
    await submit_expense(client, member, setup_data, is_internal=True)
    assert (await client.get("/api/v1/expense-proofs/mine", headers=member)).json() == []


async def test_upload_validation(client, member, setup_data):
    assert (await submit_expense(client, member, setup_data, filename="virus.exe")).status_code == 400
    bad_occurrence = dict(setup_data, occurrence_id=999)
    assert (await submit_expense(client, member, bad_occurrence)).status_code == 400


async def test_pdf_upload_renders_every_page(client, member, setup_data):
    document = pymupdf.open()
    for _ in range(2):
        document.new_page().insert_text((72, 72), "Facture")
    response = await client.post(
        "/api/v1/expense-proofs",
        headers=member,
        data={
            "event_id": setup_data["event_id"],
            "occurrence_id": setup_data["occurrence_id"],
            "department_id": setup_data["bar_id"],
            "expense_type_id": setup_data["expense_type_id"],
            "amount": 30,
            "date": "2026-03-02",
            "description": "Facture",
        },
        files={"file": ("facture.pdf", document.tobytes(), "application/pdf")},
    )
    assert response.status_code == 201 and response.json()["page_count"] == 2


async def test_owner_or_accountant_edits_a_proof(client, admin, member, treasurer, setup_data):
    proof = (await submit_expense(client, treasurer, setup_data)).json()
    body = {
        "event_id": setup_data["event_id"],
        "occurrence_id": setup_data["occurrence_id"],
        "department_id": setup_data["tech_id"],
        "expense_type_id": setup_data["expense_type_id"],
        "amount": 20,
        "date": "2026-03-03",
        "description": "Câbles",
        "is_internal": False,
    }
    assert (
        await client.put(f"/api/v1/expense-proofs/{proof['id']}", headers=member, json=body)
    ).status_code == 403
    response = await client.put(f"/api/v1/expense-proofs/{proof['id']}", headers=treasurer, json=body)
    assert response.json()["department_id"] == setup_data["tech_id"]
    assert (
        await client.post(f"/api/v1/expense-proofs/{proof['id']}/mark-deleted", headers=member)
    ).status_code == 403
    deleted = await client.post(f"/api/v1/expense-proofs/{proof['id']}/mark-deleted", headers=admin)
    assert deleted.json()["is_deleted"] is True


async def test_owner_edits_only_in_states_that_allow_it(client, member, treasurer, setup_data):
    proof = (await submit_expense(client, member, setup_data)).json()
    url = f"/api/v1/expense-proofs/{proof['id']}"
    review = f"{url}/review"
    body = {
        "event_id": setup_data["event_id"],
        "occurrence_id": setup_data["occurrence_id"],
        "department_id": setup_data["bar_id"],
        "expense_type_id": setup_data["expense_type_id"],
        "amount": 14,
        "date": "2026-03-01",
        "description": "Glaçons",
        "is_internal": False,
    }
    # Pending: the owner edits it, and it stays pending.
    edited = await client.put(url, headers=member, json=body)
    assert edited.status_code == 200 and edited.json()["state"]["name"] == "En attente"

    # Validated: locked for the owner (edit and delete), not for accountants.
    await client.put(review, headers=treasurer, json={"state_id": 2})
    assert (await client.put(url, headers=member, json=body)).status_code == 423
    assert (await client.post(f"{url}/mark-deleted", headers=member)).status_code == 423
    by_treasurer = await client.put(url, headers=treasurer, json=dict(body, amount=15))
    assert by_treasurer.status_code == 200 and by_treasurer.json()["state"]["name"] == "Validé"

    # Rejected: the owner fixes it, which sends it back to review.
    await client.put(review, headers=treasurer, json={"state_id": 4, "comment": "Montant faux"})
    fixed = await client.put(url, headers=member, json=dict(body, amount=16))
    assert fixed.status_code == 200 and fixed.json()["state"]["name"] == "En attente"


async def test_review_rules(client, member, treasurer, setup_data):
    proof = (await submit_expense(client, member, setup_data)).json()
    review = f"/api/v1/expense-proofs/{proof['id']}/review"
    assert (await client.put(review, headers=member, json={"state_id": 2})).status_code == 403
    assert (
        await client.put(review, headers=treasurer, json={"state_id": 3})
    ).status_code == 400  # not manual
    assert (
        await client.put(review, headers=treasurer, json={"state_id": 4})
    ).status_code == 400  # comment needed
    rejected = await client.put(review, headers=treasurer, json={"state_id": 4, "comment": "Illisible"})
    assert rejected.json()["state"]["name"] == "Rejeté" and rejected.json()["comment"] == "Illisible"


async def test_generate_expense_report(client, member, treasurer, setup_data, email_sender):
    validated = [
        (await submit_expense(client, member, setup_data, amount=a, description=f"Achat {a}")).json()
        for a in (10, 15.5)
    ]
    pending = (await submit_expense(client, member, setup_data, amount=99)).json()
    for proof in validated:
        await client.put(
            f"/api/v1/expense-proofs/{proof['id']}/review", headers=treasurer, json={"state_id": 2}
        )

    me = (await client.get("/api/v1/auth/me", headers=member)).json()
    request = {"user_id": me["id"], "occurrence_id": setup_data["occurrence_id"]}
    assert (await client.post("/api/v1/expense-reports", headers=member, json=request)).status_code == 403
    response = await client.post("/api/v1/expense-reports", headers=treasurer, json=request)
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["amount"] == 25.5
    assert result["suggested_money_transfer_label"].startswith(
        f"NdF {result['report_number']}: Festival 2026"
    )
    assert set(result["target_emails"]) == {"tresorerie@quel-talent.local", me["email"]}

    message = email_sender.sent[-1]
    assert message.subject.startswith(f"Note de Frais {result['report_number']}")
    assert message.attachments[0].content.startswith(b"%PDF")
    assert pymupdf.open(stream=message.attachments[0].content).page_count >= 3

    proofs = {p["id"]: p for p in (await client.get("/api/v1/expense-proofs/mine", headers=member)).json()}
    assert all(proofs[p["id"]]["is_locked"] and proofs[p["id"]]["state"]["mark_as_paid"] for p in validated)
    assert not proofs[pending["id"]]["is_locked"]
    locked = await client.post(f"/api/v1/expense-proofs/{validated[0]['id']}/mark-deleted", headers=member)
    assert locked.status_code == 423

    pdf = await client.get(f"/api/v1/expense-reports/{result['report']['id']}/pdf", headers=member)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    # Nothing left to reimburse
    assert (await client.post("/api/v1/expense-reports", headers=treasurer, json=request)).status_code == 400


async def test_income_proofs(client, member, treasurer, setup_data):
    income_type = (await client.get("/api/v1/income-types", headers=treasurer)).json()[0]
    form = {
        "event_id": setup_data["event_id"],
        "occurrence_id": setup_data["occurrence_id"],
        "department_id": setup_data["bar_id"],
        "income_type_id": income_type["id"],
        "amount": 300,
        "date": "2026-03-14",
        "description": "Recette bar",
    }
    files = {"file": ("caisse.jpg", png_bytes(), "image/png")}
    assert (
        await client.post("/api/v1/income-proofs", headers=member, data=form, files=files)
    ).status_code == 403
    response = await client.post("/api/v1/income-proofs", headers=treasurer, data=form, files=files)
    assert response.status_code == 201, response.text
    listed = await client.get(
        f"/api/v1/income-proofs?occurrence_id={setup_data['occurrence_id']}", headers=treasurer
    )
    assert [p["amount"] for p in listed.json()] == [300]

    proof_id = response.json()["id"]
    original = await client.get(f"/api/v1/income-proofs/{proof_id}/file", headers=treasurer)
    assert original.status_code == 200 and original.content == png_bytes()
    assert (await client.get(f"/api/v1/income-proofs/{proof_id}/file", headers=member)).status_code == 403


async def test_original_file_is_served_to_owner_and_accountant(client, admin, member, treasurer, setup_data):
    proof = (await submit_expense(client, member, setup_data, filename="ticket café.png")).json()
    url = f"/api/v1/expense-proofs/{proof['id']}/file"
    for headers in (member, treasurer):
        response = await client.get(url, headers=headers)
        assert response.status_code == 200 and response.content == png_bytes()
        assert response.headers["content-type"] == "image/png"
        assert response.headers["content-disposition"].startswith("inline; filename*=UTF-8''ticket")
    other = await grant(client, admin, NEWCOMER, ["staff"])
    assert (await client.get(url, headers=other)).status_code == 403
    assert (await client.get("/api/v1/expense-proofs/999/file", headers=treasurer)).status_code == 404


async def test_general_income_counts_in_result_not_in_department_budgets(client, treasurer, setup_data):
    income_type = (await client.get("/api/v1/income-types", headers=treasurer)).json()[0]
    occurrence_id = setup_data["occurrence_id"]
    base = {
        "event_id": setup_data["event_id"],
        "occurrence_id": occurrence_id,
        "income_type_id": income_type["id"],
        "date": "2026-03-14",
    }
    # Ticket sales: no department
    tickets = await client.post(
        "/api/v1/income-proofs",
        headers=treasurer,
        data={**base, "amount": 1000, "description": "Virement HelloAsso"},
        files={"file": ("virement.jpg", png_bytes(), "image/png")},
    )
    assert tickets.status_code == 201, tickets.text
    assert tickets.json()["department_id"] is None
    # Bar sales: the bar may spend them again
    bar = await client.post(
        "/api/v1/income-proofs",
        headers=treasurer,
        data={**base, "department_id": setup_data["bar_id"], "amount": 300, "description": "Caisse bar"},
        files={"file": ("caisse.jpg", png_bytes(), "image/png")},
    )
    assert bar.status_code == 201, bar.text

    budget = (
        await client.get(f"/api/v1/reporting/occurrences/{occurrence_id}/budget", headers=treasurer)
    ).json()
    assert budget["general_earned"] == 1000
    assert budget["earned"] == 1300
    assert sum(d["earned"] for d in budget["departments"]) == 300
    items = (
        await client.get(
            f"/api/v1/reporting/occurrences/{occurrence_id}/general-income-items", headers=treasurer
        )
    ).json()
    assert [(i["amount"], i["description"]) for i in items] == [(1000, "Virement HelloAsso")]


async def test_reference_data_admin_only(client, admin, member):
    assert (await client.post("/api/v1/proof-states", headers=member, json={"name": "X"})).status_code == 403
    created = await client.post(
        "/api/v1/proof-states", headers=admin, json={"name": "À compléter", "color": "warn"}
    )
    assert created.status_code == 201
    manual = (await client.get("/api/v1/proof-states?manually_assignable_only=true", headers=member)).json()
    assert "Payé" not in [s["name"] for s in manual] and "À compléter" in [s["name"] for s in manual]


@pytest.mark.parametrize("invalid", [{"amount": 0}, {"amount": -5}, {"description": "x" * 2001}])
async def test_invalid_submission_is_a_validation_error(client, member, setup_data, invalid):
    assert (await submit_expense(client, member, setup_data, **invalid)).status_code == 422


@pytest.mark.parametrize("filename", ["page000.jpg", "PAGE000s.JPG"])
async def test_original_named_like_a_page_is_kept(client, member, setup_data, filename):
    proof = (await submit_expense(client, member, setup_data, filename=filename)).json()
    original = await client.get(f"/api/v1/expense-proofs/{proof['id']}/file", headers=member)
    assert original.content == png_bytes()


@pytest.mark.parametrize("filename", ["facture.pdf", "ticket.png"])
async def test_unreadable_upload_leaves_no_files(client, tmp_path, filename):
    storage = app.dependency_overrides[get_document_storage]()
    with pytest.raises(BusinessRuleViolation):
        await storage.store_proof(filename, b"not a document")
    assert list((tmp_path / "uploads").iterdir()) == []


async def _reportable(client, member, treasurer, setup_data) -> dict:
    """A validated proof, and the request that puts it in a report."""
    proof = (await submit_expense(client, member, setup_data)).json()
    await client.put(f"/api/v1/expense-proofs/{proof['id']}/review", headers=treasurer, json={"state_id": 2})
    me = (await client.get("/api/v1/auth/me", headers=member)).json()
    return {"user_id": me["id"], "occurrence_id": setup_data["occurrence_id"]}


class BrokenEmailSender:
    async def send(self, message):
        raise ConnectionError("smtp down")


async def test_report_is_kept_when_the_email_fails_then_sent_again(
    client, member, treasurer, setup_data, email_sender
):
    request = await _reportable(client, member, treasurer, setup_data)
    app.dependency_overrides[get_email_sender] = BrokenEmailSender
    generated = await client.post("/api/v1/expense-reports", headers=treasurer, json=request)
    assert generated.status_code == 201 and generated.json()["email_sent"] is False
    assert (await client.get("/api/v1/expense-proofs/mine", headers=member)).json()[0]["is_locked"]

    url = f"/api/v1/expense-reports/{generated.json()['report']['id']}/send-email"
    assert (await client.post(url, headers=treasurer)).status_code == 502
    app.dependency_overrides[get_email_sender] = lambda: email_sender
    assert (await client.post(url, headers=member)).status_code == 403
    sent = await client.post(url, headers=treasurer)
    assert sent.status_code == 200 and sent.json()["target_emails"] == generated.json()["target_emails"]
    assert email_sender.sent[-1].attachments[0].content.startswith(b"%PDF")
    missing = await client.post("/api/v1/expense-reports/999/send-email", headers=treasurer)
    assert missing.status_code == 404


async def test_no_email_leaves_when_the_report_cannot_be_saved(
    client, member, treasurer, setup_data, email_sender
):
    class BrokenUnitOfWork:
        async def commit(self):
            raise ConnectionError("database down")

    request = await _reportable(client, member, treasurer, setup_data)
    app.dependency_overrides[get_unit_of_work] = BrokenUnitOfWork
    with pytest.raises(ConnectionError):
        await client.post("/api/v1/expense-reports", headers=treasurer, json=request)
    assert email_sender.sent == []
    assert not (await client.get("/api/v1/expense-proofs/mine", headers=member)).json()[0]["is_locked"]


async def test_report_is_already_saved_when_the_email_leaves(client, member, treasurer, setup_data):
    steps = []

    class SpyUnitOfWork(SqlAlchemyUnitOfWork):
        def __init__(self, session: Annotated[AsyncSession, Depends(get_db_session)]):
            super().__init__(session)

        async def commit(self):
            await super().commit()
            steps.append("saved")

    class SpyEmailSender:
        async def send(self, message):
            steps.append("emailed")

    request = await _reportable(client, member, treasurer, setup_data)
    app.dependency_overrides[get_unit_of_work] = SpyUnitOfWork
    app.dependency_overrides[get_email_sender] = SpyEmailSender
    response = await client.post("/api/v1/expense-reports", headers=treasurer, json=request)
    assert response.json()["email_sent"] is True and steps == ["saved", "emailed"]


@pytest.mark.parametrize("amount", ["inf", "nan", "0.001", "1e30", "10000000000"])
async def test_amounts_that_cannot_be_stored_are_refused(client, member, setup_data, amount):
    assert (await submit_expense(client, member, setup_data, amount=amount)).status_code == 422


async def test_new_state_can_be_the_default_one(client, admin):
    created = await client.post(
        "/api/v1/proof-states", headers=admin, json={"name": "Nouveau", "is_default": True}
    )
    assert created.status_code == 201, created.text
    states = (await client.get("/api/v1/proof-states", headers=admin)).json()
    assert [s["name"] for s in states if s["is_default"]] == ["Nouveau"]


async def test_nobody_approves_or_reimburses_their_own_expenses(client, admin, treasurer, setup_data):
    treasurer_id = (await client.get("/api/v1/auth/me", headers=treasurer)).json()["id"]
    admin_id = (await client.get("/api/v1/auth/me", headers=admin)).json()["id"]
    for owner, owner_id, other, other_id in (
        (treasurer, treasurer_id, admin, admin_id),
        (admin, admin_id, treasurer, treasurer_id),  # admins pass every role check, but not this one
    ):
        proof = (await submit_expense(client, owner, setup_data)).json()
        assert proof["reviewed_by_user_id"] is None and proof["reviewed_at"] is None
        url = f"/api/v1/expense-proofs/{proof['id']}"
        assert (await client.put(f"{url}/review", headers=owner, json={"state_id": 2})).status_code == 403

        approved = await client.put(f"{url}/review", headers=other, json={"state_id": 2})
        assert approved.status_code == 200, approved.text
        assert approved.json()["reviewed_by_user_id"] == other_id and approved.json()["reviewed_at"]

        # Once approved, the owner can no longer raise the amount.
        body = {
            "event_id": setup_data["event_id"],
            "occurrence_id": setup_data["occurrence_id"],
            "department_id": setup_data["bar_id"],
            "expense_type_id": setup_data["expense_type_id"],
            "amount": 1000,
            "date": "2026-03-01",
            "description": "Glaçons",
        }
        assert (await client.put(url, headers=owner, json=body)).status_code == 423

        request = {"user_id": owner_id, "occurrence_id": setup_data["occurrence_id"]}
        assert (await client.post("/api/v1/expense-reports", headers=owner, json=request)).status_code == 403
        paid = await client.post("/api/v1/expense-reports", headers=other, json=request)
        assert paid.status_code == 201 and paid.json()["amount"] == 12.5
        mine = (await client.get("/api/v1/expense-proofs/mine", headers=owner)).json()
        assert mine[0]["is_locked"] and mine[0]["reviewed_by_user_id"] == other_id
