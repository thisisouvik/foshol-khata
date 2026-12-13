"""Keep the interface preference independent of consent history."""

import sqlalchemy as sa
from alembic import op

revision = "0003_language"
down_revision = "0002_diary_deletion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("farmers", sa.Column("language", sa.String(2), nullable=True))


def downgrade() -> None:
    op.drop_column("farmers", "language")
