"""Opt-in, local-only JSONL telemetry with an allowlisted schema."""

from __future__ import annotations

import contextvars
import json
import os
import sys
from datetime import datetime, timezone
from time import perf_counter
from typing import Any
from uuid import UUID, uuid4

_trace_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("trace_id", default=None)
_run_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("run_id", default=None)
_route: contextvars.ContextVar[str] = contextvars.ContextVar("route", default="unmatched")
_method: contextvars.ContextVar[str] = contextvars.ContextVar("method", default="OTHER")

SAFE_FAILURE_CATEGORIES = frozenset(
    {
        "client_error",
        "invalid_request",
        "not_found",
        "profile_unavailable",
        "database_unavailable",
        "migration_not_current",
        "readiness_unconfigured",
        "workflow_unavailable",
        "workflow_failed",
        "discovery_failed",
        "normalization_failed",
        "analysis_failed",
        "eligibility_failed",
        "matching_failed",
        "persistence_failed",
        "workflow_nonterminal",
        "internal_error",
    }
)
SAFE_STAGES = frozenset({"initialize", "discover", "normalize", "process", "persist", "finalize"})
SAFE_ROUTES = frozenset(
    {
        "/health",
        "/profile",
        "/review-decisions",
        "/search-runs",
        "/search-runs/{run_id}",
        "unmatched",
    }
)
SAFE_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"})


def enabled() -> bool:
    return os.environ.get("APP_OBSERVABILITY_ENABLED") == "1"


def new_trace_id() -> str:
    return str(uuid4())


def bind_request(trace_id: str, method: str) -> tuple[Any, ...]:
    safe_method = method if method in SAFE_METHODS else "OTHER"
    return (
        _trace_id.set(trace_id),
        _run_id.set(None),
        _route.set("unmatched"),
        _method.set(safe_method),
    )


def reset_request(tokens: tuple[Any, ...]) -> None:
    for variable, token in zip((_method, _route, _run_id, _trace_id), reversed(tokens)):
        variable.reset(token)


def bind_route(route: str) -> Any:
    return _route.set(route if route in SAFE_ROUTES else "unmatched")


def bind_run_id(run_id: str) -> Any:
    try:
        safe_id = str(UUID(run_id))
    except (ValueError, TypeError, AttributeError):
        safe_id = None
    return _run_id.set(safe_id)


def reset_run_id(token: Any) -> None:
    _run_id.reset(token)


def current_run_id() -> str | None:
    return _run_id.get()


def failure_category(value: str | None) -> str | None:
    return value if value in SAFE_FAILURE_CATEGORIES else None


def emit_event(
    event: str,
    *,
    status: int | None = None,
    duration_ms: float | None = None,
    outcome: str | None = None,
    run_status: str | None = None,
    failure: str | None = None,
    stage: str | None = None,
    run_id: str | None = None,
) -> None:
    """Write only fields from the fixed telemetry schema to local stdout."""
    if not enabled():
        return
    if event not in {"request.completed", "workflow.stage", "readiness.checked"}:
        return
    if stage is not None and stage not in SAFE_STAGES:
        return
    if outcome is not None and outcome not in {"succeeded", "failed", "running"}:
        outcome = "failed"
    if run_status is not None and run_status not in {"pending", "running", "completed", "failed"}:
        run_status = None
    safe_status = status if isinstance(status, int) and 100 <= status <= 599 else None
    safe_duration = round(max(0.0, duration_ms), 3) if isinstance(duration_ms, (int, float)) else None
    item = {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "event": event,
        "trace_id": _trace_id.get(),
        "route": _route.get(),
        "method": _method.get(),
        "status": safe_status,
        "duration_ms": safe_duration,
        "outcome": outcome,
        "run_status": run_status,
        "failure_category": failure_category(failure),
        "run_id": _run_id.get() if run_id is None else (str(UUID(run_id)) if _is_uuid(run_id) else None),
        "stage": stage,
    }
    sys.stdout.write(json.dumps(item, separators=(",", ":"), ensure_ascii=True) + "\n")
    sys.stdout.flush()


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
        return True
    except (ValueError, TypeError, AttributeError):
        return False


def start_timer() -> float:
    return perf_counter()


def elapsed_ms(start: float) -> float:
    return (perf_counter() - start) * 1000
