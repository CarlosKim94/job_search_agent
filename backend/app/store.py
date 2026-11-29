"""SQLAlchemy-backed application store with clearly labeled demo listings."""

from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock
from uuid import uuid4

from sqlalchemy import select

from backend.app.database import Database
from backend.app.db_models import Base, CandidateProfileRow, DemoListingRow, SearchRunRow
from backend.app.eligibility import EligibilityAssessment, EligibilityOutcome
from backend.app.job_requirements import JobRequirements
from backend.app.profile_models import Profile
from backend.app.models import (
    PersistedListingResult,
    PersistedSearchRun,
    ReviewStatus,
)
from backend.app.search_workflow import ListingStatus, ListingWorkflowResult, RunStatus

PROFILE_KEY = "candidate"
DEMO_LISTINGS = (
    {
        "source": "Synthetic demo data",
        "source_listing_id": "demo-software-engineer-nl",
        "title": "Sample listing: Software Engineer",
        "company_name": "Example company (fictional)",
        "location": "Amsterdam, Netherlands",
        "original_url": None,
        "sample_data": True,
    },
    {
        "source": "Synthetic demo data",
        "source_listing_id": "demo-data-engineer-de",
        "title": "Sample listing: Data Engineer",
        "company_name": "Example company (fictional)",
        "location": "Berlin, Germany",
        "original_url": None,
        "sample_data": True,
    },
)


class SQLAlchemyStore:
    """Persist profile, search-run, listing, and review state via SQLAlchemy."""

    def __init__(self, database: Database | None = None) -> None:
        self.database = database or Database()
        self._initialized = False
        self._initialize_lock = Lock()

    def initialize(self) -> None:
        if self._initialized:
            return
        with self._initialize_lock:
            if self._initialized:
                return
            Base.metadata.create_all(self.database.engine)
            with self.database.sessions.begin() as session:
                for listing in DEMO_LISTINGS:
                    existing = session.get(DemoListingRow, listing["source_listing_id"])
                    if existing is None:
                        session.add(
                            DemoListingRow(
                                listing_id=listing["source_listing_id"],
                                source=listing["source"],
                                payload=dict(listing),
                                review_status=ReviewStatus.unreviewed.value,
                            )
                        )
            self._initialized = True

    def get_profile(self) -> Profile | None:
        self.initialize()
        with self.database.sessions() as session:
            row = session.get(CandidateProfileRow, PROFILE_KEY)
            return Profile.model_validate(row.payload) if row else None

    def save_profile(self, profile: Profile) -> Profile:
        self.initialize()
        validated = Profile.model_validate(profile.model_dump(mode="python"))
        with self.database.sessions.begin() as session:
            row = session.get(CandidateProfileRow, PROFILE_KEY)
            if row is None:
                row = CandidateProfileRow(profile_key=PROFILE_KEY, payload={})
                session.add(row)
            row.payload = validated.model_dump(mode="json")
        return validated

    def create_search_run(self, keywords: list[str], region: str) -> PersistedSearchRun:
        self.initialize()
        terms = [term.casefold() for term in keywords]
        normalized_region = region.casefold().strip()
        run_id = str(uuid4())
        now = datetime.now(timezone.utc)
        with self.database.sessions.begin() as session:
            listings = list(session.scalars(select(DemoListingRow).order_by(DemoListingRow.listing_id)))
            selected = [
                listing
                for listing in listings
                if all(
                    term in f"{listing.payload['title']} {listing.payload['location']}".casefold()
                    for term in terms
                )
                and (
                    not normalized_region
                    or normalized_region in str(listing.payload["location"]).casefold()
                )
            ]
            response_results = [
                ListingWorkflowResult(
                    listing=dict(listing.payload),
                    status=ListingStatus.uncertain,
                    requirements=JobRequirements(criteria=[]),
                    eligibility=EligibilityAssessment(
                        outcome=EligibilityOutcome.uncertain,
                        criteria=[],
                        reasons=["Synthetic demo data only; no real vacancy or requirements were assessed."],
                    ),
                    matching=None,
                    persisted_ref=f"{run_id}:{listing.listing_id}",
                    review_status=listing.review_status,
                )
                for listing in selected
            ]
            persisted_results = [
                PersistedListingResult(
                    listing=dict(listing.payload),
                    requirements=[],
                    match_outcome="unknown",
                    score=None,
                    review_status=ReviewStatus(listing.review_status),
                    analysis_version=None,
                )
                for listing in selected
            ]
            run = PersistedSearchRun(
                run_id=run_id,
                query={"keywords": keywords, "region": region},
                status=RunStatus.completed,
                started_at=now,
                completed_at=now,
                results=persisted_results,
                eligibility_explanations_available=False,
            )
            session.add(
                SearchRunRow(
                    run_id=run_id,
                    query={"keywords": keywords, "region": region},
                    status=RunStatus.completed.value,
                    started_at=now,
                    completed_at=now,
                    response_results=[item.model_dump(mode="json") for item in response_results],
                    persisted_results=[item.model_dump(mode="json") for item in persisted_results],
                    eligibility_explanations_available=False,
                )
            )
        return run

    def get_run(self, run_id: str) -> PersistedSearchRun | None:
        self.initialize()
        with self.database.sessions() as session:
            row = session.get(SearchRunRow, run_id)
            if row is None:
                return None
            results = []
            for stored in row.persisted_results:
                result = PersistedListingResult.model_validate(stored)
                listing_id = str(result.listing.get("source_listing_id", ""))
                listing_row = session.get(DemoListingRow, listing_id)
                if listing_row is not None:
                    result = result.model_copy(
                        update={"review_status": ReviewStatus(listing_row.review_status)}
                    )
                results.append(result)
            return PersistedSearchRun(
                run_id=row.run_id,
                query=row.query,
                status=RunStatus(row.status),
                started_at=row.started_at,
                completed_at=row.completed_at,
                results=results,
                eligibility_explanations_available=row.eligibility_explanations_available,
            )

    def get_results(self, run_id: str) -> list[ListingWorkflowResult] | None:
        self.initialize()
        with self.database.sessions() as session:
            row = session.get(SearchRunRow, run_id)
            if row is None:
                return None
            return [ListingWorkflowResult.model_validate(item) for item in row.response_results]

    def update_review(self, source: str, listing_id: str, status: str) -> ReviewStatus | None:
        self.initialize()
        with self.database.sessions.begin() as session:
            row = session.get(DemoListingRow, listing_id)
            if row is None or row.source != source:
                return None
            row.review_status = ReviewStatus(status).value
            return ReviewStatus(row.review_status)


store = SQLAlchemyStore()


def get_store() -> SQLAlchemyStore:
    return store
