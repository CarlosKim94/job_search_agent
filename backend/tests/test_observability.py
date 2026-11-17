import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from backend.app.main import (
    app,
    get_profile_store,
    get_health_service,
    get_search_run_repository,
    get_search_workflow,
)
from backend.app.eligibility import EligibilityAssessment, EligibilityOutcome
from backend.app.job_requirements import JobRequirement, JobRequirements, RequirementEvidence
from backend.app.profile_models import Profile
from backend.app.search_workflow import build_search_workflow


class MemoryStore:
    def __init__(self, profile):
        self.profile = profile

    def get(self):
        return self.profile


class ExplodingStore:
    def get(self):
        raise RuntimeError("EXCEPTION_SECRET_MARKER")


class MemoryRepository:
    def create_run(self, run_id, query):
        self.run_id = run_id

    def mark_running(self, run_id):
        self.run_id = run_id

    def finish_run(self, run_id, status):
        self.run_id = run_id


class FailedReadiness:
    def check_status(self):
        return False, "database_unavailable"


class Discovery:
    def __init__(self, error=None):
        self.error = error

    def search(self, _query):
        if self.error:
            raise RuntimeError(self.error)
        return [
            {
                "source": "Synthetic",
                "source_listing_id": "LISTING_ID_SECRET_MARKER",
                "title": "TITLE_SECRET_MARKER",
                "company_name": "COMPANY_SECRET_MARKER",
                "location": "LOCATION_SECRET_MARKER",
                "original_url": "https://example.test/ORIGINAL_URL_SECRET_MARKER",
                "published_at": None,
                "first_seen_at": "2026-11-17T12:00:00Z",
                "last_seen_at": "2026-11-17T12:00:00Z",
                "job_description": "FULL_JOB_DESCRIPTION_SECRET_MARKER",
                "source_reference": "SOURCE_REFERENCE_SECRET_MARKER",
            }
        ]


class FakeAnalysis:
    def analyze(self, _description, _source_reference=None):
        return JobRequirements(
            criteria=[
                JobRequirement(
                    category="role",
                    value="Engineer",
                    provenance="explicit",
                    evidence=[RequirementEvidence(text="EVIDENCE_SECRET_MARKER")],
                )
            ]
        )


def exclude_listing(_profile, _requirements):
    return EligibilityAssessment(
        outcome=EligibilityOutcome.excluded,
        criteria=[],
        reasons=["Synthetic hard exclusion."],
    )


def workflow(error=None):
    return build_search_workflow(
        discovery=Discovery(error),
        persistence=object(),
        job_analysis=FakeAnalysis(),
        candidate_matching=object(),
        eligibility=exclude_listing,
    )


class ObservabilityTest(unittest.TestCase):
    def setUp(self):
        profile = Profile.model_validate(
            {
                "skills": ["PROFILE_SECRET_MARKER"],
                "experience_years": 5,
                "languages": [],
                "preferred_locations": [],
                "work_arrangement": "any",
            }
        )
        app.dependency_overrides[get_profile_store] = lambda: MemoryStore(profile)
        app.dependency_overrides[get_search_run_repository] = MemoryRepository
        app.dependency_overrides[get_search_workflow] = workflow
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_telemetry_is_silent_when_disabled(self):
        output = io.StringIO()
        with patch.dict("os.environ", {"APP_OBSERVABILITY_ENABLED": "0"}), redirect_stdout(output):
            response = self.client.post(
                "/search-runs?URL_QUERY_SECRET_MARKER=1",
                json={"query": {"keywords": ["QUERY_SECRET_MARKER"]}},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(output.getvalue(), "")

    def test_readiness_event_uses_only_fixed_failure_category(self):
        app.dependency_overrides[get_health_service] = FailedReadiness
        output = io.StringIO()
        with patch.dict("os.environ", {"APP_OBSERVABILITY_ENABLED": "1"}), redirect_stdout(output):
            response = self.client.get("/health?CONNECTION_STRING_SECRET_MARKER=1")
        self.assertEqual(response.status_code, 503)
        records = [json.loads(line) for line in output.getvalue().splitlines()]
        readiness = next(item for item in records if item["event"] == "readiness.checked")
        self.assertEqual(readiness["failure_category"], "database_unavailable")
        self.assertEqual(readiness["route"], "/health")
        self.assertEqual(readiness["method"], "GET")
        self.assertNotIn("CONNECTION_STRING_SECRET_MARKER", output.getvalue())

    def test_unexpected_exception_is_safe_and_has_completion_event(self):
        app.dependency_overrides[get_profile_store] = ExplodingStore
        output = io.StringIO()
        with patch.dict("os.environ", {"APP_OBSERVABILITY_ENABLED": "1"}), redirect_stdout(output):
            response = self.client.get("/profile")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Internal server error"})
        records = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event"], "request.completed")
        self.assertEqual(records[0]["failure_category"], "internal_error")
        self.assertNotIn("EXCEPTION_SECRET_MARKER", output.getvalue())

    def test_success_and_safe_failure_correlate_without_sensitive_values(self):
        for failure, expected in ((None, None), ("EXCEPTION_SECRET_MARKER", "discovery_failed")):
            app.dependency_overrides[get_search_workflow] = lambda failure=failure: workflow(failure)
            output = io.StringIO()
            with patch.dict("os.environ", {"APP_OBSERVABILITY_ENABLED": "1"}), redirect_stdout(output):
                response = self.client.post(
                    "/search-runs?URL_QUERY_SECRET_MARKER=1",
                    json={"query": {"keywords": ["QUERY_SECRET_MARKER"]}},
                )

            self.assertEqual(response.status_code, 200 if failure is None else 502)
            records = [json.loads(line) for line in output.getvalue().splitlines()]
            self.assertGreaterEqual(len(records), 4)
            completion = next(item for item in records if item["event"] == "request.completed")
            UUID(completion["trace_id"])
            self.assertEqual(completion["route"], "/search-runs")
            self.assertEqual(completion["method"], "POST")
            self.assertEqual(completion["status"], response.status_code)
            self.assertGreaterEqual(completion["duration_ms"], 0)
            self.assertEqual(completion["run_id"], response.json()["run_id"])
            self.assertEqual(completion["run_status"], "completed" if failure is None else "failed")

            stages = [item for item in records if item["event"] == "workflow.stage"]
            expected_stages = (
                {"initialize", "discover", "normalize", "process", "persist", "finalize"}
                if failure is None
                else {"initialize", "discover", "finalize"}
            )
            self.assertEqual({item["stage"] for item in stages}, expected_stages)
            self.assertTrue(all(item["trace_id"] == completion["trace_id"] for item in stages))
            self.assertTrue(all(item["run_id"] == completion["run_id"] for item in stages))
            if failure:
                failed_discovery = next(item for item in stages if item["stage"] == "discover")
                self.assertEqual(failed_discovery["failure_category"], expected)

            serialized = output.getvalue()
            for marker in (
                "PROFILE_SECRET_MARKER",
                "QUERY_SECRET_MARKER",
                "URL_QUERY_SECRET_MARKER",
                "EXCEPTION_SECRET_MARKER",
                "LISTING_ID_SECRET_MARKER",
                "TITLE_SECRET_MARKER",
                "COMPANY_SECRET_MARKER",
                "LOCATION_SECRET_MARKER",
                "ORIGINAL_URL_SECRET_MARKER",
                "FULL_JOB_DESCRIPTION_SECRET_MARKER",
                "SOURCE_REFERENCE_SECRET_MARKER",
                "EVIDENCE_SECRET_MARKER",
            ):
                self.assertNotIn(marker, serialized)
                for event_line in serialized.splitlines():
                    self.assertNotIn(marker, event_line)
            allowed = {
                "timestamp", "event", "trace_id", "route", "method", "status",
                "duration_ms", "outcome", "run_status", "failure_category", "run_id", "stage",
            }
            self.assertTrue(all(set(item) == allowed for item in records))


if __name__ == "__main__":
    unittest.main()
