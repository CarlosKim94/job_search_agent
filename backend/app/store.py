"""Process-local store and clearly labeled synthetic demo listings."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from backend.app.eligibility import EligibilityAssessment, EligibilityOutcome
from backend.app.job_requirements import JobRequirements
from backend.app.profile_models import Profile
from backend.app.search_run_repository import (
    PersistedListingResult,
    PersistedSearchRun,
    ReviewStatus,
)
from backend.app.search_workflow import ListingStatus, ListingWorkflowResult, RunStatus


class InMemoryStore:
    """Volatile store. Data is reset whenever the backend process restarts."""

    def __init__(self) -> None:
        self.profile: Profile | None = None
        self.runs: dict[str, PersistedSearchRun] = {}
        self._results: dict[str, list[ListingWorkflowResult]] = {}
        self.review_statuses: dict[tuple[str, str], ReviewStatus] = {}
        self.demo_listings = [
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
        ]

    def save_profile(self, profile: Profile) -> Profile:
        self.profile = profile
        return profile

    def create_search_run(self, keywords: list[str], region: str) -> PersistedSearchRun:
        terms = [term.casefold() for term in keywords]
        location = region.casefold().strip()
        selected = [
            item for item in self.demo_listings
            if all(term in f"{item['title']} {item['location']}".casefold() for term in terms)
            and (not location or location in str(item["location"]).casefold())
        ]
        results = [
            ListingWorkflowResult(
                listing=item,
                status=ListingStatus.uncertain,
                requirements=JobRequirements(criteria=[]),
                eligibility=EligibilityAssessment(
                    outcome=EligibilityOutcome.uncertain,
                    criteria=[],
                    reasons=["Synthetic demo data only; no real vacancy or requirements were assessed."],
                ),
                matching=None,
                review_status="unreviewed",
            )
            for item in selected
        ]
        run_id = str(uuid4())
        now = datetime.now(timezone.utc)
        run = PersistedSearchRun(
            run_id=run_id,
            query={"keywords": keywords, "region": region},
            status=RunStatus.completed,
            started_at=now,
            completed_at=now,
            results=[
                PersistedListingResult(
                    listing=item,
                    requirements=[],
                    match_outcome="unknown",
                    score=None,
                    review_status=ReviewStatus.unreviewed,
                    analysis_version=None,
                )
                for item in selected
            ],
            eligibility_explanations_available=False,
        )
        self.runs[run_id] = run
        self._results[run_id] = results
        for item in selected:
            self.review_statuses.setdefault(
                (item["source"], item["source_listing_id"]), ReviewStatus.unreviewed
            )
        return run

    def get_run(self, run_id: str) -> PersistedSearchRun | None:
        run = self.runs.get(run_id)
        if run is None:
            return None
        refreshed = [
            result.model_copy(
                update={
                    "review_status": self.review_statuses.get(
                        (str(result.listing.get("source")), str(result.listing.get("source_listing_id"))),
                        result.review_status,
                    )
                }
            )
            for result in run.results
        ]
        return run.model_copy(update={"results": refreshed})

    def get_demo_results(self, run_id: str) -> list[ListingWorkflowResult] | None:
        return self._results.get(run_id)

    def decide(self, source: str, listing_id: str, status: str) -> ReviewStatus | None:
        key = (source, listing_id)
        if key not in self.review_statuses:
            return None
        self.review_statuses[key] = ReviewStatus(status)
        return self.review_statuses[key]


store = InMemoryStore()
