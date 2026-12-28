from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Create(BaseModel):
    model_config = ConfigDict(extra="forbid")
    package_id: UUID


class Event(BaseModel):
    event_type: str
    timestamp: str
    process: str
    severity: str
    file: str | None = None
    details: dict = {}


class Events(BaseModel):
    events: list[Event]


class Execution(Events):
    run_id: str
    exit_code: int
    timed_out: bool
    cleanup_ok: bool
    error: str | None
    summary: dict
