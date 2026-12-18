"""Request bodies of the REST API (validated by Pydantic)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app import config

ScenarioName = Literal["normal", "peak", "uneven", "incident"]


class ResetRequest(BaseModel):
    scenario: ScenarioName = "normal"
    seed: int = Field(config.DEFAULT_SEED, ge=0)
    mode: Literal["fixed", "adaptive"] = "fixed"


class StepRequest(BaseModel):
    ticks: int = Field(1, ge=1, le=600)


class IncidentRequest(BaseModel):
    text: str = Field(min_length=5, max_length=500)


class CompareRequest(BaseModel):
    scenario: ScenarioName = "peak"
    seed: int = Field(config.DEFAULT_SEED, ge=0)
    ticks: int = Field(1800, ge=300, le=3600)
    sample_every: int = Field(60, ge=10, le=600)
