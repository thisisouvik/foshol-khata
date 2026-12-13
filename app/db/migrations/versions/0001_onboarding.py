"""Create farmer identities, consent, and onboarding state."""

import sqlalchemy as sa
from alembic import op

revision = "0001_onboarding"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "farmers",
        sa.Column("farmer_id", sa.String(36), primary_key=True),
        sa.Column(
            "status",
            sa.Enum(
                "awaiting_consent",
                "awaiting_plot",
                "ready",
                name="onboarding_state",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "identities",
        sa.Column("channel", sa.String(32), primary_key=True),
        sa.Column("channel_user_hash", sa.String(64), primary_key=True),
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_identities_farmer_id", "identities", ["farmer_id"])
    op.create_table(
        "consents",
        sa.Column(
            "farmer_id",
            sa.String(36),
            sa.ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "scope",
            sa.Enum(
                "memory",
                "reminders",
                "worker_sharing",
                name="consent_scope",
                native_enum=False,
                create_constraint=True,
            ),
            primary_key=True,
        ),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("language", sa.String(16), nullable=False),
        sa.Column("granted_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime()),
    )


def downgrade() -> None:
    op.drop_table("consents")
    op.drop_index("ix_identities_farmer_id", table_name="identities")
    op.drop_table("identities")
    op.drop_table("farmers")
