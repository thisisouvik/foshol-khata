"""Per-plot opt-in forecast delivery."""

import sqlalchemy as sa
from alembic import op

revision = "0007_weather_watches"
down_revision = "0006_turn_traces"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "weather_watches",
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("plot_id", sa.String(64), primary_key=True),
        sa.Column("encrypted", sa.String(), nullable=False),
        sa.Column("due_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_weather_watches_due_at", "weather_watches", ["due_at"])


def downgrade() -> None:
    op.drop_table("weather_watches")
