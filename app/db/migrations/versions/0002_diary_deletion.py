"""Keep incomplete deletions pending across process restarts."""

import sqlalchemy as sa
from alembic import op

revision = "0002_diary_deletion"
down_revision = "0001_onboarding"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "diary_deletions",
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )


def downgrade() -> None:
    op.drop_table("diary_deletions")
