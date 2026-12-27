"""mail campaigns

A campaign keeps a copy of the template it sent and one rendered email (delivery) per recipient, sent in the
background.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-27 13:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mail_campaigns",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurrence_id", sa.Integer(), nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=True),
        sa.Column("template_name", sa.String(length=255), nullable=False),
        sa.Column("subject_source", sa.String(length=500), nullable=False),
        sa.Column("body_source", sa.Text(), nullable=False),
        sa.Column("recipient_filter", sa.JSON(), nullable=False),
        sa.Column("created_by_email", sa.String(length=255), nullable=False),
        sa.Column("client_request_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["occurrence_id"], ["event_occurrences.id"]),
        sa.ForeignKeyConstraint(["template_id"], ["mail_templates.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_request_id"),
    )
    with op.batch_alter_table("mail_campaigns", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_mail_campaigns_occurrence_id"), ["occurrence_id"], unique=False)

    op.create_table(
        "mail_deliveries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("attendee_id", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=600), nullable=False),
        sa.Column("html", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("claimed_at", sa.DateTime(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["campaign_id"], ["mail_campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("mail_deliveries", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_mail_deliveries_campaign_id"), ["campaign_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_mail_deliveries_status"), ["status"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("mail_deliveries", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_mail_deliveries_status"))
        batch_op.drop_index(batch_op.f("ix_mail_deliveries_campaign_id"))
    op.drop_table("mail_deliveries")

    with op.batch_alter_table("mail_campaigns", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_mail_campaigns_occurrence_id"))
    op.drop_table("mail_campaigns")
