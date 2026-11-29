"""HTTP models shared by the local API routers."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.profile_models import Profile
from backend.app.search_run_repository import PersistedSearchRun
from backend.app.search_workflow import ListingWorkflowResult, RunStatus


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


__all__ = ["Profile", "PersistedSearchRun", "RunStatus", "SearchQuery", "SearchRunRequest", "SearchRunResponse", "ReviewDecisionRequest", "ReviewDecisionResponse"]
