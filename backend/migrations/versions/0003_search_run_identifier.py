"""Add public UUID identifiers to search runs."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003_search_run_identifier"
down_revision = "0002_candidate_profile"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "search_runs",
        sa.Column(
            "run_identifier",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
    )
    op.create_unique_constraint(
        "uq_search_runs_run_identifier", "search_runs", ["run_identifier"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_search_runs_run_identifier", "search_runs", type_="unique")
    op.drop_column("search_runs", "run_identifier")
