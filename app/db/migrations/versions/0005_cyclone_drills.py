"""Keep simulation enrolments and deduplicate hosted injections."""

import sqlalchemy as sa
from alembic import op

revision = "0005_cyclone_drills"
down_revision = "0004_followups"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "drill_events",
        sa.Column("event_id", sa.String(64), primary_key=True),
        sa.Column("issued_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "cyclone_drills",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("destination", sa.String(256)),
        sa.Column("due_at", sa.DateTime(), nullable=False),
        sa.Column("issued_at", sa.DateTime()),
        sa.Column("plots", sa.String(), nullable=False),
        sa.UniqueConstraint("farmer_id", "event_id", name="uq_drill_delivery"),
    )
    op.create_index("ix_cyclone_drills_farmer_id", "cyclone_drills", ["farmer_id"])
    op.create_index("ix_cyclone_drills_due_at", "cyclone_drills", ["due_at"])


def downgrade() -> None:
    op.drop_table("cyclone_drills")
    op.drop_table("drill_events")
