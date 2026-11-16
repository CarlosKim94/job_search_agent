from enum import StrEnum
from decimal import Decimal
import math
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WorkArrangement(StrEnum):
    remote = "remote"
    hybrid = "hybrid"
    on_site = "on_site"
    any = "any"


class Proficiency(StrEnum):
    native = "native"
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"
    C2 = "C2"


class Language(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    language: Annotated[str, Field(min_length=1)]
    proficiency: Proficiency


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    skills: list[Annotated[str, Field(min_length=1)]]
    experience_years: float
    languages: list[Language]
    preferred_locations: list[Annotated[str, Field(min_length=1)]]
    work_arrangement: WorkArrangement

    @field_validator("experience_years", mode="before")
    @classmethod
    def validate_experience(cls, value: object) -> object:
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise ValueError("experience_years must be a non-negative number")
        if not math.isfinite(float(value)) or value < 0:
            raise ValueError("experience_years must be a non-negative number")
        return value
