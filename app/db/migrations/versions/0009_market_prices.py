"""Daily public prices and one private price target per farmer."""

import sqlalchemy as sa
from alembic import op

revision = "0009_market_prices"
down_revision = "0008_warning_watches"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "market_prices",
        sa.Column("series", sa.String(64), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        *(
            sa.Column(k, sa.String(100), nullable=False)
            for k in ("district", "market", "crop", "variety", "grade")
        ),
        *(sa.Column(k, sa.Integer(), nullable=False) for k in ("low", "high", "modal")),
    )
    op.create_table(
        "price_watches",
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("series", sa.String(64), nullable=False),
        sa.Column("target", sa.Integer(), nullable=False),
        sa.Column("destination", sa.String(256), nullable=False),
        sa.Column("last_day", sa.Date(), nullable=True),
    )


def downgrade():
    op.drop_table("price_watches")
    op.drop_table("market_prices")
