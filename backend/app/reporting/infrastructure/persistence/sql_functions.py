"""Dialect-specific SQL isolated behind custom functions, so the read model runs on SQLite and Postgres."""

from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import FunctionElement
from sqlalchemy.types import Integer


class season_start_year(FunctionElement):  # noqa: N801 (SQL function naming)
    """Year in which the season (September → August) containing the date starts."""

    type = Integer()
    inherit_cache = True
    name = "season_start_year"


@compiles(season_start_year, "sqlite")
def _season_start_year_sqlite(element, compiler, **kw):
    (value,) = list(element.clauses)
    column = compiler.process(value, **kw)
    return (
        f"(CAST(strftime('%Y', {column}) AS INTEGER) - "
        f"CASE WHEN CAST(strftime('%m', {column}) AS INTEGER) < 9 THEN 1 ELSE 0 END)"
    )


@compiles(season_start_year, "postgresql")
def _season_start_year_postgresql(element, compiler, **kw):
    (value,) = list(element.clauses)
    column = compiler.process(value, **kw)
    return (
        f"(CAST(EXTRACT(YEAR FROM {column}) AS INTEGER) - "
        f"CASE WHEN EXTRACT(MONTH FROM {column}) < 9 THEN 1 ELSE 0 END)"
    )
