"""Bounded LangGraph orchestration for controlled job-search services."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from enum import StrEnum
from typing import Any, Literal, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from backend.app.candidate_matching import CandidateMatchAssessment, CandidateMatchService, MatchOutcome
from backend.app.eligibility import EligibilityAssessment, EligibilityOutcome, assess_eligibility
from backend.app.job_analysis import JobAnalysisError, JobAnalysisService
from backend.app.job_requirements import JobRequirements
from backend.app.listing_normalizer import normalize_and_deduplicate_listings
from backend.app.profile_models import Profile
from backend.app.observability import elapsed_ms, emit_event, start_timer

MAX_ADAPTER_ATTEMPTS = 2


class RunStatus(StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class ListingStatus(StrEnum):
    suitable = "suitable"
    excluded = "excluded"
    uncertain = "uncertain"


class WorkflowFailureReason(StrEnum):
    discovery_failed = "discovery_failed"
    normalization_failed = "normalization_failed"
    analysis_failed = "analysis_failed"
    eligibility_failed = "eligibility_failed"
    matching_failed = "matching_failed"
    persistence_failed = "persistence_failed"


class RecoverableWorkflowError(Exception):
    """An adapter failure that permits one bounded retry."""

    def __init__(self, reason: str = "recoverable_adapter_error"):
        # Keep only a short machine-safe reason; never expose an exception string.
        self.reason = reason[:80] if reason else "recoverable_adapter_error"
        super().__init__(self.reason)


class DiscoveryAdapter(Protocol):
    def search(self, query: Mapping[str, JsonValue]) -> Sequence[Mapping[str, Any]]: ...


class PersistenceAdapter(Protocol):
    def save(self, result: "ListingWorkflowResult") -> str | None: ...


class ListingWorkflowResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing: dict[str, Any]
    status: ListingStatus
    requirements: JobRequirements
    eligibility: EligibilityAssessment
    matching: CandidateMatchAssessment | None = None
    persisted_ref: str | None = None
    review_status: Literal["unreviewed", "saved", "dismissed", "manual_review"] | None = None


class SearchWorkflowResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: RunStatus
    results: list[ListingWorkflowResult] = Field(default_factory=list)
    failure_reason: WorkflowFailureReason | None = None
    attempts: dict[str, int] = Field(default_factory=dict)
    persisted_refs: list[str] = Field(default_factory=list)


class SearchWorkflowState(TypedDict, total=False):
    """LangGraph state; description text is transient input only."""

    query: dict[str, JsonValue]
    profile: Profile
    run_id: str
    run_persistence: PersistenceAdapter
    status: RunStatus
    discovered: list[dict[str, Any]]
    normalized: list[dict[str, Any]]
    results: list[ListingWorkflowResult]
    persisted_refs: list[str]
    attempts: dict[str, int]
    failure_reason: WorkflowFailureReason | None
    result: SearchWorkflowResult


def build_search_workflow(
    discovery: DiscoveryAdapter,
    persistence: PersistenceAdapter,
    job_analysis: JobAnalysisService,
    candidate_matching: CandidateMatchService,
    eligibility: Callable[[Profile, JobRequirements], EligibilityAssessment] = assess_eligibility,
):
    """Build a graph using injected ports; it performs no I/O itself."""

    def instrument(stage: str, function: Callable[[SearchWorkflowState], dict[str, Any]]):
        def wrapped(state: SearchWorkflowState) -> dict[str, Any]:
            started = start_timer()
            try:
                update = function(state)
            except Exception:
                emit_event(
                    "workflow.stage",
                    duration_ms=elapsed_ms(started),
                    outcome="failed",
                    run_status="failed",
                    failure="internal_error",
                    stage=stage,
                )
                raise
            reason = update.get("failure_reason")
            failure = reason.value if isinstance(reason, WorkflowFailureReason) else None
            stage_status = update.get("status", state.get("status", RunStatus.running))
            run_status = stage_status.value if isinstance(stage_status, RunStatus) else "running"
            emit_event(
                "workflow.stage",
                duration_ms=elapsed_ms(started),
                outcome="failed" if run_status == "failed" else "succeeded",
                run_status=run_status,
                failure=failure,
                stage=stage,
            )
            return update

        return wrapped

    def initialize(state: SearchWorkflowState) -> dict[str, Any]:
        profile = Profile.model_validate(state["profile"].model_dump(mode="python"))
        return {
            "profile": profile,
            "query": dict(state["query"]),
            "status": RunStatus.running,
            "discovered": [],
            "normalized": [],
            "results": [],
            "persisted_refs": [],
            "attempts": {"discovery": 0, "persistence": 0},
            "failure_reason": None,
        }

    def discover(state: SearchWorkflowState) -> dict[str, Any]:
        attempts = 0
        while attempts < MAX_ADAPTER_ATTEMPTS:
            attempts += 1
            try:
                items = list(discovery.search(state["query"]))
                return {
                    "discovered": items,
                    "attempts": {**state["attempts"], "discovery": attempts},
                }
            except RecoverableWorkflowError:
                if attempts == MAX_ADAPTER_ATTEMPTS:
                    return {
                        "attempts": {**state["attempts"], "discovery": attempts},
                        "status": RunStatus.failed,
                        "failure_reason": WorkflowFailureReason.discovery_failed,
                    }
            except Exception:
                return {
                    "attempts": {**state["attempts"], "discovery": attempts},
                    "status": RunStatus.failed,
                    "failure_reason": WorkflowFailureReason.discovery_failed,
                }
        raise AssertionError("bounded discovery loop exited unexpectedly")

    def normalize(state: SearchWorkflowState) -> dict[str, Any]:
        try:
            records = normalize_and_deduplicate_listings(state["discovered"])
            return {"normalized": records}
        except Exception:
            return {
                "status": RunStatus.failed,
                "failure_reason": WorkflowFailureReason.normalization_failed,
            }

    def process(state: SearchWorkflowState) -> dict[str, Any]:
        results: list[ListingWorkflowResult] = []
        for record in state["normalized"]:
            try:
                description = record.get("job_description")
                if not isinstance(description, str):
                    raise ValueError("missing_job_description")
                requirements = job_analysis.analyze(
                    description, record.get("source_reference")
                )
                if _requirements_include_description(requirements, description):
                    raise ValueError("job_description_repeated_as_requirement")
            except Exception:
                return {
                    "results": results,
                    "status": RunStatus.failed,
                    "failure_reason": WorkflowFailureReason.analysis_failed,
                }

            try:
                eligibility_result = eligibility(state["profile"], requirements)
            except Exception:
                return {
                    "results": results,
                    "status": RunStatus.failed,
                    "failure_reason": WorkflowFailureReason.eligibility_failed,
                }

            if eligibility_result.outcome is EligibilityOutcome.excluded:
                results.append(
                    ListingWorkflowResult(
                        listing=_public_listing(record),
                        status=ListingStatus.excluded,
                        requirements=requirements,
                        eligibility=eligibility_result,
                    )
                )
                continue

            try:
                match = candidate_matching.assess(state["profile"], requirements)
            except Exception:
                return {
                    "results": results,
                    "status": RunStatus.failed,
                    "failure_reason": WorkflowFailureReason.matching_failed,
                }

            status = (
                ListingStatus.uncertain
                if eligibility_result.outcome is EligibilityOutcome.uncertain
                else ListingStatus.suitable
            )
            results.append(
                ListingWorkflowResult(
                    listing=_public_listing(record),
                    status=status,
                    requirements=requirements,
                    eligibility=eligibility_result,
                    matching=match,
                )
            )
        return {"results": results}

    def persist(state: SearchWorkflowState) -> dict[str, Any]:
        refs = list(state["persisted_refs"])
        attempts_total = state["attempts"].get("persistence", 0)
        updated_results = list(state["results"])
        active_persistence = state.get("run_persistence", persistence)
        for index, result in enumerate(updated_results):
            # Hard exclusions never enter the semantic persistence path. The
            # run-scoped adapter may accept an uncertain result but omit it
            # from durable #8 storage while preserving #16's adapter route.
            if result.status is ListingStatus.excluded:
                continue
            attempts = 0
            while attempts < MAX_ADAPTER_ATTEMPTS:
                attempts += 1
                attempts_total += 1
                try:
                    reference = active_persistence.save(result)
                    if reference is None:
                        break
                    if not isinstance(reference, str) or not reference.strip():
                        raise ValueError("invalid_persistence_reference")
                    updated_results[index] = result.model_copy(update={"persisted_ref": reference})
                    refs.append(reference)
                    break
                except RecoverableWorkflowError:
                    if attempts == MAX_ADAPTER_ATTEMPTS:
                        return {
                            "results": updated_results,
                            "persisted_refs": refs,
                            "attempts": {**state["attempts"], "persistence": attempts_total},
                            "status": RunStatus.failed,
                            "failure_reason": WorkflowFailureReason.persistence_failed,
                        }
                except Exception:
                    return {
                        "results": updated_results,
                        "persisted_refs": refs,
                        "attempts": {**state["attempts"], "persistence": attempts_total},
                        "status": RunStatus.failed,
                        "failure_reason": WorkflowFailureReason.persistence_failed,
                    }
        return {
            "results": updated_results,
            "persisted_refs": refs,
            "attempts": {**state["attempts"], "persistence": attempts_total},
        }

    def finalize(state: SearchWorkflowState) -> dict[str, Any]:
        status = state["status"]
        if status is not RunStatus.failed:
            status = RunStatus.completed
        result = SearchWorkflowResult(
            status=status,
            results=state["results"],
            failure_reason=state.get("failure_reason"),
            attempts=state["attempts"],
            persisted_refs=state["persisted_refs"],
        )
        return {"status": status, "result": result}

    def route_after_discovery(state: SearchWorkflowState) -> str:
        return "finalize" if state["status"] is RunStatus.failed else "normalize"

    def route_after_processing(state: SearchWorkflowState) -> str:
        return "finalize" if state["status"] is RunStatus.failed else "persist"

    def route_after_persistence(state: SearchWorkflowState) -> str:
        return "finalize"

    graph = StateGraph(SearchWorkflowState)
    graph.add_node("initialize", instrument("initialize", initialize))
    graph.add_node("discover", instrument("discover", discover))
    graph.add_node("normalize", instrument("normalize", normalize))
    graph.add_node("process", instrument("process", process))
    graph.add_node("persist", instrument("persist", persist))
    graph.add_node("finalize", instrument("finalize", finalize))
    graph.add_edge(START, "initialize")
    graph.add_edge("initialize", "discover")
    graph.add_conditional_edges("discover", route_after_discovery)
    graph.add_conditional_edges("normalize", lambda state: "finalize" if state["status"] is RunStatus.failed else "process")
    graph.add_conditional_edges("process", route_after_processing)
    graph.add_conditional_edges("persist", route_after_persistence)
    graph.add_edge("finalize", END)
    return graph.compile()


def run_search_workflow(
    workflow: Any,
    query: Mapping[str, JsonValue],
    profile: Profile,
    *,
    run_id: str | None = None,
    persistence_adapter: PersistenceAdapter | None = None,
) -> SearchWorkflowResult:
    """Run the compiled graph and return its validated terminal result."""
    initial_state: dict[str, Any] = {"query": dict(query), "profile": profile}
    if run_id is not None:
        initial_state["run_id"] = run_id
    if persistence_adapter is not None:
        initial_state["run_persistence"] = persistence_adapter
    final_state = workflow.invoke(initial_state)
    return SearchWorkflowResult.model_validate(final_state["result"].model_dump(mode="python"))


def _public_listing(record: Mapping[str, Any]) -> dict[str, Any]:
    """Exclude transient description/source-reference fields from persisted listing data."""
    return {key: value for key, value in record.items() if key not in {"job_description", "source_reference"}}


def _requirements_include_description(
    requirements: JobRequirements, job_description: str
) -> bool:
    """Prevent any full-description text from entering a criterion value."""
    normalized_description = " ".join(job_description.split()).casefold()
    if not normalized_description:
        return False

    def contains(value: Any) -> bool:
        if isinstance(value, str):
            return normalized_description in " ".join(value.split()).casefold()
        if isinstance(value, list):
            return any(contains(item) for item in value)
        if isinstance(value, dict):
            return any(
                normalized_description in " ".join(key.split()).casefold()
                or contains(item)
                for key, item in value.items()
            )
        return False

    return any(contains(criterion.value) for criterion in requirements.criteria)
