from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

from .common import Behavior, Risk

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    total: int
    offset: int
    limit: int
    items: list[T]


class PackageInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    package_id: str
    original_filename: str
    file_size: int
    sha256: str
    package_type: str
    uploaded_at: str
    status: str = "UPLOADED"


class JobInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    analysis_id: str
    package_id: str
    status: str
    progress: int
    created_at: str
    started_at: str | None
    completed_at: str | None
    error: str | None
    integration_modes: dict[str, str]


class Unified(BaseModel):
    report_id: str
    analysis_id: str
    package_id: str
    package_metadata: PackageInfo
    sha256: str
    analysis_status: str
    risk_engine_results: Risk
    sandbox_results: Behavior
    overall_assessment: str
    findings: list[dict]
    recommendations: list[str]
    warnings: list[str]
    integration_modes: dict[str, str]
    is_mock: bool
    created_at: str
    analysis_duration: float


class Health(BaseModel):
    status: str
    database: bool
    storage: bool
    risk_engine: str
    sandbox: str
    version: str
