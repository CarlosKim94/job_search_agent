"""Database engine configuration shared across SQLAlchemy dialects."""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_DATABASE_URL = "sqlite:///./backend/job_search_agent.db"


class Database:
    """Own an SQLAlchemy engine and session factory for the configured URL."""

    def __init__(self, url: str | None = None) -> None:
        self.url = url or os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
        parsed_url = make_url(self.url)
        if parsed_url.drivername.startswith("sqlite"):
            self._prepare_sqlite_path(parsed_url.database)
            connect_args = {"check_same_thread": False}
        else:
            connect_args = {}
        self.engine: Engine = create_engine(self.url, connect_args=connect_args, pool_pre_ping=True)
        self.sessions: sessionmaker[Session] = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
        )

    @staticmethod
    def _prepare_sqlite_path(database: str | None) -> None:
        if database and database != ":memory:":
            Path(database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)

    def dispose(self) -> None:
        self.engine.dispose()
