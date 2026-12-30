import time

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

API = "/api/v1"
DATA = b'{"name":"fixture","version":"1.0.0"}'


@pytest.fixture
def config(tmp_path):
    return Settings(
        _env_file=None,
        database_url="sqlite:///" + (tmp_path / "db.sqlite").as_posix(),
        upload_dir=tmp_path / "u",
        report_dir=tmp_path / "r",
        max_upload_size_mb=1,
        api_token="",
        telemetry_token="",
        worker_tokens=[],
        worker_lease_seconds=300,
        worker_max_attempts=3,
        app_host="127.0.0.1",
        risk_engine_mode="mock",
        sandbox_mode="mock",
        analysis_timeout_seconds=2,
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture
def client(config):
    with TestClient(create_app(config)) as client:
        yield client


def upload(client, name="package.json", data=DATA):
    return client.post(API + "/packages/upload", files={"file": (name, data)})


def start(client):
    key = upload(client).json()["package_id"]
    r = client.post(API + "/analysis", json={"package_id": key})
    assert r.status_code == 202 and r.json()["status"] == "QUEUED"
    return API + "/analysis/" + r.json()["analysis_id"]


def finish(client, path):
    for _ in range(200):
        j = client.get(path + "/status").json()
        if j["status"] not in ("QUEUED", "RUNNING"):
            assert j["completed_at"]
            return j
        time.sleep(0.02)
    raise AssertionError("Worker stalled")
