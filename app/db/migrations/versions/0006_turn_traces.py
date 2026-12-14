"""Bounded, disposable demo turn diagnostics."""

import sqlalchemy as sa
from alembic import op

revision = "0006_turn_traces"
down_revision = "0005_cyclone_drills"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "turn_traces",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("details", sa.String(), nullable=False),
    )
    op.create_index("ix_turn_traces_farmer_id", "turn_traces", ["farmer_id"])


def downgrade() -> None:
    op.drop_table("turn_traces")
