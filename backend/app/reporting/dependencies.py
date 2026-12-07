from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.reporting.domain.reporting_read_model import ReportingReadModel
from app.reporting.infrastructure.persistence.sqlalchemy_reporting_read_model import (
    SqlAlchemyReportingReadModel,
)
from app.shared.dependencies import get_db_session


async def get_reporting_read_model(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReportingReadModel:
    return SqlAlchemyReportingReadModel(session)
