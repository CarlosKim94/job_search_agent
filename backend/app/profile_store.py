"""Persistence for the single saved candidate profile."""

import os

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import URL

from backend.app.profile_models import Profile
from backend.app.profile_table import candidate_profile


class PostgresProfileStore:
    def __init__(self, engine):
        self.engine = engine

    @classmethod
    def from_environment(cls) -> "PostgresProfileStore":
        password = os.environ.get("POSTGRES_PASSWORD", "")
        if not password:
            raise RuntimeError("POSTGRES_PASSWORD must be set to use profile storage")
        url = URL.create(
            "postgresql+psycopg",
            username=os.environ.get("POSTGRES_USER", "job_search_agent"),
            password=password,
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            database=os.environ.get("POSTGRES_DB", "job_search_agent"),
        )
        return cls(create_engine(url, pool_pre_ping=True))

    @staticmethod
    def _values(profile: Profile) -> dict:
        values = profile.model_dump(mode="json")
        return {
            "id": 1,
            "skills": values["skills"],
            "experience_years": values["experience_years"],
            "languages": values["languages"],
            "preferred_locations": values["preferred_locations"],
            "work_arrangement": values["work_arrangement"],
        }

    def get(self) -> Profile | None:
        with self.engine.connect() as connection:
            row = connection.execute(select(candidate_profile).where(candidate_profile.c.id == 1)).mappings().first()
        if row is None:
            return None
        return Profile.model_validate({key: row[key] for key in Profile.model_fields})

    def put(self, profile: Profile) -> Profile:
        statement = insert(candidate_profile).values(**self._values(profile))
        statement = statement.on_conflict_do_update(
            index_elements=[candidate_profile.c.id],
            set_={key: getattr(statement.excluded, key) for key in self._values(profile) if key != "id"},
        )
        with self.engine.begin() as connection:
            connection.execute(statement)
        return profile
