"""mail contacts

Deliveries are keyed by contact (`invitee:<id>` or `attendee:<id>`) so invitees without a ticket can receive
campaigns; campaigns form series of passes; a suppression list holds unsubscribed emails.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-27 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mail_suppressions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("reason", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_mail_suppressions_email"),
    )

    # Every existing campaign is the first pass of its own series.
    with op.batch_alter_table("mail_campaigns", schema=None) as batch_op:
        batch_op.add_column(sa.Column("series_id", sa.Integer(), nullable=True))
    op.execute("UPDATE mail_campaigns SET series_id = id")
    with op.batch_alter_table("mail_campaigns", schema=None) as batch_op:
        batch_op.alter_column("series_id", existing_type=sa.Integer(), nullable=False)
        batch_op.create_index(batch_op.f("ix_mail_campaigns_series_id"), ["series_id"], unique=False)

    # Existing deliveries went to ticket holders.
    with op.batch_alter_table("mail_deliveries", schema=None) as batch_op:
        batch_op.add_column(sa.Column("contact_key", sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column("invitee_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("unsubscribe_token", sa.String(length=64), nullable=True))
    op.execute("UPDATE mail_deliveries SET contact_key = 'attendee:' || attendee_id")
    with op.batch_alter_table("mail_deliveries", schema=None) as batch_op:
        batch_op.alter_column("contact_key", existing_type=sa.String(length=80), nullable=False)
        batch_op.alter_column("attendee_id", existing_type=sa.String(length=64), nullable=True)
        batch_op.create_index(batch_op.f("ix_mail_deliveries_contact_key"), ["contact_key"], unique=False)
        batch_op.create_unique_constraint("uq_mail_deliveries_unsubscribe_token", ["unsubscribe_token"])


def downgrade() -> None:
    # Deliveries to invitees without a ticket have no attendee: they cannot be kept.
    op.execute("DELETE FROM mail_deliveries WHERE attendee_id IS NULL")
    with op.batch_alter_table("mail_deliveries", schema=None) as batch_op:
        batch_op.drop_constraint("uq_mail_deliveries_unsubscribe_token", type_="unique")
        batch_op.drop_index(batch_op.f("ix_mail_deliveries_contact_key"))
        batch_op.alter_column("attendee_id", existing_type=sa.String(length=64), nullable=False)
        batch_op.drop_column("unsubscribe_token")
        batch_op.drop_column("invitee_id")
        batch_op.drop_column("contact_key")

    with op.batch_alter_table("mail_campaigns", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_mail_campaigns_series_id"))
        batch_op.drop_column("series_id")

    op.drop_table("mail_suppressions")
