import csv
import io

from app.reporting.application.dto.reporting_dto import (
    BudgetItemResponse,
    DepartmentBalanceResponse,
    EditionBalanceResponse,
    EditionBudgetResponse,
    SeasonResponse,
)
from app.reporting.domain.report_query import PeriodQuery
from app.reporting.domain.reporting_read_model import ReportingReadModel


class GetSeasonsQuery:
    def __init__(self, read_model: ReportingReadModel):
        self._read_model = read_model

    async def execute(self) -> list[SeasonResponse]:
        return [
            SeasonResponse(label=s.label, start_date=s.start_date, end_date=s.end_date)
            for s in await self._read_model.get_seasons()
        ]


class GetEditionBalancesQuery:
    def __init__(self, read_model: ReportingReadModel):
        self._read_model = read_model

    async def execute(self, query: PeriodQuery) -> list[EditionBalanceResponse]:
        return [
            EditionBalanceResponse(
                edition_id=b.edition_id,
                event_id=b.event_id,
                label=f"{b.event_name} - {b.edition_name}",
                date=b.date,
                earned=b.earned,
                spent=b.spent,
                balance=b.balance,
            )
            for b in await self._read_model.get_edition_balances(query)
        ]


class GetEditionBudgetQuery:
    def __init__(self, read_model: ReportingReadModel):
        self._read_model = read_model

    async def execute(self, edition_id: int) -> EditionBudgetResponse:
        budget = await self._read_model.get_edition_budget(edition_id)
        return EditionBudgetResponse(
            edition_id=budget.edition_id,
            allocated=budget.allocated,
            earned=budget.earned,
            general_earned=budget.general_earned,
            spent=budget.spent,
            balance=budget.balance,
            departments=[
                DepartmentBalanceResponse(
                    department_id=d.department_id,
                    name=d.name,
                    emoji=d.emoji,
                    allocated=d.allocated,
                    earned=d.earned,
                    spent=d.spent,
                    balance=d.balance,
                    allocated_balance=d.allocated_balance,
                )
                for d in budget.departments
            ],
        )

    async def execute_csv(self, edition_id: int) -> str:
        budget = await self.execute(edition_id)
        buffer = io.StringIO()
        buffer.write("﻿")
        writer = csv.writer(buffer, delimiter=";")
        writer.writerow(["pole", "alloue", "recettes", "depenses", "solde", "reste_alloue"])
        for d in budget.departments:
            writer.writerow(
                [d.name, *map(float, (d.allocated, d.earned, d.spent, d.balance, d.allocated_balance))]
            )
        general = float(budget.general_earned)
        writer.writerow(["RECETTES GENERALES", "", general, "", general, ""])
        totals = (budget.allocated, budget.earned, budget.spent, budget.balance)
        writer.writerow(["TOTAL", *map(float, totals), ""])
        return buffer.getvalue()


class GetBudgetItemsQuery:
    def __init__(self, read_model: ReportingReadModel):
        self._read_model = read_model

    async def execute(self, edition_id: int, department_id: int | None) -> list[BudgetItemResponse]:
        return [
            BudgetItemResponse(
                date=i.date,
                member_label=i.member_label,
                description=i.description,
                amount=i.amount,
                is_deleted=i.is_deleted,
                expense_proof_id=i.expense_proof_id,
                income_proof_id=i.income_proof_id,
            )
            for i in await self._read_model.get_budget_items(edition_id, department_id)
        ]
