import unittest

from backend.app.eligibility import (
    CriterionOutcome,
    EligibilityOutcome,
    assess_eligibility,
)
from backend.app.job_requirements import JobRequirements
from backend.app.profile_models import Profile


EVIDENCE = [{"text": "Synthetic posting evidence."}]


def profile(
    *,
    preferred_locations=None,
    work_arrangement="any",
    languages=None,
):
    return Profile.model_validate(
        {
            "skills": [],
            "experience_years": 0,
            "languages": languages or [],
            "preferred_locations": preferred_locations or [],
            "work_arrangement": work_arrangement,
        }
    )


def requirements(*criteria):
    return JobRequirements.model_validate({"criteria": list(criteria)})


def criterion(category, value, provenance="explicit", evidence=None):
    return {
        "category": category,
        "value": value,
        "provenance": provenance,
        "evidence": EVIDENCE if evidence is None and provenance != "unknown" else (evidence or []),
    }


class EligibilityTest(unittest.TestCase):
    def test_exact_normalized_location_match_returns_suitable_with_evidence(self):
        job = requirements(
            criterion("location", "Amsterdam  Center", evidence=[{"text": "Location: Amsterdam  Center"}])
        )

        result = assess_eligibility(
            profile(preferred_locations=["  amsterdam center "]), job
        )

        self.assertEqual(result.outcome, EligibilityOutcome.suitable)
        item = result.criteria[0]
        self.assertEqual(item.outcome, CriterionOutcome.compatible)
        self.assertEqual(item.rule, "location_exact")
        self.assertEqual(item.candidate_evidence, ["amsterdam center"])
        self.assertEqual(item.job_evidence[0].text, "Location: Amsterdam  Center")

    def test_location_mismatch_is_hard_conflict_and_empty_preferences_are_unrestricted(self):
        job = requirements(criterion("location", "Berlin"))

        excluded = assess_eligibility(profile(preferred_locations=["Amsterdam"]), job)
        unrestricted = assess_eligibility(profile(), job)

        self.assertEqual(excluded.outcome, EligibilityOutcome.excluded)
        self.assertEqual(excluded.criteria[0].outcome, CriterionOutcome.conflict)
        self.assertTrue(excluded.criteria[0].reason)
        self.assertEqual(excluded.criteria[0].job_evidence[0].text, "Synthetic posting evidence.")
        self.assertEqual(unrestricted.outcome, EligibilityOutcome.suitable)
        self.assertEqual(unrestricted.criteria[0].rule, "location_unrestricted")

    def test_work_arrangement_match_conflict_any_and_invalid_values(self):
        job = requirements(criterion("work_arrangement", "Hybrid"))
        matching = assess_eligibility(profile(work_arrangement="hybrid"), job)
        conflicting = assess_eligibility(profile(work_arrangement="remote"), job)
        unrestricted = assess_eligibility(profile(work_arrangement="any"), job)
        unsupported = assess_eligibility(
            profile(work_arrangement="any"),
            requirements(criterion("work_arrangement", "office")),
        )

        self.assertEqual(matching.outcome, EligibilityOutcome.suitable)
        self.assertEqual(conflicting.outcome, EligibilityOutcome.excluded)
        self.assertEqual(conflicting.criteria[0].outcome, CriterionOutcome.conflict)
        self.assertEqual(conflicting.criteria[0].job_evidence[0].text, "Synthetic posting evidence.")
        self.assertEqual(unrestricted.outcome, EligibilityOutcome.suitable)
        self.assertEqual(unsupported.outcome, EligibilityOutcome.uncertain)
        self.assertTrue(unsupported.criteria[0].reason)

    def test_language_at_or_above_minimum_is_compatible_and_below_is_excluded(self):
        job = requirements(
            criterion("language", {"language": " English ", "level": "B2"})
        )
        enough = assess_eligibility(
            profile(languages=[{"language": "english", "proficiency": "C1"}]), job
        )
        equal = assess_eligibility(
            profile(languages=[{"language": "English", "proficiency": "B2"}]), job
        )
        below = assess_eligibility(
            profile(languages=[{"language": "English", "proficiency": "B1"}]), job
        )

        self.assertEqual(enough.outcome, EligibilityOutcome.suitable)
        self.assertEqual(equal.outcome, EligibilityOutcome.suitable)
        self.assertEqual(below.outcome, EligibilityOutcome.excluded)
        self.assertEqual(below.criteria[0].candidate_evidence, ["English: B1"])
        self.assertEqual(below.criteria[0].job_evidence[0].text, "Synthetic posting evidence.")

    def test_language_native_is_highest_level(self):
        job = requirements(
            criterion("language", {"language": "Dutch", "level": "C2"})
        )
        native = assess_eligibility(
            profile(languages=[{"language": "Dutch", "proficiency": "native"}]), job
        )
        candidate_native_requirement = requirements(
            criterion("language", {"language": "Dutch", "level": "native"})
        )
        c2 = assess_eligibility(
            profile(languages=[{"language": "Dutch", "proficiency": "C2"}]),
            candidate_native_requirement,
        )

        self.assertEqual(native.outcome, EligibilityOutcome.suitable)
        self.assertEqual(c2.outcome, EligibilityOutcome.excluded)

    def test_missing_or_unsupported_language_values_are_uncertain(self):
        explicit_language = criterion(
            "language", {"language": "Dutch", "level": "B1"}
        )
        absent = assess_eligibility(profile(languages=[]), requirements(explicit_language))
        other_language = assess_eligibility(
            profile(languages=[{"language": "English", "proficiency": "C2"}]),
            requirements(explicit_language),
        )
        missing_level = assess_eligibility(
            profile(languages=[{"language": "Dutch", "proficiency": "C2"}]),
            requirements(criterion("language", {"language": "Dutch"})),
        )
        unsupported_level = assess_eligibility(
            profile(languages=[{"language": "Dutch", "proficiency": "C2"}]),
            requirements(criterion("language", {"language": "Dutch", "level": "A0"})),
        )
        conflicting_profile_levels = assess_eligibility(
            profile(
                languages=[
                    {"language": "Dutch", "proficiency": "B1"},
                    {"language": " Dutch ", "proficiency": "C2"},
                ]
            ),
            requirements(explicit_language),
        )

        for result in (absent, other_language, missing_level, unsupported_level, conflicting_profile_levels):
            with self.subTest(result=result):
                self.assertEqual(result.outcome, EligibilityOutcome.uncertain)
                self.assertTrue(result.reasons)
                self.assertTrue(result.criteria[0].reason)

    def test_inferred_unknown_and_unsupported_categories_never_exclude(self):
        inferred_mismatch = criterion("location", "Berlin", provenance="inferred")
        unknown = criterion("language", None, provenance="unknown")
        semantic_skill = criterion("skill", "Rust")
        result = assess_eligibility(
            profile(preferred_locations=["Amsterdam"]),
            requirements(inferred_mismatch, unknown, semantic_skill),
        )

        self.assertEqual(result.outcome, EligibilityOutcome.uncertain)
        self.assertEqual([item.outcome for item in result.criteria], [
            CriterionOutcome.uncertain,
            CriterionOutcome.uncertain,
            CriterionOutcome.uncertain,
        ])
        self.assertTrue(all(item.reason for item in result.criteria))

    def test_conflict_takes_precedence_over_uncertainty(self):
        result = assess_eligibility(
            profile(preferred_locations=["Amsterdam"], work_arrangement="remote"),
            requirements(
                criterion("location", "Berlin"),
                criterion("language", {"language": "Dutch", "level": "B1"}),
            ),
        )

        self.assertEqual(result.outcome, EligibilityOutcome.excluded)
        self.assertEqual(len(result.reasons), 1)
        self.assertEqual(result.criteria[0].outcome, CriterionOutcome.conflict)
        self.assertEqual(result.criteria[1].outcome, CriterionOutcome.uncertain)

    def test_any_uncertainty_precedes_suitable_and_empty_requirements_are_uncertain(self):
        unknown_result = assess_eligibility(
            profile(), requirements(criterion("work_arrangement", None, provenance="unknown"))
        )
        empty_result = assess_eligibility(profile(), JobRequirements(criteria=[]))

        self.assertEqual(unknown_result.outcome, EligibilityOutcome.uncertain)
        self.assertTrue(unknown_result.reasons)
        self.assertEqual(empty_result.outcome, EligibilityOutcome.uncertain)
        self.assertTrue(empty_result.reasons)

    def test_repeated_assessment_is_deterministic_and_inputs_remain_unchanged(self):
        input_profile = profile(preferred_locations=["Amsterdam"])
        input_requirements = requirements(criterion("location", "Amsterdam"))
        profile_before = input_profile.model_dump(mode="python")
        requirements_before = input_requirements.model_dump(mode="python")

        first = assess_eligibility(input_profile, input_requirements)
        second = assess_eligibility(input_profile, input_requirements)

        self.assertEqual(first, second)
        self.assertEqual(input_profile.model_dump(mode="python"), profile_before)
        self.assertEqual(input_requirements.model_dump(mode="python"), requirements_before)

    def test_requires_validated_schema_instances(self):
        with self.assertRaisesRegex(TypeError, "validated Profile"):
            assess_eligibility({}, JobRequirements(criteria=[]))
        with self.assertRaisesRegex(TypeError, "JobRequirements"):
            assess_eligibility(profile(), {})


if __name__ == "__main__":
    unittest.main()
