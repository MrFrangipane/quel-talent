"""The finance rules alone: no database, no HTTP."""

import uuid
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.finance.domain.models.actor import Actor
from app.finance.domain.models.expense_report import (
    EditionLabel,
    ExpenseReport,
    Member,
    proofs_to_reimburse,
    total_amount,
)
from app.finance.domain.models.proof import ExpenseProof, StoredFile
from app.finance.domain.models.proof_state import ProofState, ProofStates
from app.shared.domain.errors import BusinessRuleViolation, PermissionDenied, ResourceLocked
from app.shared.domain.money import to_cents

PENDING, VALIDATED, PAID, REJECTED = 1, 2, 3, 4
STATES = ProofStates(
    [
        ProofState("En attente", id=PENDING, is_default=True, editable_by_owner=True),
        ProofState("Validé", id=VALIDATED, valid_for_report=True),
        ProofState("Payé", id=PAID, valid_for_report=True, mark_as_paid=True, allow_manual_assignation=False),
        ProofState("Rejeté", id=REJECTED, require_comment=True, editable_by_owner=True),
    ]
)
OWNER = Actor(uuid.uuid4(), is_manager=False)
STRANGER = Actor(uuid.uuid4(), is_manager=False)
TREASURER = Actor(uuid.uuid4(), is_manager=True)
OWNING_TREASURER = Actor(OWNER.user_id, is_manager=True)


def expense(state_id=PENDING, amount="12.50", **fields) -> ExpenseProof:
    return ExpenseProof(
        **{
            "user_id": OWNER.user_id,
            "event_id": 1,
            "edition_id": 1,
            "department_id": 1,
            "expense_type_id": 1,
            "amount": Decimal(amount),
            "date": date(2026, 3, 1),
            "description": "Glaçons",
            "file": StoredFile("folder", "ticket.png", 1),
            "state_id": state_id,
            "id": 1,
        }
        | fields
    )


def edit(proof: ExpenseProof, actor: Actor) -> None:
    proof.edit(
        actor,
        STATES,
        event_id=1,
        edition_id=2,
        department_id=3,
        expense_type_id=4,
        amount=Decimal("20.00"),
        date=date(2026, 3, 2),
        description=" Câbles ",
        is_internal=False,
    )


@pytest.mark.parametrize(
    ("actor", "state_id", "report_id", "error"),
    [
        (OWNER, PENDING, None, None),
        (OWNER, REJECTED, None, None),
        (OWNER, VALIDATED, None, ResourceLocked),
        (STRANGER, PENDING, None, PermissionDenied),
        (TREASURER, VALIDATED, None, None),
        (TREASURER, PAID, 7, ResourceLocked),
        (OWNING_TREASURER, PENDING, None, None),
        (OWNING_TREASURER, VALIDATED, None, ResourceLocked),
    ],
)
def test_who_may_edit_or_delete(actor, state_id, report_id, error):
    for change in (lambda proof: edit(proof, actor), lambda proof: proof.set_deleted(True, actor, STATES)):
        proof = expense(state_id, report_id=report_id)
        if error is None:
            change(proof)
        else:
            with pytest.raises(error):
                change(proof)
            assert proof == expense(state_id, report_id=report_id, file=proof.file)  # untouched


def test_edit_by_the_owner_goes_back_to_review():
    by_owner, by_treasurer = expense(REJECTED), expense(REJECTED)
    edit(by_owner, OWNER)
    edit(by_treasurer, TREASURER)
    assert (by_owner.state_id, by_treasurer.state_id) == (PENDING, REJECTED)
    assert by_owner.description == "Câbles" and by_owner.department_id == 3


def test_review():
    proof = expense()
    for state_id, comment in ((PAID, "ok"), (REJECTED, "  "), (99, "ok")):
        with pytest.raises(BusinessRuleViolation):
            proof.review(TREASURER, state_id, comment, STATES)
    assert proof.reviewed_by_user_id is None and proof.reviewed_at is None
    proof.review(TREASURER, REJECTED, " Illisible ", STATES)
    assert (proof.state_id, proof.comment) == (REJECTED, "Illisible")
    assert proof.reviewed_by_user_id == TREASURER.user_id and proof.reviewed_at is not None
    with pytest.raises(ResourceLocked):
        expense(PAID, report_id=7).review(TREASURER, PENDING, "", STATES)


def test_nobody_reviews_their_own_proof():
    for state_id in (PENDING, VALIDATED, REJECTED):
        proof = expense()
        with pytest.raises(PermissionDenied):
            proof.review(OWNING_TREASURER, state_id, "ok", STATES)
        assert proof == expense()  # untouched


def test_a_treasurer_fixing_their_own_proof_sends_it_back_to_review():
    proof = expense()
    proof.review(TREASURER, REJECTED, "Montant faux", STATES)
    edit(proof, OWNING_TREASURER)
    assert proof.state_id == PENDING
    assert proof.reviewed_by_user_id is None and proof.reviewed_at is None


def test_proofs_to_reimburse():
    late = expense(VALIDATED, "0.20", id=2, date=date(2026, 3, 9))
    early = expense(VALIDATED, "0.10", id=3)
    others = [
        expense(PENDING),
        expense(PAID),
        expense(VALIDATED, is_internal=True),
        expense(VALIDATED, is_deleted=True),
        expense(VALIDATED, report_id=7),
    ]
    selected = proofs_to_reimburse([late, *others, early], STATES)
    assert selected == [early, late]
    assert total_amount(selected) == Decimal("0.30")  # exactly

    early.reimburse(8, STATES.paid)
    assert early.is_locked and early.state_id == PAID
    with pytest.raises(BusinessRuleViolation):
        proofs_to_reimburse(others, STATES)


def test_state_roles():
    assert (STATES.initial.id, STATES.paid.id) == (PENDING, PAID)
    assert ProofStates([ProofState("Seul", id=9)]).initial.id == 9
    for role in ("initial", "paid"):
        with pytest.raises(BusinessRuleViolation):
            getattr(ProofStates([]), role)
    with pytest.raises(BusinessRuleViolation):
        STATES[PENDING].check_default_kept(False)


def test_report_names():
    # Stored in UTC, one hour behind France in winter.
    report = ExpenseReport(OWNER.user_id, 1, datetime(2026, 3, 14, 15, 9, 26), id=12)
    member, label = Member(OWNER.user_id, "m@x.fr", "Mona", "Membre"), EditionLabel(1, "Festival", "2026")
    assert report.pdf_name(member, label) == (
        "Note de Frais 0012-Festival-2026-Mona Membre-20260314160926.pdf"
    )
    assert report.money_transfer_label(member, label) == "NdF 12: Festival 2026 - Mona Membre"


@pytest.mark.parametrize(("value", "cents"), [(2.675, "2.68"), (0.1 + 0.2, "0.30"), ("13119.42", "13119.42")])
def test_to_cents(value, cents):
    assert to_cents(value) == Decimal(cents)
