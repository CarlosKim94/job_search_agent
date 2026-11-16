"""Persist the single candidate profile."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_candidate_profile"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "candidate_profile",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("skills", postgresql.JSONB(), nullable=False),
        sa.Column("experience_years", sa.Numeric(), nullable=False),
        sa.Column("languages", postgresql.JSONB(), nullable=False),
        sa.Column("preferred_locations", postgresql.JSONB(), nullable=False),
        sa.Column("work_arrangement", sa.Text(), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_candidate_profile_singleton"),
        sa.CheckConstraint("experience_years >= 0", name="ck_candidate_profile_experience_nonnegative"),
        sa.CheckConstraint("work_arrangement IN ('remote', 'hybrid', 'on_site', 'any')", name="ck_candidate_profile_work_arrangement"),
        sa.PrimaryKeyConstraint("id", name="pk_candidate_profile"),
    )


def downgrade() -> None:
    op.drop_table("candidate_profile")
