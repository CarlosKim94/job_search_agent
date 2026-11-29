"""FastAPI routes for the local, in-memory implementation."""

from fastapi import APIRouter, HTTPException, Request

from backend.app.models import (
    Profile,
    PersistedSearchRun,
    ReviewDecisionRequest,
    ReviewDecisionResponse,
    SearchRunRequest,
    SearchRunResponse,
)
from backend.app.store import store

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@router.get("/profile", response_model=Profile)
def get_profile() -> Profile:
    if store.profile is None:
        raise HTTPException(status_code=404, detail="Profile has not been saved")
    return store.profile


@router.put("/profile", response_model=Profile)
def put_profile(profile: Profile) -> Profile:
    return store.save_profile(profile)


@router.post("/search-runs", response_model=SearchRunResponse)
async def create_search_run(request: Request, payload: SearchRunRequest) -> SearchRunResponse:
    if len(await request.body()) > 64 * 1024:
        raise HTTPException(status_code=413, detail="Search request body exceeds 64 KiB")
    run = store.create_search_run(payload.query.keywords, payload.query.region)
    return SearchRunResponse(
        run_id=run.run_id,
        status="completed",
        results=store.get_demo_results(run.run_id) or [],
        failure_reason=None,
    )


@router.get("/search-runs/{run_id}", response_model=PersistedSearchRun)
def get_search_run(run_id: str) -> PersistedSearchRun:
    result = store.get_run(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Search run not found")
    return result


@router.put("/review-decisions", response_model=ReviewDecisionResponse)
def update_review_decision(payload: ReviewDecisionRequest) -> ReviewDecisionResponse:
    status = store.decide(payload.source, payload.source_listing_id, payload.status)
    if status is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    return ReviewDecisionResponse(
        source=payload.source,
        source_listing_id=payload.source_listing_id,
        status=status.value,
    )
