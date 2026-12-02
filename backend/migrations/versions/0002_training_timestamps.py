"""Record training job start and finish times."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("training_jobs", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("training_jobs", sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column("training_jobs", "finished_at")
    op.drop_column("training_jobs", "started_at")
