"""Portable SQLAlchemy tables for the local application store."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, JSON, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class CandidateProfileRow(Base):
    __tablename__ = "app_candidate_profiles"

    profile_key: Mapped[str] = mapped_column(String(32), primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class DemoListingRow(Base):
    __tablename__ = "app_demo_listings"

    listing_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unreviewed")


class SearchRunRow(Base):
    __tablename__ = "app_search_runs"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    query: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_results: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    persisted_results: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    eligibility_explanations_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
