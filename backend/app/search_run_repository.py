"""PostgreSQL repository for manual search runs and durable review state."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Literal, Mapping
from uuid import UUID

from pydantic import BaseModel, ConfigDict, JsonValue
from sqlalchemy import case, func, select, update
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import URL

from backend.app.candidate_matching import MatchOutcome
from backend.app.job_requirements import Provenance
from backend.app.search_workflow import ListingStatus, ListingWorkflowResult, RunStatus
from backend.app.search_run_tables import (
    job_analyses,
    job_listings,
    job_requirements,
    match_assessments,
    review_decisions,
    search_run_listings,
    search_runs,
)


class SearchRunNotFoundError(LookupError):
    """The requested run identifier does not exist."""


class ListingNotFoundError(LookupError):
    """The requested source listing does not exist."""


class InvalidRunTransitionError(ValueError):
    """The run cannot make the requested lifecycle transition."""


class ReviewStatus(StrEnum):
    unreviewed = "unreviewed"
    saved = "saved"
    dismissed = "dismissed"
    manual_review = "manual_review"


MAX_PERSISTED_REQUIREMENT_VALUE_LENGTH = 120


class PersistedRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirement_text: str
    category: str | None
    provenance: Provenance


class PersistedListingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing: dict[str, Any]
    requirements: list[PersistedRequirement]
    match_outcome: MatchOutcome
    score: float | None
    review_status: ReviewStatus
    analysis_version: int | None


class PersistedSearchRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    query: dict[str, JsonValue]
    status: RunStatus
    started_at: datetime
    completed_at: datetime | None
    results: list[PersistedListingResult]
    eligibility_explanations_available: Literal[False] = False


class PostgresSearchRunRepository:
    """Persist each run transition and listing result in its own transaction."""

    def __init__(self, engine):
        self.engine = engine

    @classmethod
    def from_environment(cls) -> "PostgresSearchRunRepository":
        password = os.environ.get("POSTGRES_PASSWORD", "")
        if not password:
            raise RuntimeError("POSTGRES_PASSWORD must be set to use search-run storage")
        url = URL.create(
            "postgresql+psycopg",
            username=os.environ.get("POSTGRES_USER", "job_search_agent"),
            password=password,
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            database=os.environ.get("POSTGRES_DB", "job_search_agent"),
        )
        return cls(create_engine(url, pool_pre_ping=True))

    def create_run(self, run_id: str | UUID, query: Mapping[str, JsonValue]) -> None:
        run_uuid = _as_uuid(run_id)
        safe_query = json.loads(json.dumps(dict(query), allow_nan=False))
        if not safe_query:
            raise ValueError("query must be a non-empty object")
        with self.engine.begin() as connection:
            connection.execute(
                pg_insert(search_runs).values(
                    run_identifier=run_uuid,
                    query=safe_query,
                    status=RunStatus.pending.value,
                )
            )

    def mark_running(self, run_id: str | UUID) -> None:
        self._transition(run_id, RunStatus.running)

    def finish_run(self, run_id: str | UUID, status: RunStatus | str) -> None:
        terminal_status = RunStatus(status)
        if terminal_status not in {RunStatus.completed, RunStatus.failed}:
            raise InvalidRunTransitionError("Runs can finish only as completed or failed")
        self._transition(run_id, terminal_status, completed=True)

    def _transition(
        self, run_id: str | UUID, status: RunStatus, *, completed: bool = False
    ) -> None:
        run_uuid = _as_uuid(run_id)
        values: dict[str, Any] = {"status": status.value}
        if completed:
            values["completed_at"] = func.now()
        with self.engine.begin() as connection:
            allowed_current_states = (
                [RunStatus.pending.value]
                if status is RunStatus.running
                else [RunStatus.pending.value, RunStatus.running.value]
            )
            updated = connection.execute(
                update(search_runs)
                .where(
                    search_runs.c.run_identifier == run_uuid,
                    search_runs.c.status.in_(allowed_current_states),
                )
                .values(**values)
            )
            if updated.rowcount != 1:
                exists = connection.execute(
                    select(search_runs.c.id).where(search_runs.c.run_identifier == run_uuid)
                ).first()
                if exists is None:
                    raise SearchRunNotFoundError("Search run not found")
                raise InvalidRunTransitionError("Search run is not in the required state")

    def save_result(self, run_id: str | UUID, result: ListingWorkflowResult) -> str:
        """Atomically persist one suitable result and its current #8 fields."""
        if result.status is not ListingStatus.suitable:
            raise ValueError("Eligibility-excluded or uncertain results are not durable under schema #8")
        if result.matching is None:
            raise ValueError("A persistable result requires a semantic assessment")

        run_uuid = _as_uuid(run_id)
        listing_values = _listing_values(result.listing)
        requirement_values = _requirement_values(result)
        outcome = MatchOutcome(result.matching.outcome).value
        score = result.matching.score

        with self.engine.begin() as connection:
            run = connection.execute(
                select(search_runs.c.id).where(search_runs.c.run_identifier == run_uuid)
            ).scalar_one_or_none()
            if run is None:
                raise SearchRunNotFoundError("Search run not found")

            excluded = pg_insert(job_listings).values(**listing_values).excluded
            statement = pg_insert(job_listings).values(**listing_values)
            statement = statement.on_conflict_do_update(
                index_elements=[job_listings.c.source, job_listings.c.source_listing_id],
                set_={
                    "company_name": case(
                        (job_listings.c.company_name.is_(None), excluded.company_name),
                        else_=job_listings.c.company_name,
                    ),
                    "location": case(
                        (job_listings.c.location.is_(None), excluded.location),
                        else_=job_listings.c.location,
                    ),
                    "published_at": case(
                        (job_listings.c.published_at.is_(None), excluded.published_at),
                        else_=job_listings.c.published_at,
                    ),
                    "last_seen_at": func.greatest(
                        job_listings.c.last_seen_at, excluded.last_seen_at
                    ),
                    "updated_at": func.now(),
                },
            ).returning(job_listings.c.id)
            listing_id = connection.execute(statement).scalar_one()

            # Serialize writes for a canonical source listing. This makes
            # analysis-version and assessment reuse safe across concurrent runs.
            connection.execute(
                select(job_listings.c.id)
                .where(job_listings.c.id == listing_id)
                .with_for_update()
            ).scalar_one()

            analysis_id = self._resolve_analysis(
                connection, listing_id, requirement_values
            )
            connection.execute(
                pg_insert(search_run_listings)
                .values(
                    search_run_id=run,
                    job_listing_id=listing_id,
                    analysis_id=analysis_id,
                )
                .on_conflict_do_update(
                    index_elements=[
                        search_run_listings.c.search_run_id,
                        search_run_listings.c.job_listing_id,
                    ],
                    set_={"analysis_id": analysis_id},
                )
            )
            existing_assessment = connection.execute(
                select(match_assessments.c.id).where(
                    match_assessments.c.analysis_id == analysis_id
                )
            ).scalar_one_or_none()
            assessment_values = {
                "match_outcome": outcome,
                "score": score,
                "assessed_at": func.now(),
            }
            if existing_assessment is None:
                connection.execute(
                    pg_insert(match_assessments).values(
                        analysis_id=analysis_id, **assessment_values
                    )
                )
            else:
                connection.execute(
                    update(match_assessments)
                    .where(match_assessments.c.id == existing_assessment)
                    .values(**assessment_values)
                )

            connection.execute(
                pg_insert(review_decisions)
                .values(
                    job_listing_id=listing_id,
                    review_status=ReviewStatus.unreviewed.value,
                )
                .on_conflict_do_nothing(index_elements=[review_decisions.c.job_listing_id])
            )

        return f"{listing_values['source']}:{listing_values['source_listing_id']}"

    @staticmethod
    def _resolve_analysis(connection, listing_id: int, requirements: list[dict[str, str | None]]) -> int:
        latest = connection.execute(
            select(job_analyses.c.id, job_analyses.c.analysis_version)
            .where(job_analyses.c.job_listing_id == listing_id)
            .order_by(job_analyses.c.analysis_version.desc())
            .limit(1)
        ).first()
        if latest is not None:
            current_requirements = connection.execute(
                select(
                    job_requirements.c.requirement_text,
                    job_requirements.c.category,
                    job_requirements.c.provenance,
                )
                .where(job_requirements.c.analysis_id == latest.id)
                .order_by(job_requirements.c.id)
            ).mappings().all()
            if [dict(row) for row in current_requirements] == requirements:
                return latest.id
            version = latest.analysis_version + 1
        else:
            version = 1

        analysis_id = connection.execute(
            pg_insert(job_analyses)
            .values(job_listing_id=listing_id, analysis_version=version)
            .returning(job_analyses.c.id)
        ).scalar_one()
        if requirements:
            connection.execute(
                pg_insert(job_requirements),
                [dict(analysis_id=analysis_id, **item) for item in requirements],
            )
        return analysis_id

    def update_review_status(
        self,
        source: str,
        source_listing_id: str,
        status: ReviewStatus | str,
    ) -> ReviewStatus:
        review_status = ReviewStatus(status)
        if review_status is ReviewStatus.unreviewed:
            raise ValueError("unreviewed is the initial status, not a review action")
        with self.engine.begin() as connection:
            listing_id = connection.execute(
                select(job_listings.c.id).where(
                    job_listings.c.source == source,
                    job_listings.c.source_listing_id == source_listing_id,
                )
            ).scalar_one_or_none()
            if listing_id is None:
                raise ListingNotFoundError("Listing not found")
            statement = pg_insert(review_decisions).values(
                job_listing_id=listing_id,
                review_status=review_status.value,
            )
            connection.execute(
                statement.on_conflict_do_update(
                    index_elements=[review_decisions.c.job_listing_id],
                    set_={
                        "review_status": review_status.value,
                        "decided_at": func.now(),
                    },
                )
            )
        return review_status

    def get_review_status(self, source: str, source_listing_id: str) -> ReviewStatus | None:
        with self.engine.connect() as connection:
            row = connection.execute(
                select(review_decisions.c.review_status)
                .select_from(
                    review_decisions.join(
                        job_listings,
                        review_decisions.c.job_listing_id == job_listings.c.id,
                    )
                )
                .where(
                    job_listings.c.source == source,
                    job_listings.c.source_listing_id == source_listing_id,
                )
            ).scalar_one_or_none()
        return ReviewStatus(row) if row is not None else None

    def get_run(self, run_id: str | UUID) -> PersistedSearchRun | None:
        run_uuid = _as_uuid(run_id)
        with self.engine.connect() as connection:
            run = connection.execute(
                select(search_runs).where(search_runs.c.run_identifier == run_uuid)
            ).mappings().first()
            if run is None:
                return None
            associations = connection.execute(
                select(
                    job_listings,
                    search_run_listings.c.analysis_id,
                    review_decisions.c.review_status,
                )
                .select_from(
                    search_run_listings.join(
                        job_listings,
                        search_run_listings.c.job_listing_id == job_listings.c.id,
                    ).outerjoin(
                        review_decisions,
                        review_decisions.c.job_listing_id == job_listings.c.id,
                    )
                )
                .where(search_run_listings.c.search_run_id == run["id"])
                .order_by(search_run_listings.c.found_at, job_listings.c.id)
            ).mappings().all()
            results = [
                self._load_listing_result(connection, row)
                for row in associations
            ]
        return PersistedSearchRun(
            run_id=str(run_uuid),
            query=run["query"],
            status=RunStatus(run["status"]),
            started_at=run["started_at"],
            completed_at=run["completed_at"],
            results=results,
        )

    @staticmethod
    def _load_listing_result(connection, listing_row) -> PersistedListingResult:
        listing_id = listing_row["id"]
        analysis = None
        analysis_version = None
        if listing_row["analysis_id"] is not None:
            analysis = connection.execute(
                select(job_analyses.c.id, job_analyses.c.analysis_version).where(
                    job_analyses.c.id == listing_row["analysis_id"]
                )
            ).first()
            if analysis is not None:
                analysis_version = analysis.analysis_version
                analysis = analysis.id
        requirements: list[PersistedRequirement] = []
        outcome = MatchOutcome.unknown
        score: float | None = None
        if analysis is not None:
            rows = connection.execute(
                select(
                    job_requirements.c.requirement_text,
                    job_requirements.c.category,
                    job_requirements.c.provenance,
                )
                .where(job_requirements.c.analysis_id == analysis)
                .order_by(job_requirements.c.id)
            ).mappings().all()
            requirements = [
                PersistedRequirement(
                    requirement_text=row["requirement_text"],
                    category=row["category"],
                    provenance=Provenance(row["provenance"]),
                )
                for row in rows
            ]
            assessment = connection.execute(
                select(match_assessments.c.match_outcome, match_assessments.c.score)
                .where(match_assessments.c.analysis_id == analysis)
                .order_by(match_assessments.c.assessed_at.desc(), match_assessments.c.id.desc())
                .limit(1)
            ).first()
            if assessment is not None:
                outcome = MatchOutcome(assessment.match_outcome)
                score = float(assessment.score) if assessment.score is not None else None

        listing = {
            key: listing_row[key]
            for key in (
                "source",
                "source_listing_id",
                "original_url",
                "title",
                "company_name",
                "location",
                "published_at",
                "first_seen_at",
                "last_seen_at",
            )
        }
        return PersistedListingResult(
            listing=listing,
            requirements=requirements,
            match_outcome=outcome,
            score=score,
            review_status=ReviewStatus(listing_row["review_status"] or "unreviewed"),
            analysis_version=analysis_version,
        )


class RunScopedPersistenceAdapter:
    """Bind a search-run UUID to the workflow's `save(result)` port."""

    def __init__(self, repository: PostgresSearchRunRepository, run_id: str | UUID):
        self.repository = repository
        self.run_id = _as_uuid(run_id)

    def save(self, result: ListingWorkflowResult) -> str | None:
        if result.status is not ListingStatus.suitable:
            # Keep #16's uncertainty route flowing through its persistence
            # adapter while honoring the owner-approved #8 durable schema.
            return None
        return self.repository.save_result(self.run_id, result)


def _as_uuid(value: str | UUID) -> UUID:
    if isinstance(value, UUID):
        return value
    try:
        return UUID(value)
    except (TypeError, ValueError, AttributeError):
        raise ValueError("run_id must be a UUID") from None


def _listing_values(listing: Mapping[str, Any]) -> dict[str, Any]:
    source = _required_string(listing, "source", 100)
    source_id = _required_string(listing, "source_listing_id", 255)
    original_url = _required_string(listing, "original_url")
    title = _required_string(listing, "title")
    first_seen = _timestamp(listing.get("first_seen_at"), "first_seen_at")
    last_seen = _timestamp(listing.get("last_seen_at"), "last_seen_at")
    return {
        "source": source,
        "source_listing_id": source_id,
        "original_url": original_url,
        "title": title,
        "company_name": _optional_string(listing.get("company_name")),
        "location": _optional_string(listing.get("location")),
        "published_at": _timestamp(listing.get("published_at"), "published_at", optional=True),
        "first_seen_at": first_seen,
        "last_seen_at": last_seen,
    }


def _required_string(listing: Mapping[str, Any], key: str, max_length: int | None = None) -> str:
    value = listing.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Listing requires a non-empty {key}")
    value = value.strip()
    if max_length is not None and len(value) > max_length:
        raise ValueError(f"Listing {key} exceeds the schema limit")
    return value


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Optional listing fields must be strings")
    return value if value.strip() else None


def _timestamp(value: Any, field: str, *, optional: bool = False) -> datetime | None:
    if optional and (value is None or (isinstance(value, str) and not value.strip())):
        return None
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, datetime):
        timestamp = value
    elif isinstance(value, str):
        try:
            timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError(f"Listing {field} must be ISO-8601") from None
    else:
        raise ValueError(f"Listing {field} must be datetime or ISO-8601")
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc)


def _requirement_values(result: ListingWorkflowResult) -> list[dict[str, str | None]]:
    values = []
    description = result.listing.get("job_description")
    for criterion in result.requirements.criteria:
        if isinstance(description, str) and _contains_description_text(
            criterion.value, description
        ):
            raise ValueError("Requirement value duplicates the full job description")
        requirement_text = json.dumps(
            criterion.value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        if len(requirement_text) > MAX_PERSISTED_REQUIREMENT_VALUE_LENGTH:
            raise ValueError("Requirement value exceeds the safe persistence limit")
        values.append(
            {
                "requirement_text": requirement_text,
                "category": criterion.category.value,
                "provenance": criterion.provenance.value,
            }
        )
    return values


def _contains_description_text(value: JsonValue | None, description: str) -> bool:
    normalized_description = " ".join(description.split()).casefold()
    if not normalized_description:
        return False
    if isinstance(value, str):
        normalized_value = " ".join(value.split()).casefold()
        return normalized_description in normalized_value
    if isinstance(value, list):
        return any(_contains_description_text(item, description) for item in value)
    if isinstance(value, dict):
        return any(
            normalized_description in " ".join(key.split()).casefold()
            or _contains_description_text(item, description)
            for key, item in value.items()
        )
    return False
