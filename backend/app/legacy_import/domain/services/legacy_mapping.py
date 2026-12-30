"""Legacy schema (Alembic revision 338838c1da00) → new schema. Pure functions, no I/O.

Ids are kept, so links between rows, and URLs that contain ids, stay valid. Notable differences:
- users: the legacy app stored the Auth0 subject; the new schema references local users (UUID);
- proof states are not imported: proofs are linked to the new app's states with the same name;
- `departments_occurrences` → `department_budgets`; the legacy `attendees.prim` key becomes `id`
  and the HelloAsso attendee hash `attendee_id`; team `-1` (no team) becomes NULL;
- team headcounts are computed by the new app; expense report totals are stored. A report's total
  is the sum of its proofs or, for early reports whose proofs were not linked to them yet, the
  total printed in its PDF.
"""

import json
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from app.legacy_import.domain.models.legacy_import import LegacyReportFile, LegacyTables, TargetRows
from app.shared.domain.clock import utc_now
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.domain.icon_emojis import (
    DEFAULT_DEPARTMENT_EMOJI,
    DEFAULT_TYPE_EMOJI,
    emoji_for_icon,
)
from app.shared.domain.money import ZERO, to_cents

REQUIRED_TABLES = (
    "events",
    "event_occurrences",
    "departments",
    "expense_types",
    "income_types",
    "expense_proof_states",
    "expense_proofs",
    "income_proofs",
)
_MAX_LISTED_ERRORS = 10


def referenced_user_subs(tables: LegacyTables) -> set[str]:
    """Every non-empty legacy user id (Auth0 subject) the rows reference."""
    columns = {
        "expense_proofs": ("user_id",),
        "income_proofs": ("user_id",),
        "expense_reports": ("user_id",),
        "departments_occurrences": ("chief_user_id", "deputy_chief_user_id", "deputy_chief_2_user_id"),
    }
    return {
        row[column]
        for table, names in columns.items()
        for row in tables.get(table, [])
        for column in names
        if row.get(column)
    }


def map_legacy_tables(
    tables: LegacyTables,
    user_ids: dict[str, uuid.UUID],
    state_ids_by_name: dict[str, int],
    report_files: dict[int, LegacyReportFile],
) -> TargetRows:
    """Rows to insert, by new table name, in an order that satisfies foreign keys.

    Raises BusinessRuleViolation, listing the offending rows, when legacy rows miss a value the new
    schema requires or reference a proof state the new app does not have."""
    missing = [table for table in REQUIRED_TABLES if table not in tables]
    if missing:
        raise BusinessRuleViolation(
            "Sauvegarde incomplète ou d'une autre application : tables absentes " + ", ".join(missing)
        )
    return _Mapper(tables, user_ids, state_ids_by_name, report_files).run()


class _Mapper:
    def __init__(
        self,
        tables: LegacyTables,
        user_ids: dict[str, uuid.UUID],
        state_ids_by_name: dict[str, int],
        report_files: dict[int, LegacyReportFile],
    ):
        self._tables = tables
        self._user_ids = user_ids
        self._state_ids_by_name = state_ids_by_name
        self._report_files = report_files
        self._errors: list[str] = []

    def _rows(self, table: str) -> list[dict[str, Any]]:
        return sorted(self._tables.get(table, []), key=lambda row: row.get("id") or row.get("prim") or 0)

    def run(self) -> TargetRows:
        state_ids = self._state_ids()
        teams = self._rows("attendee_teams")
        team_ids = {row["id"] for row in teams}
        result: TargetRows = {
            "departments": [
                {
                    "id": row["id"],
                    "name": row["name"] or f"Pôle {row['id']}",
                    "emoji": emoji_for_icon(row["icon"], DEFAULT_DEPARTMENT_EMOJI),
                }
                for row in self._rows("departments")
            ],
            "events": [
                {"id": row["id"], "name": row["name"], "emoji": row["emoji"]} for row in self._rows("events")
            ],
            "expense_types": self._types("expense_types"),
            "income_types": self._types("income_types"),
            "event_editions": [self._edition(row) for row in self._rows("event_occurrences")],
            "department_budgets": [self._budget(row) for row in self._rows("departments_occurrences")],
            "attendee_teams": [
                {
                    "id": row["id"],
                    "edition_id": row["occurrence_id"],
                    "name": row["name"] or f"Équipe {row['id']}",
                    "color": row["color"] or "#3b82f6",
                }
                for row in teams
            ],
            "attendees": [
                {
                    "id": row["prim"],
                    "attendee_id": row["id"],
                    "edition_id": row["occurrence_id"],
                    "is_staff": bool(row["is_staff"]),
                    "team_id": row["team_id"] if row["team_id"] in team_ids else None,
                }
                for row in self._rows("attendees")
            ],
            "expense_reports": self._reports(),
            "expense_proofs": [self._expense_proof(row, state_ids) for row in self._rows("expense_proofs")],
            "income_proofs": [self._income_proof(row) for row in self._rows("income_proofs")],
            "surveys": [self._survey(row) for row in self._rows("surveys")],
            "survey_responses": [
                {
                    "id": row["id"],
                    "survey_id": row["survey_id"],
                    "attendee_id": row["attendee_id"],
                    "answers": _json(row["answers"]),
                    "created_at": _timestamp(row.get("created_at")),
                    "updated_at": _timestamp(row.get("updated_at")),
                }
                for row in self._rows("survey_responses")
            ],
        }
        if self._errors:
            listed = self._errors[:_MAX_LISTED_ERRORS]
            more = len(self._errors) - len(listed)
            raise BusinessRuleViolation(
                "Import impossible : " + " ; ".join(listed) + (f" (et {more} autres)" if more > 0 else "")
            )
        return result

    # ── Reference data ────────────────────────────────────
    def _types(self, table: str) -> list[dict[str, Any]]:
        return [
            {
                "id": row["id"],
                "name": row["name"] or f"Type {row['id']}",
                "emoji": emoji_for_icon(row["icon"], DEFAULT_TYPE_EMOJI),
            }
            for row in self._rows(table)
        ]

    def _state_ids(self) -> dict[int, int]:
        """Legacy proof state id → id of the new app's state with the same name."""
        state_ids: dict[int, int] = {}
        for row in self._rows("expense_proof_states"):
            target = self._state_ids_by_name.get(row["name"])
            if target is None:
                self._errors.append(
                    f"l'état de justificatif « {row['name']} » n'existe pas dans la nouvelle application "
                    "(créez-le dans Configuration → Données comptables)"
                )
            else:
                state_ids[row["id"]] = target
        return state_ids

    # ── Events and departments ────────────────────────────
    def _edition(self, row: dict[str, Any]) -> dict[str, Any]:
        label = f"édition {row['id']}"
        slugs = _json(row.get("helloasso_slug")) if row.get("helloasso_slug") else []
        return {
            "id": row["id"],
            "event_id": self._required(row, "event_id", label),
            "name": row["name"] or str(row["date"]),
            "date": _date(self._required(row, "date", label)),
            "helloasso_slugs": [slugs] if isinstance(slugs, str) else list(slugs or []),
            "attendance_limit": row.get("attendance_limit") or 0,
            "ticket_price": to_cents(row.get("ticket_price") or 0),
            "budget_security_margin_percent": row.get("budget_security_margin_as_percent") or 0,
            "is_deleted": bool(row.get("marked_as_deleted")),
        }

    def _budget(self, row: dict[str, Any]) -> dict[str, Any]:
        label = f"budget de pôle {row['id']}"
        return {
            "id": row["id"],
            "department_id": self._required(row, "department_id", label),
            "edition_id": self._required(row, "occurrence_id", label),
            "allocated_budget": to_cents(row.get("allocated_budget") or 0),
            "chief_user_id": self._optional_user(row.get("chief_user_id")),
            "deputy_chief_user_id": self._optional_user(row.get("deputy_chief_user_id")),
            "deputy_chief_2_user_id": self._optional_user(row.get("deputy_chief_2_user_id")),
        }

    # ── Finance ───────────────────────────────────────────
    def _reports(self) -> list[dict[str, Any]]:
        totals: dict[int, Decimal] = defaultdict(lambda: ZERO)
        for proof in self._tables.get("expense_proofs", []):
            if proof.get("report_id") is not None:
                totals[proof["report_id"]] += to_cents(proof.get("amount") or 0)
        rows = []
        for row in self._rows("expense_reports"):
            file = self._report_files.get(row["id"])
            total = totals[row["id"]] if row["id"] in totals else (file.total if file else None)
            rows.append(
                {
                    "id": row["id"],
                    "user_id": self._user(row.get("user_id"), f"note de frais {row['id']}"),
                    "edition_id": row["occurrence_id"],
                    "created_at": _timestamp(row["date"]),
                    "total_amount": total or ZERO,
                    "pdf_filename": file.filename if file else "",
                }
            )
        return rows

    def _proof(self, row: dict[str, Any], label: str) -> dict[str, Any]:
        return {
            "id": row["id"],
            "user_id": self._user(row.get("user_id"), label),
            "event_id": self._required(row, "event_id", label),
            "edition_id": self._required(row, "occurrence_id", label),
            "department_id": self._required(row, "department_id", label),
            "amount": to_cents(self._required(row, "amount", label) or 0),
            "date": _date(self._required(row, "date", label)),
            "description": row.get("description") or "",
            "is_deleted": bool(row.get("marked_as_deleted")),
            "upload_folder": row["upload_folder"],
            "filename": row["filename"],
            "page_count": row.get("upload_page_count") or 0,
        }

    def _expense_proof(self, row: dict[str, Any], state_ids: dict[int, int]) -> dict[str, Any]:
        label = f"dépense {row['id']}"
        state_id = state_ids.get(row["state_id"])
        legacy_state_ids = {state["id"] for state in self._tables["expense_proof_states"]}
        if row["state_id"] not in legacy_state_ids:  # a known state without match is reported once
            self._errors.append(f"{label} : état {row['state_id']} inconnu")
        return {
            **self._proof(row, label),
            "expense_type_id": self._required(row, "expense_type_id", label),
            "state_id": state_id,
            "report_id": row.get("report_id"),
            "comment": row.get("comment") or "",
            "is_internal": bool(row.get("is_internal")),
        }

    def _income_proof(self, row: dict[str, Any]) -> dict[str, Any]:
        label = f"recette {row['id']}"
        return {**self._proof(row, label), "income_type_id": self._required(row, "income_type_id", label)}

    # ── Surveys ───────────────────────────────────────────
    def _survey(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "slug": row["slug"],
            "title": row["title"],
            "definition": _json(row["definition"]),
            "edition_id": row["occurrence_id"],
            "answers_locked": bool(row.get("answers_locked")),
            "is_deleted": bool(row.get("marked_as_deleted")),
            "created_at": _timestamp(row.get("created_at")),
            "updated_at": _timestamp(row.get("updated_at")),
        }

    # ── Helpers ───────────────────────────────────────────
    def _required(self, row: dict[str, Any], column: str, label: str) -> Any:
        value = row.get(column)
        if value is None:
            self._errors.append(f"{label} : {column} manquant")
        return value

    def _user(self, sub: str | None, label: str) -> uuid.UUID | None:
        if not sub:
            self._errors.append(f"{label} : utilisateur manquant")
            return None
        return self._user_ids[sub]

    def _optional_user(self, sub: str | None) -> uuid.UUID | None:
        return self._user_ids.get(sub) if sub else None


def _json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _date(value: Any) -> date | None:
    return date.fromisoformat(value) if isinstance(value, str) else value


def _timestamp(value: Any) -> datetime:
    """Naive UTC, like the new schema stores it. Missing → now."""
    if not value:
        return utc_now()
    parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed
