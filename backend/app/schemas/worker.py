"""Wire formats from sandbox/worker/queue_worker.py and PackageExecutor._build_report."""

from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    field_validator,
    model_validator,
)

from .request import Event

_NAME = r"[a-z0-9~-][a-z0-9._~-]*"
_NUMBER = r"(?:0|[1-9][0-9]*)"
_PRE = rf"(?:{_NUMBER}|[0-9]*[A-Za-z-][A-Za-z0-9-]*)"
_SEMVER = rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}(?:-{_PRE}(?:\.{_PRE})*)?(?:\+[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?"


class Analyze(BaseModel):
    model_config = ConfigDict(extra="forbid")
    package_name: str = Field(max_length=214, pattern=rf"^(?:@{_NAME}/)?{_NAME}$")
    version: str = Field(
        default="latest", max_length=128, pattern=rf"^(?:{_SEMVER}|[a-z][a-z0-9_-]*)$"
    )

    @model_validator(mode="after")
    def check_spec(self):
        if self.package_name in {"node_modules", "favicon.ico"} or self.version in {
            "x",
            "v",
        }:
            raise ValueError("Invalid registry reference")
        return self


class Assignment(Analyze):
    job_id: str


Severity = Literal["info", "low", "medium", "high", "critical"]
timestamp = TypeAdapter(AwareDatetime)


class WorkerEvent(Event):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    event_type: str = Field(min_length=1)
    severity: Severity

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, value):
        timestamp.validate_python(value)
        return value


class Pattern(BaseModel):
    pattern: str = Field(min_length=1)
    description: str
    timestamp: AwareDatetime
    severity: Severity


class Summary(BaseModel):
    model_config = ConfigDict(strict=True)
    total_events: int = Field(ge=0)
    suspicious_events: int = Field(ge=0)
    pattern_count: int = Field(ge=0)
    highest_severity: Severity


class Cleanup(BaseModel):
    model_config = ConfigDict(strict=True)
    ok: bool
    container_removed: bool
    verified_gone: bool
    temp_cleaned: bool | None = None


class WorkerExecution(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    job_id: str = Field(min_length=1)
    run_id: str
    exit_code: int
    error: str | None
    timed_out: bool
    cleanup_ok: bool
    package_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    package_path: str
    azure_vm_id: str | None = None
    azure_region: str | None = None
    started_at: AwareDatetime = Field(strict=False)
    completed_at: AwareDatetime = Field(strict=False)
    cleanup: Cleanup
    summary: Summary
    suspicious_patterns: list[Pattern]
    events: list[WorkerEvent]

    @model_validator(mode="after")
    def consistent(self):
        if self.job_id != self.run_id or self.completed_at < self.started_at:
            raise ValueError("Inconsistent run identity or times")
        if self.cleanup.ok != self.cleanup_ok or (
            self.cleanup_ok
            and not (
                self.cleanup.container_removed
                and self.cleanup.verified_gone
                and self.cleanup.temp_cleaned is not False
            )
        ):
            raise ValueError("Inconsistent cleanup")
        levels = ("info", "low", "medium", "high", "critical")
        highest = max(
            (
                levels.index(item.severity)
                for item in [*self.events, *self.suspicious_patterns]
            ),
            default=0,
        )
        if (
            self.summary.total_events != len(self.events)
            or self.summary.pattern_count != len(self.suspicious_patterns)
            or self.summary.suspicious_events
            != sum(e.severity in ("high", "critical") for e in self.events)
            or self.summary.highest_severity != levels[highest]
        ):
            raise ValueError("Inconsistent event summary")
        return self
