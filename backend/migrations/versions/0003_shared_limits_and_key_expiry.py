"""Shared request limits and explicit inference key expiration."""

import sqlalchemy as sa
from alembic import op

revision = "0003_shared_limits"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("api_keys", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_api_keys_expires_at", "api_keys", ["expires_at"])
    op.create_table(
        "rate_buckets",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("window", sa.Integer(), primary_key=True),
        sa.Column("used", sa.Integer(), nullable=False),
        sa.Column("expires", sa.Integer(), nullable=False),
    )
    op.create_index("ix_rate_buckets_expires", "rate_buckets", ["expires"])


def downgrade():
    op.drop_table("rate_buckets")
    op.drop_index("ix_api_keys_expires_at", table_name="api_keys")
    op.drop_column("api_keys", "expires_at")
