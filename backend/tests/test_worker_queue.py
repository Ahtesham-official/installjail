"""Mock worker HTTP tests using PackageExecutor's on-wire report, before enrichment."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from conftest import API, finish, start
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from app.main import create_app
from app.models.analysis import WorkerTask
from app.models.report import Telemetry
from app.services import worker_service

NEXT = API + "/sandbox/jobs/next"
RESULTS = API + "/sandbox/results"
JOBS = API + "/jobs/"
ANALYZE = API + "/analyze"
A = {"Authorization": "Bearer worker-a"}
B = {"Authorization": "Bearer worker-b"}
LEGACY = {"Authorization": "Bearer telemetry"}
SPEC = {"package_name": "express", "version": "latest"}


@pytest.fixture
def enabled(config):
    config.worker_tokens = [SecretStr("worker-a"), SecretStr("worker-b")]
    config.telemetry_token = SecretStr("telemetry")
    return config


@pytest.fixture
def api(enabled):
    with TestClient(create_app(enabled)) as client:
        yield client


def enqueue(client, spec=SPEC):
    response = client.post(ANALYZE, json=spec)
    assert response.status_code == 202
    key = response.json()["job_id"]
    assert response.json() == {"job_id": key, "status": "QUEUED"}
    return key


def execution(key, **changes):
    ts = "2026-12-24T10:00:00Z"
    return {
        "job_id": key,
        "run_id": key,
        "package_hash": "a" * 64,
        "package_path": "/private/tmp/package",
        "azure_vm_id": None,
        "azure_region": None,
        "started_at": ts,
        "completed_at": "2026-12-24T10:00:02Z",
        "exit_code": 0,
        "error": None,
        "timed_out": False,
        "cleanup_ok": True,
        "cleanup": {
            "ok": True,
            "verified_gone": True,
            "container_removed": True,
            "temp_cleaned": True,
        },
        "events": [
            {
                "event_type": "credential_access",
                "file": ".env",
                "timestamp": ts,
                "process": "node",
                "severity": "high",
            }
        ],
        "summary": {
            "total_events": 1,
            "suspicious_events": 1,
            "pattern_count": 1,
            "highest_severity": "critical",
        },
        "suspicious_patterns": [
            {
                "timestamp": ts,
                "severity": "critical",
                "pattern": "credential_exfiltration_attempt",
                "description": "Test finding",
            }
        ],
        **changes,
    }


@pytest.mark.parametrize(
    "invalid",
    [
        {"package_name": name}
        for name in (
            "",
            "../x",
            "express;id",
            "@scope",
            "a/b",
            "Upper",
            ".dir",
            "a" * 215,
        )
    ]
    + [
        {"version": version}
        for version in (
            "",
            "1.2",
            "1.0.01",
            "1.2.3-01",
            "^1.0.0",
            "https://example.org",
            "latest ",
            "*",
            1,
        )
    ]
    + [{"package_path": "/tmp"}],
)
def test_invalid_package(api, invalid):
    assert api.post(ANALYZE, json=SPEC | invalid).status_code == 422
    assert api.get(NEXT, headers=A).status_code == 204


def test_authentication(enabled):
    enabled.api_token = SecretStr("frontend")
    frontend = {"Authorization": "Bearer frontend"}
    with TestClient(create_app(enabled)) as api:
        for headers in ({}, LEGACY, frontend, {"Authorization": "Bearer wrong"}):
            assert api.get(NEXT, headers=headers).status_code == 401
        assert api.post(ANALYZE, headers=A, json=SPEC).status_code == 401
        key = api.post(ANALYZE, headers=frontend, json=SPEC).json()["job_id"]
        assert api.get(NEXT, headers=A).json()["job_id"] == key
        for headers, code in [({}, 401), (frontend, 401), (LEGACY, 403), (B, 403)]:
            assert (
                api.post(RESULTS, headers=headers, json=execution(key)).status_code
                == code
            )
        assert api.get(JOBS + key, headers=frontend).json()["status"] == "RUNNING"
    enabled.worker_tokens = [enabled.api_token]
    with pytest.raises(ValueError):
        create_app(enabled)


def test_disabled(client):
    assert client.get(NEXT, headers=A).status_code == 401


def test_standalone_executor_telemetry(api):
    assert (
        api.post(RESULTS, headers=LEGACY, json=execution("0abc1234def5")).status_code
        == 201
    )
    assert api.get(API + "/reports").json()["total"] == 0


def test_retry_publishes_to_original_job(api, monkeypatch):
    clock = 1000
    monkeypatch.setattr(worker_service, "time", lambda: clock)
    key = enqueue(api)
    api.get(NEXT, headers=A)
    clock += 301
    attempt = api.get(NEXT, headers=B).json()["job_id"]
    assert api.post(RESULTS, headers=B, json=execution(attempt)).status_code == 201
    report = api.get(JOBS + key).json()["report"]
    assert report["analysis_id"] == key
    assert report["sandbox_results"]["sandbox_job_id"] == attempt
    assert report["sandbox_results"]["status"] == "partial"


def test_publication_failure_rolls_back(api, enabled):
    key = enqueue(api)
    api.get(NEXT, headers=A)
    enabled.report_dir.rmdir()
    assert api.post(RESULTS, headers=A, json=execution(key)).status_code == 500
    assert api.get(JOBS + key).json()["status"] == "RUNNING"
    with api.app.state.db() as db:
        assert db.scalar(select(Telemetry)) is None
    enabled.report_dir.mkdir()
    assert api.post(RESULTS, headers=A, json=execution(key)).status_code == 201


def test_fifo_restart_and_mode_isolation(enabled):
    spec = {"package_name": "@scope/pkg-name", "version": "1.2.3-rc.1+build"}
    with TestClient(create_app(enabled)) as api:
        first = enqueue(api, spec)
        second = enqueue(api, {"package_name": "express"})
        assert api.get(JOBS + first).json()["progress"] == 0
        pkg = api.get(API + "/analysis/" + first).json()["package_id"]
        assert api.post(API + "/analysis", json={"package_id": pkg}).status_code == 409
        api.app.state.workers.run(first)
        assert api.get(NEXT, headers=A).json() == {"job_id": first, **spec}
    with TestClient(create_app(enabled)) as api:
        assert api.get(JOBS + first).json()["status"] == "RUNNING"
        assert api.get(NEXT, headers=B).json() == {"job_id": second, **SPEC}
        assert api.post(RESULTS, headers=A, json=execution(first)).status_code == 201
        path = start(api)
        assert finish(api, path)["status"] == "COMPLETED"
        assert api.get(NEXT, headers=A).status_code == 204
        direct = path.split("/")[-1]
        assert api.post(RESULTS, headers=A, json=execution(direct)).status_code == 409
        assert (
            api.get(JOBS + direct).json()["report"] == api.get(path + "/report").json()
        )


def test_concurrent_claim_and_submission(api):
    key = enqueue(api)
    with ThreadPoolExecutor(8) as pool:
        responses = list(pool.map(lambda h: api.get(NEXT, headers=h), [A, B] * 4))
        assert sorted(r.status_code for r in responses) == [200] + [204] * 7
        assert all(r.headers["cache-control"] == "no-store" for r in responses)
        assert all(not r.content for r in responses if r.status_code == 204)
        winner = next(r for r in responses if r.status_code == 200)
        assert winner.json() == {"job_id": key, **SPEC}
        auth = {"Authorization": winner.request.headers["authorization"]}
        results = list(
            pool.map(
                lambda _: api.post(RESULTS, headers=auth, json=execution(key)), range(4)
            )
        )
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409]
    assert (
        api.post(RESULTS, headers=auth, json=execution(key, exit_code=1)).status_code
        == 409
    )
    with api.app.state.db() as db:
        receipt = db.scalars(select(Telemetry)).one()
        assert receipt.id == db.get(WorkerTask, key).receipt_id
        assert receipt.payload["job_id"] == key
        assert "package_path" not in receipt.payload


def test_report_polling(enabled):
    with TestClient(create_app(enabled)) as api:
        key = enqueue(api)
        assert api.post(RESULTS, headers=A, json=execution(key)).status_code == 409
        api.get(NEXT, headers=A)
        assert api.get(JOBS + key).json()["report"] is None
        data = execution(key)
        assert api.post(RESULTS, headers=A, json=data).status_code == 201
        assert (
            api.post(
                API + "/sandbox/events", headers=A, json={"events": data["events"]}
            ).status_code
            == 201
        )
    with TestClient(create_app(enabled)) as api:
        r = api.get(JOBS + key, headers={"Origin": "http://localhost:5173"})
        assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
        assert r.headers["cache-control"] == "no-store"
        assert "worker-a" not in r.text and "/private" not in r.text
        job = r.json()
        assert job["progress"] == 100 and job["status"] == "PARTIAL"
        report = job["report"]
        assert (
            report
            == api.get(API + "/reports/" + report["report_id"] + "/download").json()
        )
        assert report["sha256"] == data["package_hash"]
        assert report["package_metadata"]["sha256"] is None
        assert report["risk_engine_results"]["status"] == "unavailable"
        assert report["overall_assessment"] == "INCONCLUSIVE" and not report["is_mock"]
        assert report["sandbox_results"]["duration"] == 2
        assert len(report["findings"]) == 2
        assert api.get(JOBS + str(uuid4())).status_code == 404


def test_validation_and_cancellation(api):
    key = enqueue(api)
    api.get(NEXT, headers=A)
    for changes in [
        {"run_id": "wrong"},
        {"timed_out": "false"},
        {"summary": {}},
        {"events": []},
        {"package_hash": "invalid"},
        {"cleanup": {}},
    ]:
        assert (
            api.post(RESULTS, headers=A, json=execution(key, **changes)).status_code
            == 422
        )
    assert api.post(RESULTS, headers=A, json=execution(str(uuid4()))).status_code == 404
    assert api.post(API + "/analysis/" + key + "/cancel").status_code == 200
    assert api.post(RESULTS, headers=A, json=execution(key)).status_code == 409
    assert api.get(JOBS + key).json()["status"] == "CANCELLED"


@pytest.mark.parametrize(
    "failure",
    [
        {"timed_out": True},
        {"exit_code": 1},
        {"error": "private detail"},
        {
            "cleanup_ok": False,
            "cleanup": {
                "ok": False,
                "verified_gone": False,
                "container_removed": False,
            },
        },
    ],
)
def test_failed_execution(api, failure):
    key = enqueue(api)
    api.get(NEXT, headers=A)
    assert (
        api.post(RESULTS, headers=A, json=execution(key, **failure)).status_code == 201
    )
    r = api.get(JOBS + key)
    assert "private detail" not in r.text
    assert r.json()["status"] == "FAILED" and r.json()["error"]
    if failure.get("exit_code"):
        assert "exited with code 1" in r.json()["error"]
    if "cleanup" in failure:
        assert "cleanup failed" in r.json()["error"]
    assert r.json()["report"]["overall_assessment"] == "INCONCLUSIVE"


def test_expiration_and_retry_limit(api, monkeypatch):
    clock = 1000
    monkeypatch.setattr(worker_service, "time", lambda: clock)
    key = enqueue(api)
    old = api.get(NEXT, headers=A).json()["job_id"]
    clock += 300
    assert api.post(RESULTS, headers=A, json=execution(old)).status_code == 409
    retry = api.get(NEXT, headers=A).json()["job_id"]
    assert retry != old
    assert api.post(RESULTS, headers=A, json=execution(old)).status_code == 409
    clock += 300
    assert api.get(JOBS + key).json()["status"] == "QUEUED"
    last = api.get(NEXT, headers=B).json()["job_id"]
    assert last not in (old, retry)
    clock += 300
    job = api.get(JOBS + key).json()
    assert (
        job["status"] == "FAILED" and "lease" in job["error"] and job["report"] is None
    )
    assert api.get(NEXT, headers=A).status_code == 204
    assert api.post(RESULTS, headers=B, json=execution(last)).status_code == 409
