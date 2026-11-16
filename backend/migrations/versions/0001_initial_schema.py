"""Create the initial job-search persistence schema."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "job_listings",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("source_listing_id", sa.String(length=255), nullable=False),
        sa.Column("original_url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("company_name", sa.Text(), nullable=True),
        sa.Column("location", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_listings"),
        sa.UniqueConstraint(
            "source", "source_listing_id", name="uq_job_listings_source_listing"
        ),
    )

    op.create_table(
        "search_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("query", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "status", sa.String(length=32), server_default="pending", nullable=False
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_search_runs"),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed')",
            name="ck_search_runs_status",
        ),
    )

    op.create_table(
        "search_run_listings",
        sa.Column("search_run_id", sa.BigInteger(), nullable=False),
        sa.Column("job_listing_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "found_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["search_run_id"],
            ["search_runs.id"],
            name="fk_search_run_listings_search_run_id_search_runs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["job_listing_id"],
            ["job_listings.id"],
            name="fk_search_run_listings_job_listing_id_job_listings",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "search_run_id", "job_listing_id", name="pk_search_run_listings"
        ),
    )

    op.create_table(
        "job_analyses",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("job_listing_id", sa.BigInteger(), nullable=False),
        sa.Column("analysis_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column(
            "analyzed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("analysis_version > 0", name="ck_job_analyses_version_positive"),
        sa.ForeignKeyConstraint(
            ["job_listing_id"],
            ["job_listings.id"],
            name="fk_job_analyses_job_listing_id_job_listings",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_analyses"),
        sa.UniqueConstraint(
            "job_listing_id", "analysis_version", name="uq_job_analyses_listing_version"
        ),
    )

    op.create_table(
        "job_requirements",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("analysis_id", sa.BigInteger(), nullable=False),
        sa.Column("requirement_text", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("provenance", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "provenance IN ('explicit', 'inferred', 'unknown')",
            name="ck_job_requirements_provenance",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["job_analyses.id"],
            name="fk_job_requirements_analysis_id_job_analyses",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_requirements"),
    )

    op.create_table(
        "match_assessments",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("analysis_id", sa.BigInteger(), nullable=False),
        sa.Column("match_outcome", sa.String(length=32), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column(
            "assessed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "match_outcome IN ('match', 'partial_match', 'no_match', 'unknown')",
            name="ck_match_assessments_outcome",
        ),
        sa.CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 1)",
            name="ck_match_assessments_score_range",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["job_analyses.id"],
            name="fk_match_assessments_analysis_id_job_analyses",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_match_assessments"),
    )

    op.create_table(
        "review_decisions",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("job_listing_id", sa.BigInteger(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(btrim(review_status)) > 0", name="ck_review_decisions_status_nonempty"
        ),
        sa.ForeignKeyConstraint(
            ["job_listing_id"],
            ["job_listings.id"],
            name="fk_review_decisions_job_listing_id_job_listings",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_review_decisions"),
        sa.UniqueConstraint("job_listing_id", name="uq_review_decisions_listing"),
    )


def downgrade() -> None:
    op.drop_table("review_decisions")
    op.drop_table("match_assessments")
    op.drop_table("job_requirements")
    op.drop_table("job_analyses")
    op.drop_table("search_run_listings")
    op.drop_table("search_runs")
    op.drop_table("job_listings")
