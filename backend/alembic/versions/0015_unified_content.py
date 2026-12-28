# ruff: noqa: E501 (the MJML lines)
"""unified content

One sheet for the edition (`edition_contents`, from its mail theme) and for each team (`attendee_teams`), with
fields chosen by the edition (`content_fields`, from the details of its teams). A template becomes the whole
email: those written for the former layout get its header, colors and text styles.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-28 21:00:00.000000
"""

import json
import re
import unicodedata
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.config import settings

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_RESERVED_KEYS = {
    "id", "name", "date", "color", "secondary_color", "background_color", "text_color", "banner", "logo",
    "description", "details", "clear", "copy", "fromkeys", "get", "items", "keys", "pop", "popitem",
    "setdefault", "update", "values",
    "and", "or", "not", "in", "is", "if", "else", "true", "false", "none",
}  # fmt: skip


def upgrade() -> None:
    op.create_table(
        "content_fields",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["occurrence_id"], ["event_occurrences.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("occurrence_id", "scope", "key", name="uq_content_fields_occurrence_scope_key"),
    )
    op.create_index("ix_content_fields_occurrence_id", "content_fields", ["occurrence_id"])
    op.create_table(
        "edition_contents",
        sa.Column("occurrence_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        *(
            sa.Column(name, sa.String(length=32), server_default="", nullable=False)
            for name in ("color", "secondary_color", "background_color", "text_color")
        ),
        sa.Column("banner_url", sa.String(length=2000), server_default="", nullable=False),
        sa.Column("logo_url", sa.String(length=2000), server_default="", nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("field_values", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(["occurrence_id"], ["event_occurrences.id"]),
        sa.PrimaryKeyConstraint("occurrence_id"),
    )
    with op.batch_alter_table("attendee_teams") as batch:
        batch.add_column(
            sa.Column("background_color", sa.String(length=32), server_default="", nullable=False)
        )
        batch.add_column(sa.Column("text_color", sa.String(length=32), server_default="", nullable=False))
        batch.add_column(sa.Column("logo_url", sa.String(length=2000), server_default="", nullable=False))
        batch.add_column(sa.Column("field_values", sa.JSON(), server_default="{}", nullable=False))
    with op.batch_alter_table("mail_templates") as batch:
        batch.add_column(sa.Column("preview_scope", sa.String(length=16), nullable=True))

    connection = op.get_bind()
    _details_to_fields(connection)
    connection.execute(
        sa.text(
            "UPDATE attendee_teams SET"
            " logo_url = CASE WHEN banner_url = '' THEN '' ELSE image_url END,"
            " banner_url = CASE WHEN banner_url = '' THEN image_url ELSE banner_url END"
        )
    )
    _themes_to_editions(connection)
    _templates_to_whole_emails(connection)

    op.drop_table("mail_themes")
    with op.batch_alter_table("attendee_teams") as batch:
        batch.drop_column("image_url")
        batch.drop_column("details")
    with op.batch_alter_table("mail_templates") as batch:
        batch.drop_column("look")


def _json(value: object) -> object:
    return json.loads(value) if isinstance(value, str) else value


# ── Teams ─────────────────────────────────────────────────


def _new_key(label: str, taken: set[str]) -> str:
    plain = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")[:40].rstrip("_") or "champ"
    if base[0].isdigit():
        base = f"champ_{base}"
    key, number = base, 2
    while key in taken | _RESERVED_KEYS:
        key, number = f"{base}_{number}", number + 1
    return key


def _details_to_fields(connection: sa.Connection) -> None:
    """Each label used by a team of an edition becomes a field of all its teams."""
    teams = sa.table(
        "attendee_teams",
        sa.column("id", sa.Integer),
        sa.column("occurrence_id", sa.Integer),
        sa.column("details", sa.JSON),
        sa.column("field_values", sa.JSON),
    )
    fields: dict[int, dict[str, dict]] = {}  # occurrence, lowercase label
    rows = connection.execute(
        sa.select(teams.c.id, teams.c.occurrence_id, teams.c.details).order_by(teams.c.id)
    ).all()
    for team_id, occurrence_id, details in rows:
        known = fields.setdefault(occurrence_id, {})
        values: dict[str, str] = {}
        for detail in _json(details) or []:
            label, value = detail["label"].strip(), detail["value"]
            field = known.get(label.lower())
            if field is None:
                key = _new_key(label, {f["key"] for f in known.values()})
                field = {"key": key, "label": label[:100], "type": "text", "position": len(known)}
                known[label.lower()] = field
            # The same label twice on a team: both values are kept.
            values[field["key"]] = "\n".join(filter(None, (values.get(field["key"]), value)))
            if "\n" in values[field["key"]] or len(values[field["key"]]) > 100:
                field["type"] = "long_text"
        if values:
            connection.execute(teams.update().where(teams.c.id == team_id).values(field_values=values))
    table = sa.table(
        "content_fields",
        *(sa.column(name) for name in ("occurrence_id", "scope", "key", "label", "type", "position")),
    )
    for occurrence_id, known in fields.items():
        for field in known.values():
            connection.execute(table.insert().values(occurrence_id=occurrence_id, scope="team", **field))


# ── Edition ───────────────────────────────────────────────


def _themes_to_editions(connection: sa.Connection) -> None:
    connection.execute(
        sa.text(
            "INSERT INTO edition_contents (occurrence_id, name, color, secondary_color, background_color,"
            " text_color, banner_url, logo_url)"
            " SELECT t.occurrence_id, SUBSTR(e.name || ' ' || o.name, 1, 255), t.accent_color, t.page_color,"
            " t.content_color, t.text_color,"
            " CASE WHEN t.wide_logo THEN t.logo_url ELSE '' END,"
            " CASE WHEN t.wide_logo THEN '' ELSE t.logo_url END"
            " FROM mail_themes t JOIN event_occurrences o ON o.id = t.occurrence_id"
            " JOIN events e ON e.id = o.event_id"
        )
    )


# ── Templates ─────────────────────────────────────────────

_ACCENT = "edition.color or '#db2777'"
_PAGE = "edition.secondary_color or '#f4f4f5'"
_CONTENT = "edition.background_color or '#ffffff'"
_TEXT = "edition.text_color or '#18181b'"

_JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.DOTALL)
_ONE_EXPRESSION = re.compile(r"\{\{((?:(?!\}\}|\{\{).)*)\}\}", re.DOTALL)


def _grouped(expression: str) -> str:
    return f"({expression})" if " " in expression or "|" in expression else expression


def _rename_variables(source: str, colors: dict[str, str]) -> str:
    replacements = [
        (r"\btheme\.accent_text_color\b", f"({_grouped(colors['accent_color'])}|readable)"),
        *((rf"\btheme\.{name}\b", _grouped(expression)) for name, expression in colors.items()),
        (r"\b(\w+)\.banner_url\b", r"\1.banner"),
        (r"\b(\w+)\.image_url\b", r"(\1.logo or \1.banner)"),
        # They were filled in with the team's color.
        (r"\b(?!edition\b)(\w+)\.text_color\b", r"(\1.color|readable)"),
        (r"\b(?!edition\b)(\w+)\.secondary_color\b", r"(\1.secondary_color or \1.color)"),
    ]

    def rename(tag: re.Match[str]) -> str:
        text = tag[0]
        for pattern, replacement in replacements:
            text = re.sub(pattern, replacement, text)
        return text

    return _JINJA.sub(rename, source)


def _look_expression(value: str, is_color: bool) -> str | None:
    """A field of the former look as a Jinja expression, or None when it is not a single one."""
    if "{" not in value:
        if is_color and not value.startswith("#"):
            value = f"#{value}"
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
    single = _ONE_EXPRESSION.fullmatch(value.strip())
    return _grouped(single[1].strip()) if single else None


def _whole_email(body: str, look: dict[str, str]) -> str:
    # `theme.…` first inside the look, where it meant the edition's own.
    edition = {
        "page_color": _PAGE,
        "content_color": _CONTENT,
        "text_color": _TEXT,
        "accent_color": _ACCENT,
    }
    chosen = {
        name: expression
        for name, value in look.items()
        if value and (expression := _look_expression(value, name != "banner_url"))
    }
    chosen = {
        name: _rename_variables("{{" + expression + "}}", edition)[2:-2]
        for name, expression in chosen.items()
    }
    colors = {
        name: expression
        if name not in chosen
        else chosen[name]
        if chosen[name].startswith("'")
        else f"{chosen[name]} or {expression}"
        for name, expression in edition.items()
    }
    banner = f"{chosen['banner_url']} or edition.banner" if "banner_url" in chosen else "edition.banner"
    page, content = colors["page_color"], colors["content_color"]
    logo = settings.logo_url.replace("'", "")
    return f"""<mj-head>
  <mj-attributes>
    <mj-all font-family="Helvetica, Arial, sans-serif" />
    <mj-section background-color="{{{{ {content} }}}}" padding="0" />
    <mj-text font-size="15px" line-height="1.5" color="{{{{ {colors["text_color"]} }}}}" padding="8px 24px" />
    <mj-table font-size="15px" line-height="1.5" color="{{{{ {colors["text_color"]} }}}}" padding="8px 24px" />
    <mj-image padding="8px 24px" />
    <mj-button background-color="{{{{ {colors["accent_color"]} }}}}" color="{{{{ {_grouped(colors["accent_color"])}|readable }}}}" border-radius="6px" font-size="15px" font-weight="bold" padding="12px 24px" />
    <mj-divider border-width="1px" border-color="{{{{ edition.color or '#e4e4e7' }}}}" padding="12px 24px" />
  </mj-attributes>
</mj-head>
<mj-body width="600px" background-color="{{{{ {page} }}}}">
  <mj-section background-color="{{{{ {page} }}}}"><mj-column><mj-spacer height="24px" /></mj-column></mj-section>
  {{% if {banner} %}}
  <mj-section border-radius="8px 8px 0 0"><mj-column>
    <mj-image src="{{{{ {banner} }}}}" alt="" padding="0" border-radius="8px 8px 0 0" />
  </mj-column></mj-section>
  {{% else %}}
  <mj-section border-radius="8px 8px 0 0" padding="16px 0 0 0"><mj-column>
    <mj-image src="{{{{ edition.logo or '{logo}' }}}}" alt="" width="100px" align="left" />
  </mj-column></mj-section>
  {{% endif %}}

{_rename_variables(body, colors)}

  <mj-section border-radius="0 0 8px 8px"><mj-column><mj-spacer height="16px" /></mj-column></mj-section>
  <mj-section background-color="{{{{ {page} }}}}"><mj-column><mj-spacer height="24px" /></mj-column></mj-section>
</mj-body>"""


def _short_subject(subject: str, colors: dict[str, str]) -> str:
    renamed = _rename_variables(subject, colors)
    return renamed if len(renamed) <= 500 else subject


def _templates_to_whole_emails(connection: sa.Connection) -> None:
    rows = connection.execute(sa.text("SELECT id, subject, body_mjml, look FROM mail_templates")).all()
    colors = {"page_color": _PAGE, "content_color": _CONTENT, "text_color": _TEXT, "accent_color": _ACCENT}
    for template_id, subject, body, look in rows:
        connection.execute(
            sa.text("UPDATE mail_templates SET subject = :subject, body_mjml = :body WHERE id = :id"),
            {
                "id": template_id,
                "subject": _short_subject(subject, colors),
                "body": _whole_email(body, _json(look) or {}),
            },
        )


# ── Back ──────────────────────────────────────────────────


def downgrade() -> None:
    """The custom fields become details again. The edition's content is lost, except its colors and image. A
    template keeps what is inside its `<mj-body>`, and has to be checked."""
    with op.batch_alter_table("mail_templates") as batch:
        batch.add_column(sa.Column("look", sa.JSON(), server_default="{}", nullable=False))
        batch.drop_column("preview_scope")
    with op.batch_alter_table("attendee_teams") as batch:
        batch.add_column(sa.Column("image_url", sa.String(length=2000), server_default="", nullable=False))
        batch.add_column(sa.Column("details", sa.JSON(), server_default="[]", nullable=False))
    op.create_table(
        "mail_themes",
        sa.Column("occurrence_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("page_color", sa.String(length=7), nullable=False),
        sa.Column("content_color", sa.String(length=7), nullable=False),
        sa.Column("text_color", sa.String(length=7), nullable=False),
        sa.Column("accent_color", sa.String(length=7), nullable=False),
        sa.Column("logo_url", sa.String(length=2000), server_default="", nullable=False),
        sa.Column("wide_logo", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(["occurrence_id"], ["event_occurrences.id"]),
        sa.PrimaryKeyConstraint("occurrence_id"),
    )

    connection = op.get_bind()
    connection.execute(sa.text("UPDATE attendee_teams SET image_url = logo_url"))
    labels: dict[int, dict[str, str]] = {}
    for occurrence_id, key, label in connection.execute(
        sa.text("SELECT occurrence_id, key, label FROM content_fields WHERE scope = 'team' ORDER BY position")
    ).all():
        labels.setdefault(occurrence_id, {})[key] = label
    teams = sa.table(
        "attendee_teams",
        sa.column("id", sa.Integer),
        sa.column("occurrence_id", sa.Integer),
        sa.column("field_values", sa.JSON),
        sa.column("details", sa.JSON),
    )
    for team_id, occurrence_id, values in connection.execute(
        sa.select(teams.c.id, teams.c.occurrence_id, teams.c.field_values)
    ).all():
        filled = _json(values) or {}
        details = [
            {"label": label, "value": filled[key]}
            for key, label in labels.get(occurrence_id, {}).items()
            if filled.get(key)
        ]
        connection.execute(teams.update().where(teams.c.id == team_id).values(details=details))
    connection.execute(
        sa.text(
            "INSERT INTO mail_themes (occurrence_id, page_color, content_color, text_color, accent_color,"
            " logo_url, wide_logo)"
            " SELECT occurrence_id, COALESCE(NULLIF(secondary_color, ''), '#f4f4f5'),"
            " COALESCE(NULLIF(background_color, ''), '#ffffff'), COALESCE(NULLIF(text_color, ''), '#18181b'),"
            " COALESCE(NULLIF(color, ''), '#db2777'),"
            " CASE WHEN banner_url <> '' THEN banner_url ELSE logo_url END, banner_url <> ''"
            " FROM edition_contents"
        )
    )
    for template_id, body in connection.execute(sa.text("SELECT id, body_mjml FROM mail_templates")).all():
        if inside := re.search(r"<mj-body\b[^>]*>(.*)</mj-body>", body, re.DOTALL):
            connection.execute(
                sa.text("UPDATE mail_templates SET body_mjml = :body WHERE id = :id"),
                {"id": template_id, "body": inside[1].strip()},
            )

    with op.batch_alter_table("attendee_teams") as batch:
        batch.drop_column("field_values")
        batch.drop_column("logo_url")
        batch.drop_column("text_color")
        batch.drop_column("background_color")
    op.drop_table("edition_contents")
    op.drop_index("ix_content_fields_occurrence_id", table_name="content_fields")
    op.drop_table("content_fields")
