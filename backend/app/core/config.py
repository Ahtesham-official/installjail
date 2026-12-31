from pathlib import Path
from typing import Literal

from pydantic import PositiveFloat, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

VERSION = "1.0.0"
Mode = Literal["mock", "real", "unavailable"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8-sig", extra="ignore"
    )
    app_name: str = "InstallJail"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: PositiveInt = 8000
    debug: bool = False
    database_url: str = "sqlite:///storage/installjail.db"
    upload_dir: Path = Path("storage/uploads")
    report_dir: Path = Path("storage/reports")
    max_upload_size_mb: PositiveInt = 20
    max_expanded_mb: PositiveInt = 64
    max_entries: PositiveInt = 1000
    allowed_extensions: list[str] = ["package.json", ".zip", ".whl", ".tgz", ".tar.gz"]
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "https://installjail-4duv.vercel.app",
    ]
    risk_engine_mode: Mode = "mock"
    sandbox_mode: Mode = "mock"
    analysis_timeout_seconds: PositiveFloat = 90
    max_concurrent_jobs: PositiveInt = 2
    mcp_transport: Literal["stdio"] = "stdio"
    mcp_host: Literal["localhost", "127.0.0.1"] = "127.0.0.1"
    mcp_port: PositiveInt = 8000
    log_level: str = "INFO"
    api_token: SecretStr = SecretStr("")
    telemetry_token: SecretStr = SecretStr("")
    worker_tokens: list[SecretStr] = []
    worker_lease_seconds: PositiveInt = 300
    worker_max_attempts: PositiveInt = 3

    @property
    def allowed_origins(self) -> list[str]:
        """Include local Swagger UI when serving on loopback."""
        origins = set(self.cors_origins)
        if self.app_host in ("127.0.0.1", "localhost"):
            origins.update(
                f"http://{host}:{self.app_port}" for host in ("127.0.0.1", "localhost")
            )
        return sorted(origins)
