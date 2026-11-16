import json
import unittest
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from pydantic import PrivateAttr, ValidationError

from backend.app.candidate_matching import (
    CandidateMatchAssessment,
    CandidateMatchError,
    CandidateMatchService,
    MatchOutcome,
)
from backend.app.job_requirements import JobRequirements
from backend.app.profile_models import Profile


class ControlledMatchModel(BaseChatModel):
    responses: list[Any]
    _prompts: list[list[BaseMessage]] = PrivateAttr(default_factory=list)
    _calls: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "controlled-candidate-match-model"

    @property
    def calls(self) -> int:
        return self._calls

    @property
    def prompts(self) -> list[list[BaseMessage]]:
        return self._prompts

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="{}"))])

    def with_structured_output(self, schema, **kwargs):
        def respond(messages):
            self._calls += 1
            self._prompts.append(messages)
            response = self.responses.pop(0)
            if isinstance(response, BaseException):
                raise response
            return response

        return RunnableLambda(respond)


def profile(**overrides):
    data = {
        "skills": ["Python", "PostgreSQL"],
        "experience_years": 5,
        "languages": [{"language": "Dutch", "proficiency": "C1"}],
        "preferred_locations": ["Amsterdam"],
        "work_arrangement": "remote",
    }
    data.update(overrides)
    return Profile.model_validate(data)


def requirements(*criteria):
    return JobRequirements.model_validate({"criteria": list(criteria)})


def job_skill(value="Python", text="Python is required.", provenance="explicit"):
    return {
        "category": "skill",
        "value": value,
        "provenance": provenance,
        "evidence": [{"text": text}],
    }


def model_result(*criteria, score=0.9):
    return {"criteria": list(criteria), "score": score}


def criterion_result(
    index=0,
    category="skill",
    provenance="explicit",
    status="supported",
    supporting=None,
    missing=None,
    conflicting=None,
    job_evidence=None,
):
    return {
        "criterion_index": index,
        "category": category,
        "provenance": provenance,
        "status": status,
        "supporting_evidence": supporting or [],
        "missing_evidence": missing or [],
        "conflicting_evidence": conflicting or [],
        "job_evidence": job_evidence or [],
    }


class CandidateMatchServiceTest(unittest.TestCase):
    def service(self, responses):
        model = ControlledMatchModel(responses=responses)
        return CandidateMatchService(model), model

    def test_strong_support_returns_match_with_grounded_evidence(self):
        job = job_skill()
        result = criterion_result(
            supporting=[{"field": "skills", "value": "Python"}],
            job_evidence=[{"text": "Python is required."}],
        )
        service, model = self.service([model_result(result)])

        assessment = service.assess(profile(), requirements(job))

        self.assertIsInstance(assessment, CandidateMatchAssessment)
        self.assertEqual(assessment.outcome, MatchOutcome.match)
        self.assertEqual(assessment.score, 0.9)
        self.assertEqual(assessment.criteria[0].provenance.value, "explicit")
        self.assertEqual(model.calls, 1)

    def test_gap_and_conflict_evidence_are_separate(self):
        gap_result = criterion_result(
            index=0,
            status="gap",
            missing=["candidate_skill_not_listed"],
            job_evidence=[{"text": "Rust is required."}],
        )
        conflict_result = criterion_result(
            index=1,
            category="experience",
            status="conflict",
            conflicting=[{"field": "experience_years", "value": 5}],
            job_evidence=[{"text": "At least seven years of experience."}],
        )
        job = requirements(
            job_skill("Rust", "Rust is required."),
            {
                "category": "experience",
                "value": {"minimum_years": 7},
                "provenance": "explicit",
                "evidence": [{"text": "At least seven years of experience."}],
            },
        )
        service, _model = self.service([model_result(gap_result, conflict_result, score=0.1)])

        assessment = service.assess(profile(skills=["Python"]), job)

        self.assertEqual(assessment.outcome, MatchOutcome.no_match)
        self.assertEqual(assessment.criteria[0].missing_evidence[0].value, "candidate_skill_not_listed")
        self.assertEqual(assessment.criteria[1].conflicting_evidence[0].value, 5.0)
        self.assertEqual(assessment.criteria[0].supporting_evidence, [])

    def test_missing_candidate_skill_and_unknown_job_create_uncertainty(self):
        job = requirements(
            job_skill("Python"),
            {
                "category": "skill",
                "value": None,
                "provenance": "unknown",
            },
        )
        outputs = model_result(
            criterion_result(
                index=0,
                status="unknown",
                missing=["candidate_skill_not_listed"],
                job_evidence=[{"text": "Python is required."}],
            ),
            criterion_result(
                index=1,
                provenance="unknown",
                status="unknown",
                missing=["job_requirement_unknown"],
            ),
            score=None,
        )
        service, _model = self.service([outputs])

        assessment = service.assess(profile(skills=[]), job)

        self.assertEqual(assessment.outcome, MatchOutcome.unknown)
        self.assertIsNone(assessment.score)
        self.assertTrue(assessment.uncertainty)

    def test_inferred_requirement_may_support_fit_but_keeps_uncertainty(self):
        job = job_skill("Python", "The team builds Python services.", "inferred")
        result = criterion_result(
            provenance="inferred",
            supporting=[{"field": "skills", "value": "Python"}],
            job_evidence=[{"text": "The team builds Python services."}],
        )
        service, _model = self.service([model_result(result, score=0.85)])

        assessment = service.assess(profile(), requirements(job))

        self.assertEqual(assessment.outcome, MatchOutcome.partial_match)
        self.assertTrue(assessment.uncertainty)

    def test_prompt_contains_only_relevant_profile_fields_and_job_criteria(self):
        service, model = self.service(
            [
                model_result(
                    criterion_result(
                        supporting=[{"field": "skills", "value": "Python"}],
                        job_evidence=[{"text": "Python is required."}],
                    )
                )
            ]
        )
        job = requirements(
            job_skill(),
            {
                "category": "language",
                "value": {"language": "Dutch", "level": "C1"},
                "provenance": "explicit",
                "evidence": [{"text": "Dutch C1 is required."}],
            },
            {
                "category": "location",
                "value": "HiddenCity",
                "provenance": "explicit",
                "evidence": [{"text": "Based in HiddenCity."}],
            },
        )

        service.assess(profile(), job)

        messages = model.prompts[0]
        human = messages[-1].content
        payload = json.loads(human.split("\n", 1)[1])
        self.assertEqual(set(payload["candidate"]), {"skills", "experience_years"})
        self.assertEqual(len(payload["job_criteria"]), 1)
        self.assertNotIn("Dutch", human)
        self.assertNotIn("HiddenCity", human)
        self.assertNotIn("preferred_locations", human)
        self.assertNotIn("work_arrangement", human)

    def test_ungrounded_candidate_or_job_evidence_is_rejected(self):
        invalid = criterion_result(
            supporting=[{"field": "skills", "value": "Rust"}],
            job_evidence=[{"text": "Python is required."}],
        )
        service, _model = self.service([model_result(invalid)])

        with self.assertRaises(CandidateMatchError) as raised:
            service.assess(profile(), requirements(job_skill()))

        self.assertEqual(raised.exception.reason, "invalid_output")

        wrong_job_evidence = criterion_result(
            supporting=[{"field": "skills", "value": "Python"}],
            job_evidence=[{"text": "Python experience is not needed."}],
        )
        service, _model = self.service([model_result(wrong_job_evidence)])
        with self.assertRaises(CandidateMatchError):
            service.assess(profile(), requirements(job_skill()))

    def test_text_only_or_reference_only_job_evidence_matches_combined_input(self):
        combined_evidence = {
            "text": "Python is required.",
            "source_reference": "posting#skills",
        }
        job = requirements(
            {
                "category": "skill",
                "value": "Python",
                "provenance": "explicit",
                "evidence": [combined_evidence],
            }
        )

        for job_evidence in (
            [{"text": "Python is required."}],
            [{"source_reference": "posting#skills"}],
            [{"text": "Python is required.", "source_reference": "posting#skills"}],
        ):
            with self.subTest(job_evidence=job_evidence):
                output = criterion_result(
                    supporting=[{"field": "skills", "value": "Python"}],
                    job_evidence=job_evidence,
                )
                service, _model = self.service([model_result(output)])
                assessment = service.assess(profile(), job)
                self.assertEqual(assessment.outcome, MatchOutcome.match)

        unrelated = criterion_result(
            supporting=[{"field": "skills", "value": "Python"}],
            job_evidence=[{"text": "Rust is required."}],
        )
        service, _model = self.service([model_result(unrelated)])
        with self.assertRaises(CandidateMatchError):
            service.assess(profile(), job)

        for forged_companion in (
            {"text": "Python is required.", "source_reference": "forged#skills"},
            {"text": "Forged posting excerpt.", "source_reference": "posting#skills"},
        ):
            output = criterion_result(
                supporting=[{"field": "skills", "value": "Python"}],
                job_evidence=[forged_companion],
            )
            service, _model = self.service([model_result(output)])
            with self.subTest(forged_companion=forged_companion), self.assertRaises(
                CandidateMatchError
            ):
                service.assess(profile(), job)

    def test_unsupported_index_provenance_or_status_is_rejected(self):
        for result in (
            criterion_result(index=99),
            criterion_result(provenance="inferred"),
            criterion_result(status="invented"),
        ):
            service, _model = self.service([model_result(result)])
            with self.subTest(result=result), self.assertRaises(CandidateMatchError):
                service.assess(profile(), requirements(job_skill()))

    def test_out_of_range_and_invalid_unknown_scores_are_rejected(self):
        valid_result = criterion_result(
            supporting=[{"field": "skills", "value": "Python"}],
            job_evidence=[{"text": "Python is required."}],
        )
        for score in (-0.01, 1.01, float("nan"), float("inf")):
            service, _model = self.service([model_result(valid_result, score=score)])
            with self.subTest(score=score), self.assertRaises(CandidateMatchError):
                service.assess(profile(), requirements(job_skill()))

        unknown = criterion_result(
            status="unknown",
            missing=["insufficient_comparable_evidence"],
            job_evidence=[{"text": "Python is required."}],
        )
        service, _model = self.service([model_result(unknown, score=0.5)])
        with self.assertRaises(CandidateMatchError):
            service.assess(profile(skills=[]), requirements(job_skill()))

    def test_no_relevant_criteria_returns_unknown_without_model_call(self):
        model = ControlledMatchModel(responses=[])
        assessment = CandidateMatchService(model).assess(
            profile(),
            requirements(
                {
                    "category": "location",
                    "value": "Amsterdam",
                    "provenance": "explicit",
                    "evidence": [{"text": "Based in Amsterdam."}],
                }
            ),
        )
        self.assertEqual(assessment.outcome, MatchOutcome.unknown)
        self.assertIsNone(assessment.score)
        self.assertEqual(model.calls, 0)

    def test_public_assessment_score_bounds_are_validated(self):
        with self.assertRaises(ValidationError):
            CandidateMatchAssessment(
                criteria=[], outcome="partial_match", score=1.1, uncertainty=False
            )

    def test_public_assessment_rejects_outcome_score_inconsistency(self):
        supported = criterion_result(
            supporting=[{"field": "skills", "value": "Python"}],
            job_evidence=[{"text": "Python is required."}],
        )
        with self.assertRaises(ValidationError):
            CandidateMatchAssessment(
                criteria=[supported],
                outcome="no_match",
                score=0.9,
                uncertainty=False,
            )


if __name__ == "__main__":
    unittest.main()
