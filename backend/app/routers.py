"""FastAPI routes for the local SQLAlchemy implementation."""

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.app.models import (
    Profile,
    PersistedSearchRun,
    ReviewDecisionRequest,
    ReviewDecisionResponse,
    SearchRunRequest,
    SearchRunResponse,
)
from backend.app.store import SQLAlchemyStore, get_store

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@router.get("/profile", response_model=Profile)
def get_profile(store: SQLAlchemyStore = Depends(get_store)) -> Profile:
    profile = store.get_profile()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile has not been saved")
    return profile


@router.put("/profile", response_model=Profile)
def put_profile(profile: Profile, store: SQLAlchemyStore = Depends(get_store)) -> Profile:
    return store.save_profile(profile)


@router.post("/search-runs", response_model=SearchRunResponse)
async def create_search_run(
    request: Request,
    payload: SearchRunRequest,
    store: SQLAlchemyStore = Depends(get_store),
) -> SearchRunResponse:
    if len(await request.body()) > 64 * 1024:
        raise HTTPException(status_code=413, detail="Search request body exceeds 64 KiB")
    run = store.create_search_run(payload.query.keywords, payload.query.region)
    return SearchRunResponse(
        run_id=run.run_id,
        status="completed",
        results=store.get_results(run.run_id) or [],
        failure_reason=None,
    )


@router.get("/search-runs/{run_id}", response_model=PersistedSearchRun)
def get_search_run(run_id: str, store: SQLAlchemyStore = Depends(get_store)) -> PersistedSearchRun:
    result = store.get_run(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Search run not found")
    return result


@router.put("/review-decisions", response_model=ReviewDecisionResponse)
def update_review_decision(
    payload: ReviewDecisionRequest,
    store: SQLAlchemyStore = Depends(get_store),
) -> ReviewDecisionResponse:
    status = store.update_review(payload.source, payload.source_listing_id, payload.status)
    if status is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    return ReviewDecisionResponse(
        source=payload.source,
        source_listing_id=payload.source_listing_id,
        status=status.value,
    )
