"""Typed, uncertainty-preserving job requirement schema."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator


class RequirementCategory(StrEnum):
    role = "role"
    location = "location"
    seniority = "seniority"
    skill = "skill"
    experience = "experience"
    language = "language"
    work_arrangement = "work_arrangement"
    other = "other"


class Provenance(StrEnum):
    explicit = "explicit"
    inferred = "inferred"
    unknown = "unknown"


class RequirementEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    text: str | None = Field(default=None, min_length=1)
    source_reference: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def require_text_or_reference(self) -> "RequirementEvidence":
        if self.text is None and self.source_reference is None:
            raise ValueError("evidence must include supporting text or a source_reference")
        return self


class JobRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: RequirementCategory
    value: JsonValue | None
    provenance: Provenance
    evidence: list[RequirementEvidence] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_provenance_and_value(self) -> "JobRequirement":
        if self.provenance is Provenance.unknown:
            if self.value is not None:
                raise ValueError("unknown criteria must have a null value")
            return self

        if self.value is None:
            raise ValueError("explicit and inferred criteria require a non-null value")
        if not self.evidence:
            raise ValueError("explicit and inferred criteria require at least one evidence item")
        return self


class JobRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid")

    criteria: list[JobRequirement] = Field(default_factory=list)
