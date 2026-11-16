"""Deterministic hard eligibility checks for location, work, and language."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from backend.app.job_requirements import (
    JobRequirement,
    JobRequirements,
    Provenance,
    RequirementCategory,
    RequirementEvidence,
)
from backend.app.profile_models import Profile, Proficiency, WorkArrangement


class EligibilityOutcome(StrEnum):
    suitable = "suitable"
    excluded = "excluded"
    uncertain = "uncertain"


class CriterionOutcome(StrEnum):
    compatible = "compatible"
    conflict = "conflict"
    uncertain = "uncertain"


class EligibilityCriterionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: RequirementCategory
    value: JsonValue | None
    provenance: Provenance
    outcome: CriterionOutcome
    rule: str
    reason: str
    candidate_evidence: list[str] = Field(default_factory=list)
    job_evidence: list[RequirementEvidence] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_reason_for_non_compatible(self) -> "EligibilityCriterionResult":
        if self.outcome is not CriterionOutcome.compatible and not self.reason.strip():
            raise ValueError("uncertain or conflicting criteria require a reason")
        return self


class EligibilityAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: EligibilityOutcome
    criteria: list[EligibilityCriterionResult]
    reasons: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_aggregate_reason(self) -> "EligibilityAssessment":
        if self.outcome in {EligibilityOutcome.excluded, EligibilityOutcome.uncertain}:
            if not any(reason.strip() for reason in self.reasons):
                raise ValueError("excluded or uncertain assessments require at least one reason")
        return self


_LANGUAGE_LEVELS = {
    Proficiency.A1.value: 0,
    Proficiency.A2.value: 1,
    Proficiency.B1.value: 2,
    Proficiency.B2.value: 3,
    Proficiency.C1.value: 4,
    Proficiency.C2.value: 5,
    Proficiency.native.value: 6,
}


def assess_eligibility(profile: Profile, requirements: JobRequirements) -> EligibilityAssessment:
    """Evaluate supported hard constraints without inference or external I/O."""
    if not isinstance(profile, Profile):
        raise TypeError("profile must be a validated Profile")
    if not isinstance(requirements, JobRequirements):
        raise TypeError("requirements must be validated JobRequirements")

    # Revalidate model instances so objects built with model_construct cannot
    # bypass the public schema's checks at this deterministic boundary.
    profile = Profile.model_validate(profile.model_dump(mode="python"))
    requirements = JobRequirements.model_validate(requirements.model_dump(mode="python"))

    results = [_evaluate_criterion(profile, criterion) for criterion in requirements.criteria]
    conflicts = [result for result in results if result.outcome is CriterionOutcome.conflict]
    uncertain = [result for result in results if result.outcome is CriterionOutcome.uncertain]

    if conflicts:
        outcome = EligibilityOutcome.excluded
        reasons = [result.reason for result in conflicts]
    elif uncertain:
        outcome = EligibilityOutcome.uncertain
        reasons = [result.reason for result in uncertain]
    elif results:
        outcome = EligibilityOutcome.suitable
        reasons = []
    else:
        outcome = EligibilityOutcome.uncertain
        reasons = ["No job eligibility criteria were available to evaluate."]

    return EligibilityAssessment(outcome=outcome, criteria=results, reasons=reasons)


def _evaluate_criterion(
    profile: Profile, criterion: JobRequirement
) -> EligibilityCriterionResult:
    if criterion.provenance is Provenance.unknown:
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "provenance",
            "The job criterion is unknown.",
        )
    if criterion.provenance is Provenance.inferred:
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "explicit_only",
            "Inferred job criteria cannot trigger deterministic eligibility decisions.",
        )

    if criterion.category is RequirementCategory.location:
        return _evaluate_location(profile, criterion)
    if criterion.category is RequirementCategory.work_arrangement:
        return _evaluate_work_arrangement(profile, criterion)
    if criterion.category is RequirementCategory.language:
        return _evaluate_language(profile, criterion)

    return _result(
        criterion,
        CriterionOutcome.uncertain,
        "out_of_scope",
        "This criterion requires semantic assessment or another rule outside deterministic eligibility checks.",
    )


def _evaluate_location(
    profile: Profile, criterion: JobRequirement
) -> EligibilityCriterionResult:
    job_location = criterion.value
    if not isinstance(job_location, str) or not _normalize_text(job_location):
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "location_exact",
            "The explicit job location is missing or unsupported.",
        )

    if not profile.preferred_locations:
        return _result(
            criterion,
            CriterionOutcome.compatible,
            "location_unrestricted",
            "No preferred locations are configured, so location imposes no restriction.",
        )

    normalized_job = _normalize_text(job_location)
    normalized_preferences = {_normalize_text(location) for location in profile.preferred_locations}
    if normalized_job in normalized_preferences:
        return _result(
            criterion,
            CriterionOutcome.compatible,
            "location_exact",
            "The job location exactly matches a preferred location after case and whitespace normalization.",
            candidate_evidence=[
                location
                for location in profile.preferred_locations
                if _normalize_text(location) == normalized_job
            ],
        )
    return _result(
        criterion,
        CriterionOutcome.conflict,
        "location_exact",
        "The explicit job location does not exactly match any preferred location.",
        candidate_evidence=list(profile.preferred_locations),
    )


def _evaluate_work_arrangement(
    profile: Profile, criterion: JobRequirement
) -> EligibilityCriterionResult:
    job_value = criterion.value
    if not isinstance(job_value, str):
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "work_arrangement_enum",
            "The explicit job work arrangement is missing or unsupported.",
        )
    job_arrangement = job_value.strip().casefold()
    valid_values = {arrangement.value for arrangement in WorkArrangement}
    if job_arrangement not in valid_values:
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "work_arrangement_enum",
            "The explicit job work arrangement uses an unsupported value.",
        )
    if profile.work_arrangement is WorkArrangement.any or job_arrangement == WorkArrangement.any.value:
        return _result(
            criterion,
            CriterionOutcome.compatible,
            "work_arrangement_any",
            "The profile or job states any work arrangement, so this criterion imposes no restriction.",
            candidate_evidence=[profile.work_arrangement.value],
        )
    if profile.work_arrangement.value == job_arrangement:
        return _result(
            criterion,
            CriterionOutcome.compatible,
            "work_arrangement_exact",
            "The profile work arrangement matches the explicit job arrangement.",
            candidate_evidence=[profile.work_arrangement.value],
        )
    return _result(
        criterion,
        CriterionOutcome.conflict,
        "work_arrangement_exact",
        "The explicit job work arrangement conflicts with the configured profile arrangement.",
        candidate_evidence=[profile.work_arrangement.value],
    )


def _evaluate_language(
    profile: Profile, criterion: JobRequirement
) -> EligibilityCriterionResult:
    language_value = criterion.value
    if not isinstance(language_value, dict):
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "language_minimum",
            "The explicit job language requirement must identify a language and minimum level.",
        )
    job_language = language_value.get("language")
    job_level_value = language_value.get("level")
    if not isinstance(job_language, str) or not _normalize_text(job_language):
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "language_minimum",
            "The explicit job language name is missing or unsupported.",
        )
    job_level = _normalize_level(job_level_value)
    if job_level is None:
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "language_minimum",
            "The explicit job language minimum is missing or unsupported.",
        )

    normalized_language = _normalize_text(job_language)
    matching = [
        language
        for language in profile.languages
        if _normalize_text(language.language) == normalized_language
    ]
    if not matching:
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "language_minimum",
            "The profile has no stated proficiency for the required language.",
        )

    levels = {_LANGUAGE_LEVELS[language.proficiency.value] for language in matching}
    if len(levels) > 1:
        return _result(
            criterion,
            CriterionOutcome.uncertain,
            "language_minimum",
            "The profile contains conflicting proficiency levels for the required language.",
            candidate_evidence=[language.proficiency.value for language in matching],
        )

    candidate_level = next(iter(levels))
    candidate_evidence = [
        f"{language.language}: {language.proficiency.value}" for language in matching
    ]
    if candidate_level >= job_level:
        return _result(
            criterion,
            CriterionOutcome.compatible,
            "language_minimum",
            "The stated profile proficiency meets or exceeds the explicit job minimum.",
            candidate_evidence=candidate_evidence,
        )
    return _result(
        criterion,
        CriterionOutcome.conflict,
        "language_minimum",
        "The stated profile proficiency is below the explicit job minimum.",
        candidate_evidence=candidate_evidence,
    )


def _normalize_level(value: Any) -> int | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if normalized.casefold() == "native":
        normalized = "native"
    else:
        normalized = normalized.upper()
    return _LANGUAGE_LEVELS.get(normalized)


def _normalize_text(value: str) -> str:
    return " ".join(value.split()).casefold()


def _result(
    criterion: JobRequirement,
    outcome: CriterionOutcome,
    rule: str,
    reason: str,
    candidate_evidence: list[str] | None = None,
) -> EligibilityCriterionResult:
    return EligibilityCriterionResult(
        category=criterion.category,
        value=criterion.value,
        provenance=criterion.provenance,
        outcome=outcome,
        rule=rule,
        reason=reason,
        candidate_evidence=candidate_evidence or [],
        job_evidence=[evidence.model_copy(deep=True) for evidence in criterion.evidence],
    )
