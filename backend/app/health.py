"""Readiness checks for the local API's PostgreSQL schema."""

from __future__ import annotations

import os

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine
from sqlalchemy.engine import URL


class HealthService:
    """Reports healthy only when PostgreSQL is reachable at the current schema head."""

    def __init__(self, engine=None, expected_revision: str | None = None) -> None:
        self.engine = engine
        self.expected_revision = expected_revision

    @classmethod
    def from_environment(cls) -> "HealthService":
        password = os.environ.get("POSTGRES_PASSWORD", "")
        if not password:
            return cls()
        try:
            url = URL.create(
                "postgresql+psycopg",
                username=os.environ.get("POSTGRES_USER", "job_search_agent"),
                password=password,
                host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
                port=int(os.environ.get("POSTGRES_PORT", "5432")),
                database=os.environ.get("POSTGRES_DB", "job_search_agent"),
            )
            alembic_config = Config(os.environ.get("ALEMBIC_CONFIG", "backend/alembic.ini"))
            expected_revision = ScriptDirectory.from_config(alembic_config).get_current_head()
            engine = create_engine(
                url,
                pool_pre_ping=True,
                connect_args={"connect_timeout": 2},
            )
            return cls(engine, expected_revision)
        except Exception:
            # Readiness diagnostics must never echo credentials or connection details.
            return cls()

    def check_status(self) -> tuple[bool, str | None]:
        if self.engine is None or self.expected_revision is None:
            return False, "readiness_unconfigured"
        try:
            with self.engine.connect() as connection:
                actual_revision = MigrationContext.configure(connection).get_current_revision()
            if actual_revision != self.expected_revision:
                return False, "migration_not_current"
            return True, None
        except Exception:
            return False, "database_unavailable"

    def is_healthy(self) -> bool:
        return self.check_status()[0]
