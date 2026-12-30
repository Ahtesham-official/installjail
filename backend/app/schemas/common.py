from typing import Annotated, Literal

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

from ..core.config import Mode

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


class Component(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    status: Literal["success", "partial", "failed", "timeout", "unavailable"]
    integration_mode: Mode
    findings: list[dict] = []
    warnings: list[str] = []
    recommendations: list[str] = []
    duration: float = Field(0, ge=0)


class Risk(Component):
    risk_score: float | None = None
    classification: str | None = None
    evidence: dict = {}


class Behavior(Component):
    integration_mode: Literal["mock", "real", "unavailable", "worker"]
    sandbox_job_id: str | None = None
    file_activity: list[dict] = []
    process_activity: list[dict] = []
    network_activity: list[dict] = []
