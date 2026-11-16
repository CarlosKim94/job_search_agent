"""Pin each run/listing association to its saved analysis version."""

from alembic import op
import sqlalchemy as sa

revision = "0004_run_analysis_snapshot"
down_revision = "0003_search_run_identifier"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "search_run_listings",
        sa.Column("analysis_id", sa.BigInteger(), nullable=True),
    )
    op.create_foreign_key(
        "fk_search_run_listings_analysis_id_job_analyses",
        "search_run_listings",
        "job_analyses",
        ["analysis_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.execute(
        """
        UPDATE search_run_listings AS association
        SET analysis_id = (
            SELECT analysis.id
            FROM job_analyses AS analysis
            WHERE analysis.job_listing_id = association.job_listing_id
            ORDER BY analysis.analysis_version DESC
            LIMIT 1
        )
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_search_run_listings_analysis_id_job_analyses",
        "search_run_listings",
        type_="foreignkey",
    )
    op.drop_column("search_run_listings", "analysis_id")
