"""Reads a pasted list (or a CSV file's text) of people to invite."""

import re
from dataclasses import dataclass, field

from app.ticketing.domain.models.invitee import normalize_email

MAX_LINES = 5000

# Deliberately simple: one @, something on each side, a dot in the domain, no spaces.
_EMAIL = re.compile(r"^[^@\s;,<>\"]+@[^@\s;,<>\"]+\.[^@\s;,<>\".]+$")
_SEPARATORS = re.compile(r"[;,\t]")
_NAMED_ADDRESS = re.compile(r"^(?P<name>[^<>]*)<(?P<email>[^<>]+)>$")  # as mail clients copy it


@dataclass(frozen=True)
class InviteeRow:
    email: str
    first_name: str = ""
    last_name: str = ""


@dataclass(frozen=True)
class RejectedLine:
    line: int  # 1-based, as an editor shows it
    text: str
    reason: str


@dataclass
class ParsedInvitees:
    rows: list[InviteeRow] = field(default_factory=list)
    rejected: list[RejectedLine] = field(default_factory=list)


def is_valid_email(email: str) -> bool:
    return bool(_EMAIL.match(email))


def parse_invitees(text: str) -> ParsedInvitees:
    """One person per line: `email`, `email;first name;last name`, `first name;last name;email` (separated
    by `;`, `,` or a tab) or `First Last <email>`. A first line without an email is a header and is skipped;
    empty lines are ignored.
    An email already seen higher in the list is rejected as a duplicate."""
    parsed = ParsedInvitees()
    seen: set[str] = set()
    lines = text.splitlines()
    if len(lines) > MAX_LINES:
        parsed.rejected.append(RejectedLine(MAX_LINES + 1, "", f"liste limitée à {MAX_LINES} lignes"))
        lines = lines[:MAX_LINES]
    header_line = _first_line(lines)
    for number, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            continue
        cells = [cell.strip().strip('"').strip() for cell in _SEPARATORS.split(line)]
        email_index = next((i for i, cell in enumerate(cells) if "@" in cell), None)
        if email_index is None:
            if number == header_line:
                continue  # header
            parsed.rejected.append(RejectedLine(number, line, "pas d'adresse email"))
            continue
        names = [cell for i, cell in enumerate(cells) if i != email_index]
        email = cells[email_index]
        named = _NAMED_ADDRESS.match(email)
        if named:
            email = named["email"]
            names = named["name"].strip().strip('"').split(maxsplit=1) + names
        email = normalize_email(email)
        if not is_valid_email(email):
            parsed.rejected.append(RejectedLine(number, line, "adresse invalide"))
            continue
        if email in seen:
            parsed.rejected.append(RejectedLine(number, line, "doublon dans la liste"))
            continue
        seen.add(email)
        parsed.rows.append(
            InviteeRow(email, names[0] if names else "", " ".join(names[1:]) if len(names) > 1 else "")
        )
    return parsed


def _first_line(lines: list[str]) -> int:
    return next((number for number, line in enumerate(lines, start=1) if line.strip()), 0)
