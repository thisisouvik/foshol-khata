"""Opt-in NDMA district notices."""

import sqlalchemy as sa
from alembic import op

revision = "0008_warning_watches"
down_revision = "0007_weather_watches"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "warning_watches",
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("district", sa.String(3), nullable=False),
        sa.Column("destination", sa.String(256), nullable=False),
        sa.Column("delivered", sa.String(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("warning_watches")
