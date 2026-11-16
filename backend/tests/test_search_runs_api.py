import unittest
from uuid import UUID

from fastapi.testclient import TestClient

from backend.app.candidate_matching import (
    CandidateEvidence,
    CandidateMatchAssessment,
    CriterionAssessment,
    CriterionStatus,
    MatchOutcome,
)
from backend.app.eligibility import (
    CriterionOutcome,
    EligibilityAssessment,
    EligibilityCriterionResult,
    EligibilityOutcome,
)
from backend.app.main import (
    app,
    get_profile_store,
    get_search_run_repository,
    get_search_workflow,
)
from backend.app.profile_models import Profile
from backend.app.job_requirements import (
    JobRequirement,
    JobRequirements,
    RequirementEvidence,
)
from backend.app.search_workflow import (
    ListingStatus,
    ListingWorkflowResult,
    RunStatus,
    SearchWorkflowResult,
    WorkflowFailureReason,
)


PROFILE = Profile.model_validate(
    {
        "skills": ["Python"],
        "experience_years": 5,
        "languages": [],
        "preferred_locations": [],
        "work_arrangement": "any",
    }
)
FULL_PRIVATE_DESCRIPTION = "PRIVATE FULL DESCRIPTION. " + ("A very detailed role requirement. " * 30)


def listing_result():
    return ListingWorkflowResult(
        listing={
            "source": "Synthetic",
            "source_listing_id": "role-1",
            "title": "Engineer",
            "job_description": FULL_PRIVATE_DESCRIPTION,
            "source_reference": "PRIVATE SOURCE REFERENCE",
        },
        status=ListingStatus.suitable,
        requirements=JobRequirements(
            criteria=[
                JobRequirement(
                    category="role",
                    value="Engineer",
                    provenance="explicit",
                    evidence=[RequirementEvidence(text=FULL_PRIVATE_DESCRIPTION)],
                )
            ]
        ),
        eligibility=EligibilityAssessment(
            outcome=EligibilityOutcome.suitable,
            reasons=[],
            criteria=[
                EligibilityCriterionResult(
                    category="role",
                    value="Engineer",
                    provenance="explicit",
                    outcome=CriterionOutcome.compatible,
                    rule="test",
                    reason="Compatible.",
                    job_evidence=[RequirementEvidence(text=FULL_PRIVATE_DESCRIPTION)],
                )
            ],
        ),
        matching=CandidateMatchAssessment(
            criteria=[
                CriterionAssessment(
                    criterion_index=0,
                    category="skill",
                    provenance="explicit",
                    status=CriterionStatus.supported,
                    supporting_evidence=[CandidateEvidence(field="skills", value="Python")],
                    job_evidence=[RequirementEvidence(text=FULL_PRIVATE_DESCRIPTION)],
                )
            ],
            outcome=MatchOutcome.match,
            score=0.9,
            uncertainty=False,
        ),
    )


class MemoryProfileStore:
    def __init__(self, profile=PROFILE):
        self.profile = profile
        self.get_calls = 0

    def get(self):
        self.get_calls += 1
        return self.profile


class ControlledWorkflow:
    def __init__(self, result=None, error=None):
        self.result = result or SearchWorkflowResult(status=RunStatus.completed, results=[])
        self.error = error
        self.persist_result = None
        self.calls = []

    def invoke(self, state):
        self.calls.append(state)
        if self.error is not None:
            raise self.error
        if self.persist_result is not None:
            state["run_persistence"].save(self.persist_result)
        return {"result": self.result}


class MemorySearchRunRepository:
    def __init__(self):
        self.runs = {}
        self.saved = []

    def create_run(self, run_id, query):
        self.runs[str(run_id)] = {"query": query, "status": "pending"}

    def mark_running(self, run_id):
        self.runs[str(run_id)]["status"] = "running"

    def save_result(self, run_id, result):
        self.saved.append((str(run_id), result))
        return f"saved:{result.listing['source_listing_id']}"

    def finish_run(self, run_id, status):
        self.runs[str(run_id)]["status"] = str(status)


class SearchRunsApiTest(unittest.TestCase):
    def setUp(self):
        self.store = MemoryProfileStore()
        self.workflow = ControlledWorkflow()
        self.repository = MemorySearchRunRepository()
        app.dependency_overrides[get_profile_store] = lambda: self.store
        app.dependency_overrides[get_search_workflow] = lambda: self.workflow
        app.dependency_overrides[get_search_run_repository] = lambda: self.repository
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_success_passes_query_and_profile_once_and_returns_run_id(self):
        query = {"keywords": ["Python", {"include": True}], "region": "NL"}
        response = self.client.post("/search-runs", json={"query": query})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        UUID(body["run_id"])
        self.assertEqual(body["status"], "completed")
        self.assertEqual(body["results"], [])
        self.assertEqual(body["failure_reason"], None)
        self.assertEqual(len(self.workflow.calls), 1)
        workflow_state = self.workflow.calls[0]
        self.assertEqual(workflow_state["query"], query)
        self.assertEqual(workflow_state["profile"], PROFILE)
        self.assertEqual(workflow_state["run_id"], body["run_id"])
        self.assertEqual(str(workflow_state["run_persistence"].run_id), body["run_id"])
        self.assertEqual(self.repository.runs[body["run_id"]]["query"], query)
        self.assertEqual(self.repository.runs[body["run_id"]]["status"], "completed")
        self.assertEqual(self.store.get_calls, 1)

    def test_completed_result_preserves_listing_status_and_strips_transient_fields(self):
        self.workflow.result = SearchWorkflowResult(status=RunStatus.completed, results=[listing_result()])
        response = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}})
        self.assertEqual(response.status_code, 200)
        item = response.json()["results"][0]
        self.assertEqual(item["status"], "suitable")
        self.assertEqual(item["listing"]["title"], "Engineer")
        self.assertNotIn("job_description", item["listing"])
        self.assertNotIn("source_reference", item["listing"])
        evidence_text = item["requirements"]["criteria"][0]["evidence"][0]["text"]
        self.assertLessEqual(len(evidence_text), 240)
        self.assertNotEqual(evidence_text, FULL_PRIVATE_DESCRIPTION)
        for evidence in (
            item["eligibility"]["criteria"][0]["job_evidence"][0],
            item["matching"]["criteria"][0]["job_evidence"][0],
        ):
            self.assertLessEqual(len(evidence["text"]), 240)
            self.assertNotEqual(evidence["text"], FULL_PRIVATE_DESCRIPTION)
        self.assertNotIn(FULL_PRIVATE_DESCRIPTION, response.text)
        self.assertNotIn("PRIVATE SOURCE REFERENCE", response.text)

    def test_workflow_persistence_is_scoped_to_the_response_run_identifier(self):
        self.workflow.persist_result = listing_result()
        response = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}})
        self.assertEqual(response.status_code, 200)
        run_id, saved_result = self.repository.saved[0]
        self.assertEqual(run_id, response.json()["run_id"])
        self.assertEqual(saved_result.listing["source_listing_id"], "role-1")

    def test_terminal_failure_returns_safe_workflow_failure_reason(self):
        self.workflow.result = SearchWorkflowResult(
            status=RunStatus.failed,
            results=[],
            failure_reason=WorkflowFailureReason.analysis_failed,
        )
        response = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["status"], "failed")
        self.assertEqual(response.json()["failure_reason"], "analysis_failed")
        self.assertEqual(self.repository.runs[response.json()["run_id"]]["status"], "failed")

    def test_workflow_exception_is_returned_as_fixed_safe_failure(self):
        self.workflow.error = RuntimeError("secret prompt and credential")
        response = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["failure_reason"], "workflow_failed")
        self.assertEqual(self.repository.runs[response.json()["run_id"]]["status"], "failed")
        self.assertNotIn("secret prompt", response.text)
        self.assertNotIn("credential", response.text)

    def test_invalid_requests_return_422_without_invoking_workflow(self):
        invalid = [
            (b'{"query":', "application/json"),
            (b'{}', "application/json"),
            (b'{"query":{}}', "application/json"),
            (b'{"query":{"bad":NaN}}', "application/json"),
            (b'{"query":{"bad":1e9999}}', "application/json"),
            (b'{"query":[],"extra":true}', "application/json"),
        ]
        for body, content_type in invalid:
            with self.subTest(body=body):
                response = self.client.post("/search-runs", content=body, headers={"content-type": content_type})
                self.assertEqual(response.status_code, 422)
        self.assertEqual(self.workflow.calls, [])
        self.assertEqual(self.store.get_calls, 0)

    def test_oversized_body_returns_413_without_invoking_workflow(self):
        body = b'{"query":{"payload":"' + b"x" * (64 * 1024) + b'"}}'
        response = self.client.post("/search-runs", content=body, headers={"content-type": "application/json"})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.workflow.calls, [])
        self.assertEqual(self.store.get_calls, 0)

    def test_missing_profile_returns_404_without_invoking_workflow(self):
        self.store.profile = None
        response = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.workflow.calls, [])

    def test_unavailable_workflow_returns_safe_503_without_loading_profile(self):
        app.dependency_overrides[get_search_workflow] = lambda: None
        response = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Search workflow unavailable"})
        self.assertEqual(self.store.get_calls, 0)
        self.assertEqual(self.workflow.calls, [])
        self.assertEqual(self.repository.runs, {})

    def test_raising_profile_store_returns_safe_503_without_invoking_workflow(self):
        class UnavailableProfileStore:
            def get(self):
                raise RuntimeError("database credential details")

        app.dependency_overrides[get_profile_store] = lambda: UnavailableProfileStore()
        response = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Profile storage unavailable"})
        self.assertNotIn("credential", response.text)
        self.assertEqual(self.workflow.calls, [])

    def test_each_request_gets_a_distinct_run_id(self):
        first = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}}).json()
        second = self.client.post("/search-runs", json={"query": {"keywords": ["engineer"]}}).json()
        self.assertNotEqual(first["run_id"], second["run_id"])
        self.assertEqual(len(self.workflow.calls), 2)
        self.assertEqual(self.repository.runs[first["run_id"]]["status"], "completed")
        self.assertEqual(self.repository.runs[second["run_id"]]["status"], "completed")


if __name__ == "__main__":
    unittest.main()
