import time
from uuid import uuid4

import pytest
from conftest import API, finish, start
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import risk_engine_service as risk
from app.services import sandbox_service as sandbox


def test_missing(client):
    for key, code in [("bad", 422), (str(uuid4()), 404)]:
        assert (
            client.post(API + "/analysis", json={"package_id": key}).status_code == code
        )


def slow(*args):
    time.sleep(0.3)


def test_cancel(client, monkeypatch):
    monkeypatch.setattr(risk, "analyze", slow)
    path = start(client)
    assert client.post(path + "/cancel").json()["status"] == "CANCELLED"
    assert client.post(path + "/cancel").status_code == 409
    time.sleep(0.35)
    assert finish(client, path)["status"] == "CANCELLED"
    assert client.get(path + "/report").status_code == 409


@pytest.mark.parametrize(
    "case,status",
    [
        ("invalid", "PARTIAL"),
        ("both", "FAILED"),
        ("timeout", "PARTIAL"),
        ("unavailable", "FAILED"),
    ],
)
def test_failures(config, monkeypatch, case, status):
    if case == "timeout":
        config.analysis_timeout_seconds = 0.1
        monkeypatch.setattr(risk, "analyze", slow)
    elif case == "unavailable":
        config.sandbox_mode = config.risk_engine_mode = "unavailable"
    else:
        monkeypatch.setattr(risk, "analyze", lambda *a: {"unexpected": True})
        if case == "both":
            monkeypatch.setattr(sandbox, "analyze", lambda *a: 1 / 0)
    with TestClient(create_app(config)) as client:
        path = start(client)
        assert finish(client, path)["status"] == status
        report = client.get(path + "/report").json()
        assert report["overall_assessment"] == "INCONCLUSIVE"
        if case == "timeout":
            assert report["risk_engine_results"]["status"] == "timeout"
        if case == "unavailable":
            assert client.get(API + "/health/ready").status_code == 503
