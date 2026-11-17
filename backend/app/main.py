import os
import json
import math
from collections.abc import Sequence
from functools import lru_cache
from typing import Literal, Protocol
from uuid import uuid4

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from backend.app.health import HealthService
from backend.app.profile_models import Profile
from backend.app.profile_store import PostgresProfileStore
from backend.app.job_requirements import RequirementEvidence
from backend.app.search_run_repository import (
    ListingNotFoundError,
    PostgresSearchRunRepository,
    PersistedSearchRun,
    ReviewStatus,
    RunScopedPersistenceAdapter,
)
from backend.app.search_workflow import (
    ListingWorkflowResult,
    RunStatus,
    SearchWorkflowResult,
    run_search_workflow,
)
from backend.app.observability import (
    bind_request,
    bind_route,
    bind_run_id,
    emit_event,
    elapsed_ms,
    new_trace_id,
    reset_request,
    start_timer,
)

app = FastAPI(title="Personal AI Job Search Agent API")
_cors_origins = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def local_observability_middleware(request: Request, call_next):
    trace_id = new_trace_id()
    request.state.trace_id = trace_id
    tokens = bind_request(trace_id, request.method)
    started = start_timer()
    try:
        response = await call_next(request)
    except Exception:
        route = getattr(request.scope.get("route"), "path", "unmatched")
        bind_route(route)
        request.state.observability_failure_category = "internal_error"
        emit_event(
            "request.completed",
            status=500,
            duration_ms=elapsed_ms(started),
            outcome="failed",
            run_status="failed",
            failure="internal_error",
            run_id=getattr(request.state, "observability_run_id", None),
        )
        response = JSONResponse(status_code=500, content={"detail": "Internal server error"})
    else:
        route = getattr(request.scope.get("route"), "path", "unmatched")
        bind_route(route)
        status = response.status_code
        failure = getattr(request.state, "observability_failure_category", None)
        if status == 422 and failure is None:
            failure = "invalid_request"
        elif status == 404 and failure is None:
            failure = "not_found"
        elif 400 <= status < 500 and failure is None:
            failure = "client_error"
        elif status >= 500 and failure is None:
            failure = "internal_error"
        emit_event(
            "request.completed",
            status=status,
            duration_ms=elapsed_ms(started),
            outcome="succeeded" if status < 400 else "failed",
            run_status=getattr(request.state, "observability_run_status", None),
            failure=failure,
            run_id=getattr(request.state, "observability_run_id", None),
        )
    finally:
        reset_request(tokens)
    return response


class ProfileStore(Protocol):
    def get(self) -> Profile | None: ...
    def put(self, profile: Profile) -> Profile: ...


@lru_cache(maxsize=1)
def get_profile_store() -> ProfileStore:
    try:
        return PostgresProfileStore.from_environment()
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail="Profile storage unavailable") from error


def get_search_workflow():
    """Return the configured workflow, or None until its adapters are configured."""
    return None


@lru_cache(maxsize=1)
def get_search_run_repository() -> PostgresSearchRunRepository:
    try:
        return PostgresSearchRunRepository.from_environment()
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail="Search-run storage unavailable") from error


@lru_cache(maxsize=1)
def get_health_service() -> HealthService:
    return HealthService.from_environment()


@app.get("/health")
def health(request: Request, service: HealthService = Depends(get_health_service)) -> dict[str, str]:
    bind_route("/health")
    checker = getattr(service, "check_status", None)
    if checker is None:
        healthy = service.is_healthy()
        category = None if healthy else "database_unavailable"
    else:
        healthy, category = checker()
    emit_event(
        "readiness.checked",
        status=200 if healthy else 503,
        outcome="succeeded" if healthy else "failed",
        failure=category,
    )
    if not healthy:
        request.state.observability_failure_category = category
        raise HTTPException(status_code=503, detail="Service unavailable")
    return {"status": "healthy"}


@app.get("/profile", response_model=Profile)
def get_profile(store: ProfileStore = Depends(get_profile_store)) -> Profile:
    profile = store.get()
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile has not been saved")
    return profile


@app.put("/profile", response_model=Profile)
def put_profile(profile: Profile, store: ProfileStore = Depends(get_profile_store)) -> Profile:
    return store.put(profile)


class SearchRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: dict[str, JsonValue] = Field(min_length=1)


class SearchRunResponse(BaseModel):
    run_id: str
    status: RunStatus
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
    status: ReviewStatus


@app.put("/review-decisions", response_model=ReviewDecisionResponse)
def update_review_decision(
    payload: ReviewDecisionRequest,
    repository: PostgresSearchRunRepository = Depends(get_search_run_repository),
) -> ReviewDecisionResponse:
    try:
        status = repository.update_review_status(
            payload.source, payload.source_listing_id, payload.status
        )
    except ListingNotFoundError:
        raise HTTPException(status_code=404, detail="Listing not found") from None
    except Exception:
        raise HTTPException(status_code=503, detail="Review storage unavailable") from None
    return ReviewDecisionResponse(
        source=payload.source,
        source_listing_id=payload.source_listing_id,
        status=status,
    )


@app.get("/search-runs/{run_id}", response_model=PersistedSearchRun)
def get_search_run(
    run_id: str,
    repository: PostgresSearchRunRepository = Depends(get_search_run_repository),
) -> PersistedSearchRun:
    try:
        result = repository.get_run(run_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=404, detail="Search run not found") from None
    except Exception:
        raise HTTPException(status_code=503, detail="Search-run storage unavailable") from None
    if result is None:
        raise HTTPException(status_code=404, detail="Search run not found")
    return result


MAX_SEARCH_REQUEST_BYTES = 64 * 1024
MAX_RESPONSE_EVIDENCE_TEXT_LENGTH = 240


def _parse_json_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("JSON number is outside the supported range")
    return parsed


def _reject_json_constant(_value: str) -> None:
    raise ValueError("Non-standard JSON constant")


async def _read_search_request_body(request: Request) -> bytes:
    """Read at most one byte beyond the request limit."""
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > MAX_SEARCH_REQUEST_BYTES:
                raise HTTPException(status_code=413, detail="Search request body exceeds 64 KiB")
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid search request") from None

    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_SEARCH_REQUEST_BYTES:
            raise HTTPException(status_code=413, detail="Search request body exceeds 64 KiB")
        chunks.append(chunk)
    return b"".join(chunks)


def _safe_workflow_result(result: SearchWorkflowResult) -> SearchWorkflowResult:
    """Remove transient data and bound evidence quotations in returned listings."""
    safe_results = []
    for item in result.results:
        safe_listing = {
            key: value
            for key, value in item.listing.items()
            if key not in {"job_description", "source_reference"}
        }
        requirements = item.requirements.model_copy(
            update={
                "criteria": [
                    criterion.model_copy(
                        update={"evidence": _bound_evidence(criterion.evidence)}
                    )
                    for criterion in item.requirements.criteria
                ]
            }
        )
        eligibility = item.eligibility.model_copy(
            update={
                "criteria": [
                    criterion.model_copy(
                        update={"job_evidence": _bound_evidence(criterion.job_evidence)}
                    )
                    for criterion in item.eligibility.criteria
                ]
            }
        )
        matching = item.matching
        if matching is not None:
            matching = matching.model_copy(
                update={
                    "criteria": [
                        criterion.model_copy(
                            update={"job_evidence": _bound_evidence(criterion.job_evidence)}
                        )
                        for criterion in matching.criteria
                    ]
                }
            )
        safe_results.append(
            item.model_copy(
                update={
                    "listing": safe_listing,
                    "requirements": requirements,
                    "eligibility": eligibility,
                    "matching": matching,
                }
            )
        )
    return result.model_copy(update={"results": safe_results})


def _with_current_review_statuses(
    result: SearchWorkflowResult, repository: PostgresSearchRunRepository
) -> SearchWorkflowResult:
    updated = []
    for item in result.results:
        listing = item.listing
        source = listing.get("source")
        source_listing_id = listing.get("source_listing_id")
        if not item.persisted_ref or not isinstance(source, str) or not isinstance(source_listing_id, str):
            updated.append(item)
            continue
        try:
            review_status = repository.get_review_status(source, source_listing_id)
        except Exception:
            review_status = None
        updated.append(
            item.model_copy(
                update={"review_status": review_status.value if review_status is not None else None}
            )
        )
    return result.model_copy(update={"results": updated})


def _bound_evidence(evidence: Sequence[RequirementEvidence]) -> list[RequirementEvidence]:
    bounded = []
    for entry in evidence:
        text = entry.text
        if text is not None and len(text) > MAX_RESPONSE_EVIDENCE_TEXT_LENGTH:
            text = text[: MAX_RESPONSE_EVIDENCE_TEXT_LENGTH - 1].rstrip() + "…"
        bounded.append(entry.model_copy(update={"text": text}))
    return bounded


@app.post("/search-runs", response_model=SearchRunResponse)
async def create_search_run(
    request: Request,
    store: ProfileStore = Depends(get_profile_store),
    workflow=Depends(get_search_workflow),
    repository: PostgresSearchRunRepository = Depends(get_search_run_repository),
) -> SearchRunResponse | JSONResponse:
    bind_route("/search-runs")
    body = await _read_search_request_body(request)
    try:
        raw_payload = json.loads(
            body,
            parse_float=_parse_json_float,
            parse_constant=_reject_json_constant,
        )
        payload = SearchRunRequest.model_validate(raw_payload)
    except (ValueError, UnicodeDecodeError, ValidationError):
        raise HTTPException(status_code=422, detail="Invalid search request") from None

    if workflow is None:
        request.state.observability_failure_category = "workflow_unavailable"
        raise HTTPException(status_code=503, detail="Search workflow unavailable")

    try:
        profile = store.get()
    except Exception:
        request.state.observability_failure_category = "profile_unavailable"
        raise HTTPException(status_code=503, detail="Profile storage unavailable") from None
    if profile is None:
        request.state.observability_failure_category = "not_found"
        raise HTTPException(status_code=404, detail="Profile has not been saved")

    run_id = str(uuid4())
    bind_run_id(run_id)
    request.state.observability_run_id = run_id
    try:
        repository.create_run(run_id, payload.query)
        repository.mark_running(run_id)
    except Exception:
        request.state.observability_failure_category = "database_unavailable"
        request.state.observability_run_status = "failed"
        _try_finish_run(repository, run_id, RunStatus.failed)
        raise HTTPException(status_code=503, detail="Search-run storage unavailable") from None

    try:
        result = run_search_workflow(
            workflow,
            payload.query,
            profile,
            run_id=run_id,
            persistence_adapter=RunScopedPersistenceAdapter(repository, run_id),
        )
    except Exception:
        # Workflow exception details can contain model prompts or source payloads.
        request.state.observability_failure_category = "workflow_failed"
        request.state.observability_run_status = "failed"
        _try_finish_run(repository, run_id, RunStatus.failed)
        return _failed_search_response(run_id, "workflow_failed", [])

    result = _with_current_review_statuses(_safe_workflow_result(result), repository)
    if result.status is RunStatus.failed:
        request.state.observability_failure_category = (
            result.failure_reason.value if result.failure_reason else "workflow_failed"
        )
        request.state.observability_run_status = "failed"
        _try_finish_run(repository, run_id, RunStatus.failed)
        return _failed_search_response(
            run_id,
            result.failure_reason.value if result.failure_reason else "workflow_failed",
            result.results,
        )
    if result.status is not RunStatus.completed:
        request.state.observability_failure_category = "workflow_nonterminal"
        request.state.observability_run_status = "failed"
        _try_finish_run(repository, run_id, RunStatus.failed)
        return _failed_search_response(run_id, "workflow_nonterminal", result.results)
    try:
        repository.finish_run(run_id, RunStatus.completed)
    except Exception:
        request.state.observability_failure_category = "persistence_failed"
        request.state.observability_run_status = "failed"
        _try_finish_run(repository, run_id, RunStatus.failed)
        return _failed_search_response(run_id, "persistence_failed", result.results)
    request.state.observability_run_status = "completed"
    return SearchRunResponse(
        run_id=run_id,
        status=RunStatus.completed,
        results=result.results,
        failure_reason=None,
    )


def _failed_search_response(
    run_id: str, failure_reason: str, results: list[ListingWorkflowResult]
) -> JSONResponse:
    payload = SearchRunResponse(
        run_id=run_id,
        status=RunStatus.failed,
        results=results,
        failure_reason=failure_reason,
    )
    return JSONResponse(status_code=502, content=payload.model_dump(mode="json"))


def _try_finish_run(repository, run_id: str, status: RunStatus) -> None:
    try:
        repository.finish_run(run_id, status)
    except Exception:
        # Preserve the original failure and never expose the database exception.
        return


def main() -> None:
    uvicorn.run(
        "backend.app.main:app",
        host=os.environ.get("API_HOST", "127.0.0.1"),
        port=int(os.environ.get("API_PORT", "8000")),
        access_log=False,
    )


if __name__ == "__main__":
    main()
