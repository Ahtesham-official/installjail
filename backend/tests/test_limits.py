import io
import threading
import zipfile

from conftest import API, DATA, finish, start, upload
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import risk_engine_service as risk
from app.services import sandbox_service as sandbox


def test_limits(config):
    config.max_entries = 1
    config.max_expanded_mb = 1
    with TestClient(create_app(config)) as c:
        for names in (["a", "b"], ["large"]):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
                for n in names:
                    z.writestr(n, b"x" * 1048577 if n == "large" else DATA)
            assert upload(c, "test.zip", b.getvalue()).status_code == 400
        assert not list(config.upload_dir.iterdir())
        assert c.get(API + "/packages?limit=0").status_code == 422


def test_bounded(config, monkeypatch):
    config.max_concurrent_jobs = 1
    config.analysis_timeout_seconds = 10
    ready = threading.Event()
    release = threading.Event()
    actual = risk.analyze

    def wait_for_release(*args):
        ready.set()
        release.wait(5)
        return actual(*args)

    monkeypatch.setattr(risk, "analyze", wait_for_release)
    with TestClient(create_app(config)) as c:
        first = start(c)
        try:
            assert ready.wait(3)
            second = start(c)
            assert c.get(first).json()["status"] == "RUNNING"
            assert c.get(second).json()["status"] == "QUEUED"
            assert c.post(second + "/cancel").json()["status"] == "CANCELLED"
        finally:
            release.set()
        assert finish(c, first)["status"] == "COMPLETED"
        assert finish(c, second)["status"] == "CANCELLED"


def test_runner_contract(config, monkeypatch):
    from sandbox.runner import PackageRunner

    config.sandbox_mode = "real"
    monkeypatch.setattr(sandbox, "mode", lambda c: "real")

    def fake(self, package_path):
        assert (package_path / "package.json").read_bytes() == DATA
        return {
            "run_id": "fixture",
            "exit_code": 1,
            "timed_out": False,
            "cleanup_ok": True,
            "error": None,
            "summary": {},
            "events": [],
        }

    monkeypatch.setattr(PackageRunner, "run_package", fake)
    with TestClient(create_app(config)) as c:
        path = start(c)
        assert finish(c, path)["status"] == "PARTIAL"
        result = c.get(path + "/report").json()["sandbox_results"]
        assert result["status"] == "failed" and result["sandbox_job_id"] == "fixture"
        assert result["integration_mode"] == "real"


def test_storage_failure(client, config):
    config.report_dir.rmdir()
    assert client.get(API + "/health/ready").status_code == 503
    path = start(client)
    assert finish(client, path)["status"] == "FAILED"
    assert client.get(path + "/report").status_code == 409
