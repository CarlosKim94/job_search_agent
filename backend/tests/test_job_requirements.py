import json
import unittest
from pathlib import Path

from pydantic import ValidationError

from backend.app.job_requirements import (
    JobRequirement,
    JobRequirements,
    Provenance,
    RequirementCategory,
)


FIXTURE = Path(__file__).parent / "fixtures" / "job_requirements_examples.json"


class JobRequirementsSchemaTest(unittest.TestCase):
    def test_synthetic_examples_validate_and_round_trip_as_json(self):
        example_json = FIXTURE.read_text(encoding="utf-8")
        parsed = JobRequirements.model_validate_json(example_json)
        round_tripped = JobRequirements.model_validate_json(parsed.model_dump_json())

        self.assertEqual(round_tripped, parsed)
        self.assertEqual(
            {criterion.category for criterion in parsed.criteria},
            set(RequirementCategory),
        )
        self.assertEqual(
            {criterion.provenance for criterion in parsed.criteria}, set(Provenance)
        )
        self.assertIsNone(parsed.criteria[-1].value)

    def test_empty_top_level_schema_is_valid(self):
        self.assertEqual(JobRequirements().criteria, [])

    def test_explicit_and_inferred_require_non_null_value_and_evidence(self):
        for provenance in ("explicit", "inferred"):
            for updates in (
                {"value": None, "evidence": [{"text": "Relevant posting text."}]},
                {"value": "Python", "evidence": []},
            ):
                with self.subTest(provenance=provenance, updates=updates):
                    with self.assertRaises(ValidationError):
                        JobRequirement.model_validate(
                            {
                                "category": "skill",
                                "provenance": provenance,
                                **updates,
                            }
                        )

    def test_unknown_must_have_null_value_but_evidence_is_optional(self):
        valid = JobRequirement.model_validate(
            {"category": "language", "value": None, "provenance": "unknown"}
        )
        self.assertEqual(valid.evidence, [])

        with self.assertRaisesRegex(ValidationError, "unknown criteria must have a null value"):
            JobRequirement.model_validate(
                {
                    "category": "language",
                    "value": "Dutch",
                    "provenance": "unknown",
                }
            )

    def test_evidence_requires_non_empty_text_or_source_reference(self):
        for evidence in ({}, {"text": "  "}, {"source_reference": " "}):
            with self.subTest(evidence=evidence):
                with self.assertRaises(ValidationError):
                    JobRequirement.model_validate(
                        {
                            "category": "role",
                            "value": "Engineer",
                            "provenance": "explicit",
                            "evidence": [evidence],
                        }
                    )

    def test_evidence_accepts_text_reference_or_both(self):
        for evidence in (
            {"text": "Posting text."},
            {"source_reference": "posting#role"},
            {"text": "Posting text.", "source_reference": "posting#role"},
        ):
            with self.subTest(evidence=evidence):
                criterion = JobRequirement.model_validate(
                    {
                        "category": "role",
                        "value": "Engineer",
                        "provenance": "explicit",
                        "evidence": [evidence],
                    }
                )
                self.assertEqual(len(criterion.evidence), 1)

    def test_unsupported_category_and_provenance_fail_clearly(self):
        base = {
            "category": "unsupported",
            "value": "Engineer",
            "provenance": "explicit",
            "evidence": [{"text": "Posting text."}],
        }
        with self.assertRaisesRegex(ValidationError, "category"):
            JobRequirement.model_validate(base)

        base["category"] = "role"
        base["provenance"] = "guessed"
        with self.assertRaisesRegex(ValidationError, "provenance"):
            JobRequirement.model_validate(base)

    def test_extra_fields_are_rejected(self):
        with self.assertRaises(ValidationError):
            JobRequirements.model_validate({"criteria": [], "summary": "unscoped"})


if __name__ == "__main__":
    unittest.main()
