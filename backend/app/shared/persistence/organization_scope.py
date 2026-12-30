"""Keeps the data of each organization apart, in one place: repositories never filter on the organization.

A session works for one organization, set by `enter_organization` (see `require_permission`). From then on:
- every ORM query, update and delete only sees that organization's rows;
- new rows belong to it, and can only point to its rows and to its members.

Without an organization, a query on such a table raises rather than returning everyone's data. What really is
for every organization (the background sender, public links) says so with `every_organization`."""

from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import ForeignKey, Integer, Table, TextClause, event, inspect, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, ORMExecuteState, Session, mapped_column, with_loader_criteria
from sqlalchemy.sql import visitors

from app.shared.domain.errors import NotFound

_KEY = "organization_id"
_EVERY = "every organization"
_MEMBERSHIPS = "memberships"
_REFERENCES_PER_QUERY = 500


class OrganizationScopeError(RuntimeError):
    """A bug: data was used without saying whose it is."""


class OrganizationOwned:
    """Mixin of every table whose rows belong to an organization."""

    organization_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organizations.id"), nullable=False, index=True
    )


def enter_organization(session: AsyncSession, organization_id: int) -> None:
    """From now on, the session only works for this organization."""
    current = session.info.get(_KEY)
    if current not in (None, organization_id):
        raise OrganizationScopeError(f"Already working for organization {current}")
    session.info[_KEY] = organization_id


def current_organization_id(session: AsyncSession) -> int:
    organization_id = session.info.get(_KEY)
    if not isinstance(organization_id, int):
        raise OrganizationScopeError("No organization is set for this session")
    return organization_id


@contextmanager
def every_organization(session: AsyncSession) -> Iterator[None]:
    """Within it, the session sees every organization's rows. Read columns rather than whole objects: the
    objects would stay in the session, so they are taken out of it on the way out."""
    previous = session.info.get(_KEY)
    session.info[_KEY] = _EVERY
    try:
        yield
    finally:
        session.info[_KEY] = previous
        for item in list(session.identity_map.values()):
            if isinstance(item, OrganizationOwned) and item.organization_id != previous:
                session.expunge(item)


def owned_tables(tables: dict[str, Table]) -> set[Table]:
    return {table for table in tables.values() if _is_owned(table)}


def _is_owned(table: Any) -> bool:
    return isinstance(table, Table) and _KEY in table.c


def _uses_owned_tables(statement: Any) -> bool:
    return any(
        _is_owned(element) or _is_owned(getattr(element, "table", None))
        for element in visitors.iterate(statement)
    )


@event.listens_for(Session, "do_orm_execute")
def _filter_on_organization(state: ORMExecuteState) -> None:
    organization_id = state.session.info.get(_KEY)
    if organization_id == _EVERY or state.is_column_load or state.is_relationship_load:
        return  # those loads are for an object the session already has
    if organization_id is None:
        if isinstance(state.statement, TextClause) or _uses_owned_tables(state.statement):
            raise OrganizationScopeError(f"No organization is set for this query: {state.statement}")
        return
    if not state.is_orm_statement or state.is_insert:
        # Those would escape the filter below.
        if isinstance(state.statement, TextClause) or _uses_owned_tables(state.statement):
            raise OrganizationScopeError(f"Only ORM queries are filtered: {state.statement}")
        return
    state.statement = state.statement.options(
        with_loader_criteria(
            OrganizationOwned, lambda cls: cls.organization_id == organization_id, include_aliases=True
        )
    )


@event.listens_for(Session, "before_flush")
def _check_written_rows(session: Session, *_: object) -> None:
    written = (*session.new, *session.dirty, *session.deleted)
    rows = [row for row in written if isinstance(row, OrganizationOwned)]
    organization_id = session.info.get(_KEY)
    if not rows or organization_id == _EVERY:
        return
    if organization_id is None:
        raise OrganizationScopeError(f"No organization is set to write {rows[0]!r}")
    for row in rows:
        if row.organization_id is None:
            row.organization_id = organization_id
        if row.organization_id != organization_id:
            raise OrganizationScopeError(f"{row!r} belongs to another organization")
    _check_references(session, [row for row in rows if row not in session.deleted], organization_id)


def _check_references(session: Session, rows: list[OrganizationOwned], organization_id: int) -> None:
    """The ids a request gives (a department, a volunteer, a chief...) must be of the organization: a foreign
    key alone accepts those of any."""
    referenced: dict[Table, set[Any]] = defaultdict(set)
    for row in rows:
        state = inspect(row)
        if state.mapper.local_table.name == _MEMBERSHIPS:
            continue  # this is what makes someone a member
        for foreign_key in state.mapper.local_table.foreign_keys:
            if foreign_key.parent.name == _KEY:
                continue
            attribute = state.mapper.get_property_by_column(foreign_key.parent).key
            added = state.attrs[attribute].history.added or ()
            referenced[foreign_key.column.table].update(value for value in added if value is not None)

    connection = session.connection()
    for table, ids in referenced.items():
        if table.name == "users":
            memberships = table.metadata.tables[_MEMBERSHIPS]
            key, owner = memberships.c.user_id, memberships.c.organization_id
        elif _is_owned(table):
            key, owner = next(iter(table.primary_key.columns)), table.c[_KEY]
        else:
            continue
        left = list(ids)
        for start in range(0, len(left), _REFERENCES_PER_QUERY):
            wanted = left[start : start + _REFERENCES_PER_QUERY]
            found = connection.scalars(select(key).where(key.in_(wanted), owner == organization_id)).all()
            if len(found) != len(wanted):
                raise NotFound(f"Reference to {table.name} not found")
