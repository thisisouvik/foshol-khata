"""Persist consented work check-ins."""

import sqlalchemy as sa
from alembic import op

revision = "0004_followups"
down_revision = "0003_language"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "followups",
        sa.Column("event_id", sa.String(32), primary_key=True),
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("plot_id", sa.String(32), nullable=False),
        sa.Column("destination", sa.String(256)),
        sa.Column("due_at", sa.DateTime(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
    )
    op.create_index("ix_followups_farmer_id", "followups", ["farmer_id"])
    op.create_index("ix_followups_due_at", "followups", ["due_at"])


def downgrade() -> None:
    op.drop_table("followups")
