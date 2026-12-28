from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.reporting.application.dto.reporting_dto import (
    BudgetItemResponse,
    OccurrenceBalanceResponse,
    OccurrenceBudgetResponse,
    SeasonResponse,
)
from app.reporting.application.queries.get_reports import (
    GetBudgetItemsQuery,
    GetOccurrenceBalancesQuery,
    GetOccurrenceBudgetQuery,
    GetSeasonsQuery,
)
from app.reporting.dependencies import get_reporting_read_model
from app.reporting.domain.report_query import InvalidReportQuery, PeriodQuery
from app.reporting.domain.reporting_read_model import ReportingReadModel

router = APIRouter()

ReadModel = Annotated[ReportingReadModel, Depends(get_reporting_read_model)]


@router.get("/reporting/seasons", response_model=list[SeasonResponse], operation_id="get_seasons")
async def get_seasons(
    _: Annotated[User, Depends(require_permission(Permission.READ_BUDGETS))], read_model: ReadModel
):
    return await GetSeasonsQuery(read_model).execute()


@router.get(
    "/reporting/occurrence-balances",
    response_model=list[OccurrenceBalanceResponse],
    operation_id="get_occurrence_balances",
)
async def get_occurrence_balances(
    start_date: Annotated[date, Query()],
    end_date: Annotated[date, Query()],
    _: Annotated[User, Depends(require_permission(Permission.READ_BUDGETS))],
    read_model: ReadModel,
):
    try:
        query = PeriodQuery(start_date, end_date)
    except InvalidReportQuery as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from error
    return await GetOccurrenceBalancesQuery(read_model).execute(query)


@router.get(
    "/reporting/occurrences/{occurrence_id}/budget",
    response_model=OccurrenceBudgetResponse,
    operation_id="get_occurrence_budget",
)
async def get_occurrence_budget(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_BUDGETS))],
    read_model: ReadModel,
):
    return await GetOccurrenceBudgetQuery(read_model).execute(occurrence_id)


@router.get(
    "/reporting/occurrences/{occurrence_id}/budget/csv",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/csv": {}}}},
    operation_id="export_occurrence_budget_csv",
)
async def export_occurrence_budget_csv(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_BUDGET_DETAILS))],
    read_model: ReadModel,
):
    content = await GetOccurrenceBudgetQuery(read_model).execute_csv(occurrence_id)
    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="budget-{occurrence_id}.csv"'},
    )


@router.get(
    "/reporting/occurrences/{occurrence_id}/departments/{department_id}/budget-items",
    response_model=list[BudgetItemResponse],
    operation_id="get_budget_items",
)
async def get_budget_items(
    occurrence_id: int,
    department_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_BUDGET_DETAILS))],
    read_model: ReadModel,
):
    return await GetBudgetItemsQuery(read_model).execute(occurrence_id, department_id)


@router.get(
    "/reporting/occurrences/{occurrence_id}/general-income-items",
    response_model=list[BudgetItemResponse],
    operation_id="get_general_income_items",
)
async def get_general_income_items(
    occurrence_id: int,
    _: Annotated[User, Depends(require_permission(Permission.READ_BUDGET_DETAILS))],
    read_model: ReadModel,
):
    """Income attached to no department (ticket sales...), newest first."""
    return await GetBudgetItemsQuery(read_model).execute(occurrence_id, None)
