"""The strict output schema for one clinical note."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class StrictModel(BaseModel):
    # extra="forbid": unknown fields are an error. strict=True: no silent type conversion (5 -> "5").
    model_config = ConfigDict(extra="forbid", strict=True)


class Medication(StrictModel):
    name: str
    dose: str | None  # no default, so the model must say null explicitly
    status: Literal["active", "stopped", "prescribed", "uncertain"]


class NoteExtraction(StrictModel):
    symptoms: list[str]
    medications: list[Medication]
    allergies_or_warnings: list[str]
    follow_up_actions: list[str]
    uncertainty_flags: list[str]
