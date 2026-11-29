"""HTTP models shared by the local API routers."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from backend.app.candidate_matching import MatchOutcome
from backend.app.job_requirements import Provenance
from backend.app.profile_models import Profile
from backend.app.search_workflow import ListingWorkflowResult, RunStatus


class ReviewStatus(StrEnum):
    unreviewed = "unreviewed"
    saved = "saved"
    dismissed = "dismissed"
    manual_review = "manual_review"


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


class SearchQuery(BaseModel):
    model_config = ConfigDict(extra="allow")

    keywords: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)
    region: str


class SearchRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: SearchQuery


class SearchRunResponse(BaseModel):
    run_id: str
    status: Literal["completed", "failed"]
    results: list[ListingWorkflowResult]
    failure_reason: str | None = None


class ReviewDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=100)
    source_listing_id: str = Field(min_length=1, max_length=255)
    status: Literal["saved", "dismissed", "manual_review"]


class ReviewDecisionResponse(BaseModel):
    source: str
    source_listing_id: str
    status: Literal["unreviewed", "saved", "dismissed", "manual_review"]


__all__ = [
    "Profile",
    "PersistedListingResult",
    "PersistedRequirement",
    "PersistedSearchRun",
    "ReviewStatus",
    "SearchQuery",
    "SearchRunRequest",
    "SearchRunResponse",
    "ReviewDecisionRequest",
    "ReviewDecisionResponse",
]
