"""SQLAlchemy Core definitions matching the versioned PostgreSQL schema."""

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    MetaData,
    Numeric,
    PrimaryKeyConstraint,
    String,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

metadata = MetaData()

job_listings = Table(
    "job_listings",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("source", String(100), nullable=False),
    Column("source_listing_id", String(255), nullable=False),
    Column("original_url", Text, nullable=False),
    Column("title", Text, nullable=False),
    Column("company_name", Text),
    Column("location", Text),
    Column("published_at", DateTime(timezone=True)),
    Column("first_seen_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("last_seen_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("source", "source_listing_id", name="uq_job_listings_source_listing"),
)

search_runs = Table(
    "search_runs",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("run_identifier", UUID(as_uuid=True), nullable=False, server_default=text("gen_random_uuid()")),
    Column("query", JSONB, nullable=False),
    Column("status", String(32), nullable=False, server_default="pending"),
    Column("started_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("completed_at", DateTime(timezone=True)),
    CheckConstraint("status IN ('pending', 'running', 'completed', 'failed')", name="ck_search_runs_status"),
    UniqueConstraint("run_identifier", name="uq_search_runs_run_identifier"),
)

search_run_listings = Table(
    "search_run_listings",
    metadata,
    Column("search_run_id", BigInteger, ForeignKey("search_runs.id", ondelete="CASCADE"), nullable=False),
    Column("job_listing_id", BigInteger, ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False),
    Column("analysis_id", BigInteger, ForeignKey("job_analyses.id", ondelete="SET NULL")),
    Column("found_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("search_run_id", "job_listing_id", name="pk_search_run_listings"),
)

job_analyses = Table(
    "job_analyses",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("job_listing_id", BigInteger, ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False),
    Column("analysis_version", Integer, nullable=False, server_default="1"),
    Column("summary", Text),
    Column("analyzed_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    CheckConstraint("analysis_version > 0", name="ck_job_analyses_version_positive"),
    UniqueConstraint("job_listing_id", "analysis_version", name="uq_job_analyses_listing_version"),
)

job_requirements = Table(
    "job_requirements",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("analysis_id", BigInteger, ForeignKey("job_analyses.id", ondelete="CASCADE"), nullable=False),
    Column("requirement_text", Text, nullable=False),
    Column("category", String(100)),
    Column("provenance", String(16), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    CheckConstraint("provenance IN ('explicit', 'inferred', 'unknown')", name="ck_job_requirements_provenance"),
)

match_assessments = Table(
    "match_assessments",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("analysis_id", BigInteger, ForeignKey("job_analyses.id", ondelete="CASCADE"), nullable=False),
    Column("match_outcome", String(32), nullable=False),
    Column("score", Numeric(5, 4)),
    Column("assessed_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    CheckConstraint("match_outcome IN ('match', 'partial_match', 'no_match', 'unknown')", name="ck_match_assessments_outcome"),
    CheckConstraint("score IS NULL OR (score >= 0 AND score <= 1)", name="ck_match_assessments_score_range"),
)

review_decisions = Table(
    "review_decisions",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("job_listing_id", BigInteger, ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False),
    Column("review_status", String(32), nullable=False),
    Column("decided_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    CheckConstraint("length(btrim(review_status)) > 0", name="ck_review_decisions_status_nonempty"),
    UniqueConstraint("job_listing_id", name="uq_review_decisions_listing"),
)
