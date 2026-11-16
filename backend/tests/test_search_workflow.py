import unittest

from backend.app.candidate_matching import (
    CandidateEvidence,
    CandidateMatchAssessment,
    CriterionAssessment,
    CriterionStatus,
    MatchOutcome,
)
from backend.app.eligibility import (
    EligibilityAssessment,
    EligibilityCriterionResult,
    CriterionOutcome,
    EligibilityOutcome,
)
from backend.app.job_analysis import JobAnalysisError
from backend.app.job_requirements import (
    JobRequirements,
    Provenance,
    RequirementCategory,
    RequirementEvidence,
)
from backend.app.profile_models import Profile
from backend.app.search_workflow import (
    ListingStatus,
    RecoverableWorkflowError,
    RunStatus,
    WorkflowFailureReason,
    build_search_workflow,
    run_search_workflow,
)


def profile():
    return Profile.model_validate(
        {
            "skills": ["Python"],
            "experience_years": 5,
            "languages": [],
            "preferred_locations": [],
            "work_arrangement": "any",
        }
    )


def requirement(value, category="skill", provenance="explicit"):
    evidence = [] if provenance == "unknown" else [{"text": f"Evidence for {value}."}]
    return JobRequirements.model_validate(
        {
            "criteria": [
                {
                    "category": category,
                    "value": None if provenance == "unknown" else value,
                    "provenance": provenance,
                    "evidence": evidence,
                }
            ]
        }
    )


def discovered(source_id, description):
    return {
        "source": "Synthetic",
        "source_listing_id": source_id,
        "original_url": f"https://jobs.example/{source_id}",
        "title": f"Role {source_id}",
        "company_name": "Example Co",
        "location": "Amsterdam",
        "published_at": None,
        "first_seen_at": "2026-11-16T10:00:00Z",
        "last_seen_at": "2026-11-16T10:00:00Z",
        "job_description": description,
        "source_reference": f"https://jobs.example/{source_id}",
    }


class FakeDiscovery:
    def __init__(self, values=None, failures=0):
        self.values = values or []
        self.failures = failures
        self.calls = 0

    def search(self, query):
        self.calls += 1
        if self.calls <= self.failures:
            raise RecoverableWorkflowError("synthetic discovery transient")
        return list(self.values)


class FakePersistence:
    def __init__(self, failures=0, terminal=False):
        self.failures = failures
        self.terminal = terminal
        self.calls = 0
        self.saved = []

    def save(self, result):
        self.calls += 1
        if self.terminal:
            raise RuntimeError("synthetic persistence failure")
        if self.calls <= self.failures:
            raise RecoverableWorkflowError("synthetic persistence transient")
        self.saved.append(result)
        return f"saved:{result.listing['source_listing_id']}"


class RecordingRunPersistence:
    def __init__(self):
        self.saved = []

    def save(self, result):
        self.saved.append(result)
        return f"run-saved:{result.listing['source_listing_id']}"


class FakeAnalysis:
    def __init__(self, fail_on=None):
        self.fail_on = fail_on
        self.calls = []

    def analyze(self, description, source_reference=None):
        self.calls.append((description, source_reference))
        if description == self.fail_on:
            raise JobAnalysisError("provider_error")
        if description.startswith("Short role description:"):
            return requirement(f"Role posting: {description}")
        if description.startswith("FULL_DESCRIPTION_SENTINEL"):
            return requirement(description)
        if description == "excluded":
            return requirement("Berlin", "location")
        if description == "uncertain":
            return requirement(None, "language", "unknown")
        return requirement("Python", "skill")


class FakeEligibility:
    def __init__(self):
        self.calls = []

    def __call__(self, _profile, requirements):
        self.calls.append(requirements)
        criterion = requirements.criteria[0]
        if criterion.category is RequirementCategory.location:
            return EligibilityAssessment(
                outcome=EligibilityOutcome.excluded,
                reasons=["Berlin is outside preferred locations."],
                criteria=[
                    EligibilityCriterionResult(
                        category=criterion.category,
                        value=criterion.value,
                        provenance=criterion.provenance,
                        outcome=CriterionOutcome.conflict,
                        rule="location_exact",
                        reason="Berlin is outside preferred locations.",
                        job_evidence=criterion.evidence,
                    )
                ],
            )
        if criterion.provenance is Provenance.unknown:
            return EligibilityAssessment(
                outcome=EligibilityOutcome.uncertain,
                reasons=["Language requirement is unknown."],
                criteria=[
                    EligibilityCriterionResult(
                        category=criterion.category,
                        value=criterion.value,
                        provenance=criterion.provenance,
                        outcome=CriterionOutcome.uncertain,
                        rule="provenance",
                        reason="Language requirement is unknown.",
                    )
                ],
            )
        return EligibilityAssessment(
            outcome=EligibilityOutcome.suitable,
            reasons=[],
            criteria=[
                EligibilityCriterionResult(
                    category=criterion.category,
                    value=criterion.value,
                    provenance=criterion.provenance,
                    outcome=CriterionOutcome.compatible,
                    rule="skill_ignored",
                    reason="Semantic skill fit is delegated.",
                )
            ],
        )


class FakeMatching:
    def __init__(self):
        self.calls = 0

    def assess(self, _profile, _requirements):
        self.calls += 1
        criterion = CriterionAssessment(
            criterion_index=0,
            category="skill",
            provenance=Provenance.explicit,
            status=CriterionStatus.supported,
            supporting_evidence=[CandidateEvidence(field="skills", value="Python")],
            job_evidence=[RequirementEvidence(text="Evidence for Python.")],
        )
        return CandidateMatchAssessment(
            criteria=[criterion], outcome=MatchOutcome.match, score=0.9, uncertainty=False
        )


def build(discovery, persistence, analysis=None, eligibility=None, matching=None):
    return build_search_workflow(
        discovery=discovery,
        persistence=persistence,
        job_analysis=analysis or FakeAnalysis(),
        eligibility=eligibility or FakeEligibility(),
        candidate_matching=matching or FakeMatching(),
    )


class SearchWorkflowTest(unittest.TestCase):
    def test_success_reaches_persistence_and_returns_persisted_reference(self):
        discovery = FakeDiscovery([discovered("1", "suitable")])
        persistence = FakePersistence()
        matching = FakeMatching()
        workflow = build(discovery, persistence, matching=matching)

        result = run_search_workflow(workflow, {"keyword": "engineer"}, profile())

        self.assertEqual(result.status, RunStatus.completed)
        self.assertEqual(result.results[0].status, ListingStatus.suitable)
        self.assertEqual(result.results[0].persisted_ref, "saved:1")
        self.assertEqual(result.persisted_refs, ["saved:1"])
        self.assertEqual(len(persistence.saved), 1)
        self.assertEqual(matching.calls, 1)
        self.assertNotIn("job_description", result.results[0].listing)
        self.assertNotIn("source_reference", result.results[0].listing)

    def test_run_scoped_persistence_adapter_overrides_graph_default(self):
        workflow = build(
            FakeDiscovery([discovered("run-bound", "suitable")]),
            FakePersistence(),
        )
        run_persistence = RecordingRunPersistence()
        result = run_search_workflow(
            workflow,
            {"keyword": "engineer"},
            profile(),
            run_id="11111111-1111-4111-8111-111111111111",
            persistence_adapter=run_persistence,
        )
        self.assertEqual(result.persisted_refs, ["run-saved:run-bound"])
        self.assertEqual(len(run_persistence.saved), 1)

    def test_duplicate_discoveries_are_normalized_before_service_calls(self):
        first = discovered("same-id", "suitable")
        duplicate = discovered("same-id", "duplicate description")
        duplicate["title"] = "A duplicate title"
        discovery = FakeDiscovery([first, duplicate])
        persistence = FakePersistence()
        analysis = FakeAnalysis()
        matching = FakeMatching()

        result = run_search_workflow(
            build(discovery, persistence, analysis=analysis, matching=matching),
            {},
            profile(),
        )

        self.assertEqual(result.status, RunStatus.completed)
        self.assertEqual(len(result.results), 1)
        self.assertEqual(analysis.calls, [("suitable", first["source_reference"])])
        self.assertEqual(matching.calls, 1)
        self.assertEqual(len(persistence.saved), 1)

    def test_excluded_route_retains_reason_skips_matching_and_persistence(self):
        discovery = FakeDiscovery([discovered("2", "excluded")])
        persistence = FakePersistence()
        matching = FakeMatching()

        result = run_search_workflow(
            build(discovery, persistence, matching=matching), {}, profile()
        )

        self.assertEqual(result.status, RunStatus.completed)
        self.assertEqual(result.results[0].status, ListingStatus.excluded)
        self.assertIn("outside preferred locations", result.results[0].eligibility.reasons[0])
        self.assertIsNone(result.results[0].matching)
        self.assertEqual(matching.calls, 0)
        self.assertEqual(persistence.calls, 0)

    def test_uncertain_route_retains_reason_and_continues_through_persistence_adapter(self):
        discovery = FakeDiscovery([discovered("3", "uncertain")])
        persistence = FakePersistence()
        matching = FakeMatching()

        result = run_search_workflow(
            build(discovery, persistence, matching=matching), {}, profile()
        )

        self.assertEqual(result.status, RunStatus.completed)
        self.assertEqual(result.results[0].status, ListingStatus.uncertain)
        self.assertIn("unknown", result.results[0].eligibility.reasons[0])
        self.assertIsNotNone(result.results[0].matching)
        self.assertEqual(matching.calls, 1)
        self.assertEqual(persistence.calls, 1)

    def test_recoverable_discovery_error_retries_once_and_succeeds(self):
        discovery = FakeDiscovery([discovered("4", "suitable")], failures=1)
        result = run_search_workflow(build(discovery, FakePersistence()), {}, profile())

        self.assertEqual(result.status, RunStatus.completed)
        self.assertEqual(discovery.calls, 2)
        self.assertEqual(result.attempts["discovery"], 2)

    def test_discovery_retry_exhaustion_is_terminal_and_safe(self):
        discovery = FakeDiscovery([discovered("5", "suitable")], failures=2)
        result = run_search_workflow(build(discovery, FakePersistence()), {}, profile())

        self.assertEqual(result.status, RunStatus.failed)
        self.assertEqual(result.failure_reason, WorkflowFailureReason.discovery_failed)
        self.assertEqual(discovery.calls, 2)
        self.assertEqual(result.results, [])

    def test_recoverable_persistence_error_retries_once_then_succeeds(self):
        discovery = FakeDiscovery([discovered("6", "suitable")])
        persistence = FakePersistence(failures=1)

        result = run_search_workflow(build(discovery, persistence), {}, profile())

        self.assertEqual(result.status, RunStatus.completed)
        self.assertEqual(persistence.calls, 2)
        self.assertEqual(result.attempts["persistence"], 2)
        self.assertEqual(result.persisted_refs, ["saved:6"])

    def test_persistence_terminal_error_is_visible_and_preserves_partial_results(self):
        discovery = FakeDiscovery([discovered("7", "suitable")])
        result = run_search_workflow(
            build(discovery, FakePersistence(terminal=True)), {}, profile()
        )

        self.assertEqual(result.status, RunStatus.failed)
        self.assertEqual(result.failure_reason, WorkflowFailureReason.persistence_failed)
        self.assertEqual(result.results[0].status, ListingStatus.suitable)
        self.assertEqual(result.persisted_refs, [])

    def test_analysis_failure_is_terminal_without_leaking_description(self):
        description = "private synthetic posting text"
        result = run_search_workflow(
            build(
                FakeDiscovery([discovered("8", description)]),
                FakePersistence(),
                analysis=FakeAnalysis(fail_on=description),
            ),
            {},
            profile(),
        )

        self.assertEqual(result.status, RunStatus.failed)
        self.assertEqual(result.failure_reason, WorkflowFailureReason.analysis_failed)
        self.assertNotIn(description, str(result.model_dump(mode="json")))

    def test_full_description_cannot_become_a_persisted_requirement_value(self):
        description = "FULL_DESCRIPTION_SENTINEL. " + ("Synthetic private posting text. " * 30)
        persistence = FakePersistence()
        result = run_search_workflow(
            build(FakeDiscovery([discovered("full-description", description)]), persistence),
            {},
            profile(),
        )
        self.assertEqual(result.status, RunStatus.failed)
        self.assertEqual(result.failure_reason, WorkflowFailureReason.analysis_failed)
        self.assertEqual(persistence.calls, 0)
        self.assertNotIn(description, str(result.model_dump(mode="json")))

    def test_embedded_full_description_cannot_become_a_requirement_value(self):
        description = "Short role description: maintain internal APIs."
        persistence = FakePersistence()
        result = run_search_workflow(
            build(FakeDiscovery([discovered("embedded-description", description)]), persistence),
            {},
            profile(),
        )
        self.assertEqual(result.status, RunStatus.failed)
        self.assertEqual(result.failure_reason, WorkflowFailureReason.analysis_failed)
        self.assertEqual(persistence.calls, 0)
        self.assertNotIn(description, str(result.model_dump(mode="json")))


if __name__ == "__main__":
    unittest.main()
