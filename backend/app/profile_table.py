from sqlalchemy import CheckConstraint, Column, Integer, MetaData, Numeric, Table, Text
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData()
candidate_profile = Table(
    "candidate_profile",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("skills", JSONB, nullable=False),
    Column("experience_years", Numeric, nullable=False),
    Column("languages", JSONB, nullable=False),
    Column("preferred_locations", JSONB, nullable=False),
    Column("work_arrangement", Text, nullable=False),
    CheckConstraint("id = 1", name="ck_candidate_profile_singleton"),
    CheckConstraint("experience_years >= 0", name="ck_candidate_profile_experience_nonnegative"),
    CheckConstraint("work_arrangement IN ('remote', 'hybrid', 'on_site', 'any')", name="ck_candidate_profile_work_arrangement"),
)
