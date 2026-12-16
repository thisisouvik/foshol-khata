"""Keep attribution for fallback quotes."""

import sqlalchemy as sa
from alembic import op

revision = "0010_price_provider"
down_revision = "0009_market_prices"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "market_prices", sa.Column("provider", sa.String(16), server_default="ogd", nullable=False)
    )


def downgrade():
    op.drop_column("market_prices", "provider")
