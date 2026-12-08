from app.reporting.infrastructure.persistence.sqlalchemy_reporting_read_model import _member_label
from tests.conftest import png_bytes
from tests.test_finance import submit_expense


async def test_budgets_statistics_and_ledger(client, member, treasurer, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    await client.put(
        f"/api/v1/occurrences/{occurrence_id}/department-budgets/{setup_data['bar_id']}",
        headers=treasurer,
        json={"allocated_budget": 100},
    )
    kept = (await submit_expense(client, member, setup_data, amount=40)).json()
    rejected = (await submit_expense(client, member, setup_data, amount=1000)).json()
    await client.put(
        f"/api/v1/expense-proofs/{rejected['id']}/review",
        headers=treasurer,
        json={"state_id": 4, "comment": "Non"},
    )
    deleted = (await submit_expense(client, member, setup_data, amount=7, is_internal=True)).json()
    await client.post(f"/api/v1/expense-proofs/{deleted['id']}/mark-deleted", headers=member)
    income_type = (await client.get("/api/v1/income-types", headers=treasurer)).json()[0]
    await client.post(
        "/api/v1/income-proofs",
        headers=treasurer,
        files={"file": ("c.png", png_bytes(), "image/png")},
        data={
            "event_id": setup_data["event_id"],
            "occurrence_id": occurrence_id,
            "department_id": setup_data["bar_id"],
            "income_type_id": income_type["id"],
            "amount": 25,
            "date": "2026-03-14",
            "description": "Caisse",
        },
    )

    budget = (
        await client.get(f"/api/v1/reporting/occurrences/{occurrence_id}/budget", headers=member)
    ).json()
    bar = next(d for d in budget["departments"] if d["department_id"] == setup_data["bar_id"])
    assert (bar["allocated"], bar["earned"], bar["spent"], bar["balance"], bar["allocated_balance"]) == (
        100,
        25,
        40,
        -15,
        85,
    )
    assert (budget["allocated"], budget["earned"], budget["spent"], budget["balance"]) == (100, 25, 40, -15)

    csv = await client.get(f"/api/v1/reporting/occurrences/{occurrence_id}/budget/csv", headers=treasurer)
    assert "Bar;100.0;25.0;40.0;-15.0;85.0" in csv.text

    items = (
        await client.get(
            f"/api/v1/reporting/occurrences/{occurrence_id}/departments/{setup_data['bar_id']}/budget-items",
            headers=treasurer,
        )
    ).json()
    assert sorted(i["amount"] for i in items) == [-40, -7, 25]  # rejected excluded, deleted flagged
    assert next(i for i in items if i["amount"] == -7)["is_deleted"] is True
    assert next(i for i in items if i["amount"] == 25)["member_label"].startswith("Interne (")
    assert next(i for i in items if i["amount"] == -7)["member_label"].startswith("Interne (")

    seasons = (await client.get("/api/v1/reporting/seasons", headers=member)).json()
    assert seasons == [{"label": "2025-2026", "start_date": "2025-09-01", "end_date": "2026-08-31"}]
    balances = (
        await client.get(
            "/api/v1/reporting/occurrence-balances?start_date=2025-09-01&end_date=2026-08-31", headers=member
        )
    ).json()
    assert balances == [
        {
            "occurrence_id": occurrence_id,
            "event_id": setup_data["event_id"],
            "label": "Festival - 2026",
            "date": "2026-03-14",
            "earned": 25,
            "spent": 40,
            "balance": -15,
        }
    ]
    bad = await client.get(
        "/api/v1/reporting/occurrence-balances?start_date=2026-01-01&end_date=2025-01-01", headers=member
    )
    assert bad.status_code == 422
    assert kept["amount"] == 40


def test_budget_member_label_falls_back_to_email():
    assert _member_label("Ada Admin", "ada@x.test", internal=False) == "Ada Admin"
    assert _member_label("Ada Admin", "ada@x.test", internal=True) == "Interne (Ada Admin)"
    # Imported users have no name until they log in: same fallback as User.display_name.
    assert _member_label("", "new@x.test", internal=True) == "Interne (new@x.test)"
    assert _member_label("  ", "", internal=True) == "Interne"
