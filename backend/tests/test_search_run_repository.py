"""PostgreSQL persistence tests guarded to an explicitly named *_test database."""

from __future__ import annotations

import os
import unittest
from datetime import datetime, timezone
from uuid import uuid4

from backend.app.candidate_matching import (
    CandidateEvidence,
    CandidateMatchAssessment,
    CriterionAssessment,
    CriterionStatus,
    MissingEvidenceCode,
    MatchOutcome,
)
from backend.app.eligibility import EligibilityAssessment, EligibilityOutcome
from backend.app.job_requirements import JobRequirement, JobRequirements, RequirementEvidence
from backend.app.search_run_repository import (
    ListingNotFoundError,
    PostgresSearchRunRepository,
    ReviewStatus,
    RunScopedPersistenceAdapter,
    _listing_values,
    _requirement_values,
)
from backend.app.search_workflow import ListingStatus, ListingWorkflowResult, RunStatus


def result(
    source_listing_id: str = "listing-1",
    *,
    first_seen_at: str = "2026-01-01T10:00:00Z",
    last_seen_at: str = "2026-01-02T10:00:00Z",
    requirement: str = "Python",
    status: ListingStatus = ListingStatus.suitable,
) -> ListingWorkflowResult:
    matching = None
    eligibility = EligibilityAssessment(
        outcome=EligibilityOutcome.suitable,
        reasons=[],
        criteria=[],
    )
    if status is ListingStatus.uncertain:
        eligibility = EligibilityAssessment(
            outcome=EligibilityOutcome.uncertain,
            reasons=["Eligibility is uncertain."],
            criteria=[],
        )
    if status is ListingStatus.suitable:
        if requirement == "SQL":
            criterion = CriterionAssessment(
                criterion_index=0,
                category="skill",
                provenance="explicit",
                status=CriterionStatus.gap,
                missing_evidence=[MissingEvidenceCode.candidate_skill_not_listed],
                job_evidence=[RequirementEvidence(text="SQL is required.")],
            )
            outcome, score, uncertainty = MatchOutcome.no_match, 0.2, True
        else:
            criterion = CriterionAssessment(
                criterion_index=0,
                category="skill",
                provenance="explicit",
                status=CriterionStatus.supported,
                supporting_evidence=[CandidateEvidence(field="skills", value="Python")],
                job_evidence=[RequirementEvidence(text=f"{requirement} is required.")],
            )
            outcome, score, uncertainty = MatchOutcome.match, 0.9, False
        matching = CandidateMatchAssessment(
            criteria=[criterion],
            outcome=outcome,
            score=score,
            uncertainty=uncertainty,
        )
    return ListingWorkflowResult(
        listing={
            "source": "Synthetic",
            "source_listing_id": source_listing_id,
            "original_url": f"https://jobs.example/{source_listing_id}",
            "title": "Software Engineer",
            "company_name": "Example Co",
            "location": "Amsterdam",
            "published_at": None,
            "first_seen_at": first_seen_at,
            "last_seen_at": last_seen_at,
            "job_description": "PRIVATE FULL DESCRIPTION MUST NEVER BE STORED",
            "source_reference": "PRIVATE TRANSIENT SOURCE REFERENCE",
        },
        status=status,
        requirements=JobRequirements(
            criteria=[
                JobRequirement(
                    category="skill",
                    value=requirement,
                    provenance="explicit",
                    evidence=[RequirementEvidence(text=f"{requirement} is required.")],
                )
            ]
        ),
        eligibility=eligibility,
        matching=matching,
    )


def _delete_test_rows(engine) -> None:
    """Clear test rows only; never drop tables or databases."""
    from sqlalchemy import text

    with engine.begin() as connection:
        for table in (
            "review_decisions",
            "match_assessments",
            "job_requirements",
            "job_analyses",
            "search_run_listings",
            "search_runs",
            "job_listings",
        ):
            connection.execute(text(f"DELETE FROM {table}"))


class SearchRunRepositoryContractTest(unittest.TestCase):
    def test_listing_and_requirement_values_exclude_transient_content_and_evidence(self):
        candidate = result()
        listing = _listing_values(candidate.listing)
        requirements = _requirement_values(candidate)
        self.assertNotIn("job_description", listing)
        self.assertNotIn("source_reference", listing)
        self.assertEqual(
            requirements,
            [{"requirement_text": '"Python"', "category": "skill", "provenance": "explicit"}],
        )
        self.assertNotIn("evidence", requirements[0])

    def test_full_description_requirement_values_are_rejected_before_database_access(self):
        full_description = "FULL DESCRIPTION SENTINEL. " + ("Private source sentence. " * 40)
        unsafe = result(requirement=full_description)
        unsafe.listing["job_description"] = full_description
        repository = PostgresSearchRunRepository(engine=None)
        with self.assertRaisesRegex(ValueError, "full job description"):
            repository.save_result(uuid4(), unsafe)

        # Even if a caller already stripped the transient description field,
        # oversized criterion values cannot be copied into requirement_text.
        unsafe.listing.pop("job_description")
        with self.assertRaisesRegex(ValueError, "safe persistence limit"):
            repository.save_result(uuid4(), unsafe)

    def test_embedded_description_is_rejected_in_scalar_and_nested_requirement_values(self):
        description = "Short role description: maintain internal APIs."
        repository = PostgresSearchRunRepository(engine=None)
        scalar = result(requirement=f"Role posting: {description}")
        scalar.listing["job_description"] = description
        with self.assertRaisesRegex(ValueError, "full job description"):
            repository.save_result(uuid4(), scalar)

        nested = result()
        nested.listing["job_description"] = description
        criterion = nested.requirements.criteria[0]
        nested.requirements = nested.requirements.model_copy(
            update={
                "criteria": [
                    criterion.model_copy(
                        update={"value": {"notes": [f"Role posting: {description}"]}}
                    )
                ]
            }
        )
        with self.assertRaisesRegex(ValueError, "full job description"):
            repository.save_result(uuid4(), nested)

    def test_run_scoped_adapter_passes_its_run_identifier_to_repository(self):
        class RecordingRepository:
            def __init__(self):
                self.saved = None

            def save_result(self, run_id, listing_result):
                self.saved = (run_id, listing_result)
                return "saved"

        run_id = uuid4()
        repository = RecordingRepository()
        adapter = RunScopedPersistenceAdapter(repository, run_id)
        self.assertEqual(adapter.save(result()), "saved")
        self.assertEqual(repository.saved[0], run_id)
        self.assertEqual(repository.saved[1].listing["source_listing_id"], "listing-1")
        self.assertIsNone(adapter.save(result("uncertain-1", status=ListingStatus.uncertain)))
        self.assertEqual(repository.saved[1].listing["source_listing_id"], "listing-1")

    def test_non_persistable_eligibility_results_are_rejected_before_database_access(self):
        repository = PostgresSearchRunRepository(engine=None)
        run_id = uuid4()
        for status in (ListingStatus.excluded, ListingStatus.uncertain):
            with self.subTest(status=status):
                with self.assertRaisesRegex(ValueError, "not durable"):
                    repository.save_result(run_id, result(status=status))


@unittest.skipUnless(
    os.environ.get("RUN_SEARCH_RUN_DB_TESTS") == "1",
    "set RUN_SEARCH_RUN_DB_TESTS=1 with POSTGRES_DB ending in _test for PostgreSQL integration tests",
)
class SearchRunRepositoryPostgresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        database = os.environ.get("POSTGRES_DB", "")
        if not database.endswith("_test"):
            raise RuntimeError("Search-run integration tests require POSTGRES_DB to end in _test")
        if not os.environ.get("POSTGRES_PASSWORD"):
            raise RuntimeError("Search-run integration tests require explicit POSTGRES_PASSWORD")

        from alembic import command
        from alembic.config import Config
        from sqlalchemy import create_engine
        from sqlalchemy.engine import URL

        url = URL.create(
            "postgresql+psycopg",
            username=os.environ.get("POSTGRES_USER", "job_search_agent"),
            password=os.environ["POSTGRES_PASSWORD"],
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            database=database,
        )
        cls.engine = create_engine(url, pool_pre_ping=True)
        config = Config("backend/alembic.ini")
        command.upgrade(config, "head")
        cls.repository = PostgresSearchRunRepository(cls.engine)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "engine"):
            _delete_test_rows(cls.engine)
            cls.engine.dispose()

    def setUp(self):
        _delete_test_rows(self.engine)

    def tearDown(self):
        _delete_test_rows(self.engine)

    def start_run(self, query=None):
        run_id = str(uuid4())
        self.repository.create_run(run_id, query or {"keywords": ["Python"]})
        self.repository.mark_running(run_id)
        return run_id

    def _count(self, table: str) -> int:
        from sqlalchemy import text

        with self.engine.connect() as connection:
            return connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()

    def test_run_lifecycle_reopens_connection_and_reads_success_and_failure(self):
        success_id = self.start_run({"keywords": ["Python"], "region": "NL"})
        self.repository.save_result(success_id, result())
        self.repository.finish_run(success_id, RunStatus.completed)

        reanalysis_id = self.start_run({"keywords": ["SQL"], "region": "NL"})
        self.repository.save_result(reanalysis_id, result(requirement="SQL"))
        self.repository.finish_run(reanalysis_id, RunStatus.completed)

        failed_id = self.start_run({"keywords": ["Go"]})
        self.repository.finish_run(failed_id, RunStatus.failed)
        self.engine.dispose()

        successful = self.repository.get_run(success_id)
        failed = self.repository.get_run(failed_id)
        self.assertEqual(successful.status, RunStatus.completed)
        self.assertEqual(successful.query, {"keywords": ["Python"], "region": "NL"})
        self.assertIsNotNone(successful.started_at)
        self.assertIsNotNone(successful.completed_at)
        self.assertEqual(len(successful.results), 1)
        self.assertEqual(successful.results[0].match_outcome, MatchOutcome.match)
        self.assertEqual(successful.results[0].score, 0.9)
        self.assertEqual(successful.results[0].review_status, ReviewStatus.unreviewed)
        self.assertEqual(successful.results[0].requirements[0].requirement_text, '"Python"')
        self.assertEqual(successful.results[0].analysis_version, 1)
        self.assertEqual(successful.results[0].match_outcome, MatchOutcome.match)
        self.assertFalse(successful.eligibility_explanations_available)
        newer = self.repository.get_run(reanalysis_id)
        self.assertEqual(newer.results[0].requirements[0].requirement_text, '"SQL"')
        self.assertEqual(newer.results[0].analysis_version, 2)
        self.assertEqual(newer.results[0].match_outcome, MatchOutcome.no_match)
        self.assertEqual(failed.status, RunStatus.failed)
        self.assertIsNotNone(failed.completed_at)
        self.assertIsNone(self.repository.get_run(str(uuid4())))

    def test_create_starts_pending_then_transitions_to_running(self):
        run_id = str(uuid4())
        self.repository.create_run(run_id, {"keywords": ["Python"]})
        self.assertEqual(self.repository.get_run(run_id).status, RunStatus.pending)
        self.repository.mark_running(run_id)
        self.assertEqual(self.repository.get_run(run_id).status, RunStatus.running)
        self.repository.finish_run(run_id, RunStatus.completed)

    def test_run_scoped_adapter_saves_only_schema_representable_results(self):
        run_id = self.start_run()
        adapter = RunScopedPersistenceAdapter(self.repository, run_id)
        self.assertEqual(adapter.save(result()), "Synthetic:listing-1")
        self.assertEqual(self._count("search_run_listings"), 1)
        self.assertIsNone(adapter.save(result("excluded-1", status=ListingStatus.excluded)))
        self.assertIsNone(adapter.save(result("uncertain-1", status=ListingStatus.uncertain)))
        self.assertEqual(self._count("search_run_listings"), 1)
        self.repository.finish_run(run_id, RunStatus.completed)
        stored_run = self.repository.get_run(run_id)
        self.assertEqual([item.listing["source_listing_id"] for item in stored_run.results], ["listing-1"])
        self.assertFalse(stored_run.eligibility_explanations_available)
        self.assertEqual(self._count("match_assessments"), 1)

    def test_repeat_save_is_idempotent_and_updates_only_last_seen(self):
        run_id = self.start_run()
        original = result()
        self.repository.save_result(run_id, original)
        self.repository.save_result(
            run_id,
            result(
                first_seen_at="2026-01-03T10:00:00Z",
                last_seen_at="2026-01-04T10:00:00Z",
            ),
        )
        self.assertEqual(self._count("search_run_listings"), 1)
        self.assertEqual(self._count("job_analyses"), 1)
        self.assertEqual(self._count("job_requirements"), 1)
        self.assertEqual(self._count("match_assessments"), 1)
        self.assertEqual(self._count("review_decisions"), 1)
        self.repository.finish_run(run_id, RunStatus.completed)
        stored = self.repository.get_run(run_id).results[0].listing
        self.assertEqual(stored["first_seen_at"], datetime(2026, 1, 1, 10, tzinfo=timezone.utc))
        self.assertEqual(stored["last_seen_at"], datetime(2026, 1, 4, 10, tzinfo=timezone.utc))
        self.assertNotIn("job_description", stored)
        self.assertNotIn("source_reference", stored)

    def test_changed_analysis_creates_version_but_same_source_ids_stay_distinct(self):
        run_id = self.start_run()
        self.repository.save_result(run_id, result("listing-1", requirement="Python"))
        self.repository.save_result(run_id, result("listing-1", requirement="SQL"))
        self.repository.save_result(run_id, result("listing-2", requirement="Python"))
        self.assertEqual(self._count("job_listings"), 2)
        self.assertEqual(self._count("search_run_listings"), 2)
        self.assertEqual(self._count("job_analyses"), 3)
        self.assertEqual(self._count("match_assessments"), 3)

    def test_review_status_updates_replace_one_current_decision(self):
        run_id = self.start_run()
        self.repository.save_result(run_id, result())
        self.assertEqual(
            self.repository.get_review_status("Synthetic", "listing-1"),
            ReviewStatus.unreviewed,
        )
        for status in (ReviewStatus.saved, ReviewStatus.dismissed, ReviewStatus.manual_review):
            self.assertEqual(
                self.repository.update_review_status("Synthetic", "listing-1", status),
                status,
            )
            self.assertEqual(self.repository.get_review_status("Synthetic", "listing-1"), status)
        self.assertEqual(self._count("review_decisions"), 1)
        self.assertIsNone(self.repository.get_review_status("Synthetic", "unknown"))
        with self.assertRaises(ListingNotFoundError):
            self.repository.update_review_status("Synthetic", "unknown", ReviewStatus.saved)

    def test_failed_listing_transaction_rolls_back_but_run_keeps_prior_results(self):
        from sqlalchemy import event

        run_id = self.start_run()
        self.repository.save_result(run_id, result("listing-first"))
        requirement_inserts = 0

        def fail_second_requirement_insert(_conn, _cursor, statement, _params, _context, _many):
            nonlocal requirement_inserts
            if "INSERT INTO job_requirements" in statement:
                requirement_inserts += 1
                if requirement_inserts == 2:
                    raise RuntimeError("synthetic database failure")

        event.listen(self.engine, "before_cursor_execute", fail_second_requirement_insert)
        try:
            with self.assertRaises(RuntimeError):
                self.repository.save_result(run_id, result("listing-second"))
        finally:
            event.remove(self.engine, "before_cursor_execute", fail_second_requirement_insert)

        self.assertEqual(self._count("job_listings"), 1)
        self.assertEqual(self._count("search_run_listings"), 1)
        self.assertEqual(self._count("job_analyses"), 1)
        self.assertEqual(self._count("job_requirements"), 1)
        self.assertEqual(self._count("match_assessments"), 1)
        self.repository.finish_run(run_id, RunStatus.failed)
        failed_run = self.repository.get_run(run_id)
        self.assertEqual(failed_run.status, RunStatus.failed)
        self.assertEqual(len(failed_run.results), 1)


if __name__ == "__main__":
    unittest.main()
