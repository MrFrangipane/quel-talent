"""Reads the rows of a plain-text `pg_dump --inserts` / `--column-inserts` dump, without a database.

Only `INSERT INTO <schema>.<table> (<columns>) VALUES (<values>);` statements are read; every other
statement (DDL, `SET`, `\\restrict`…) is skipped. Values come back as Python values: `NULL` → None,
`true`/`false` → bool, numbers → int/float, quoted literals → str (JSON, dates and timestamps
are left as text for the caller to interpret).
"""

import re
from typing import Any

from app.shared.domain.errors import BusinessRuleViolation

_INSERT = re.compile(
    r"INSERT INTO\s+(?:(?:\"?\w+\"?)\.)?\"?(\w+)\"?\s*\(([^)]*)\)\s*VALUES\s*\(", re.IGNORECASE
)
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
_KEYWORD = re.compile(r"[A-Za-z_]+")
_CAST = re.compile(r"::[\w ]+(?:\[\])?")


def parse_pg_dump_inserts(sql: str) -> dict[str, list[dict[str, Any]]]:
    """Rows of every table found in the dump, keyed by table name (without schema)."""
    tables: dict[str, list[dict[str, Any]]] = {}
    position = 0
    while (match := _INSERT.search(sql, position)) is not None:
        table = match.group(1)
        columns = [column.strip().strip('"') for column in match.group(2).split(",")]
        values, position = _parse_values(sql, match.end(), table)
        if len(values) != len(columns):
            raise BusinessRuleViolation(
                f"Sauvegarde illisible : {len(values)} valeurs pour {len(columns)} colonnes dans {table}"
            )
        tables.setdefault(table, []).append(dict(zip(columns, values, strict=True)))
    return tables


def _parse_values(sql: str, position: int, table: str) -> tuple[list[Any], int]:
    """Parse `v1, v2, …)` starting at `position` (just after the opening parenthesis)."""
    values: list[Any] = []
    while True:
        position = _skip_spaces(sql, position)
        value, position = _parse_value(sql, position, table)
        values.append(value)
        position = _skip_spaces(sql, position)
        if (cast := _CAST.match(sql, position)) is not None:
            position = _skip_spaces(sql, cast.end())
        if position >= len(sql):
            break
        if sql[position] == ",":
            position += 1
        elif sql[position] == ")":
            return values, position + 1
        else:
            break
    raise BusinessRuleViolation(
        f"Sauvegarde illisible : valeur inattendue dans {table} (position {position})"
    )


def _parse_value(sql: str, position: int, table: str) -> tuple[Any, int]:
    if sql.startswith("'", position):
        return _parse_string(sql, position + 1, escapes=False, table=table)
    if sql[position : position + 2] in ("E'", "e'"):
        return _parse_string(sql, position + 2, escapes=True, table=table)
    if (number := _NUMBER.match(sql, position)) is not None:
        text = number.group(0)
        is_integer = not any(char in text for char in ".eE")
        return (int(text) if is_integer else float(text)), number.end()
    if (keyword := _KEYWORD.match(sql, position)) is not None:
        word = keyword.group(0).lower()
        if word in ("null", "true", "false"):
            return {"null": None, "true": True, "false": False}[word], keyword.end()
    raise BusinessRuleViolation(
        f"Sauvegarde illisible : valeur inattendue dans {table} (position {position})"
    )


_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "\\": "\\", "'": "'"}


def _parse_string(sql: str, position: int, escapes: bool, table: str) -> tuple[str, int]:
    """A quoted literal: `''` is a quote; with `escapes` (E'…'), backslash sequences are decoded."""
    parts: list[str] = []
    start = position
    while position < len(sql):
        char = sql[position]
        if char == "'":
            if sql.startswith("'", position + 1):
                parts.append(sql[start : position + 1])
                position += 2
                start = position
                continue
            parts.append(sql[start:position])
            return "".join(parts), position + 1
        if escapes and char == "\\" and position + 1 < len(sql):
            parts.append(sql[start:position])
            parts.append(_ESCAPES.get(sql[position + 1], sql[position + 1]))
            position += 2
            start = position
            continue
        position += 1
    raise BusinessRuleViolation(f"Sauvegarde illisible : texte non terminé dans {table}")


def _skip_spaces(sql: str, position: int) -> int:
    while position < len(sql) and sql[position].isspace():
        position += 1
    return position
