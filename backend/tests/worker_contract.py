"""Opt-in HTTP test with Tanya's SandboxWorker on PYTHONPATH, no Docker or npm."""

import socket
import threading
import time
from unittest.mock import Mock

import httpx
import uvicorn
from conftest import API, DATA
from pydantic import SecretStr
from sandbox.backend_client import BackendClient
from sandbox.executor.execute_package import PackageExecutor
from sandbox.executor.launch import CommandResult, SandboxLauncher
from sandbox.worker.queue_worker import SandboxWorker

from app.main import create_app


def test_worker_http_contract(config, tmp_path):
    config.worker_tokens = [SecretStr("contract-worker")]
    config.api_token = SecretStr("contract-api")

    def fake_docker(args, timeout):
        assert args[0] == "docker"
        if args[1] == "inspect":
            return CommandResult(1, "", "No such container")
        return CommandResult(0, "fixture" if args[1] == "create" else "", "")

    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "package.json").write_bytes(DATA)
    fetcher = Mock()
    fetcher.download_and_extract.return_value = (
        pkg,
        {"name": "fixture", "version": "1.0.0"},
    )

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(create_app(config), log_config=None))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.02)
            assert server.started
            backend = BackendClient(url, api_key="contract-worker")
            executor = PackageExecutor(
                launcher=SandboxLauncher(command_runner=fake_docker),
                backend_client=backend,
                logs_dir=tmp_path / "logs",
            )
            worker = SandboxWorker(backend, executor=executor, fetcher=fetcher)
            with httpx.Client(
                base_url=url + API + "/",
                trust_env=False,
                headers={"Authorization": "Bearer contract-api"},
            ) as client:
                job = client.post(
                    "analyze", json={"package_name": "fixture", "version": "latest"}
                )
                assert job.status_code == 202
                key = job.json()["job_id"]
                report = worker.poll_once()
                assert report["job_id"] == key
                assert report["exit_code"] == 0 and report["cleanup_ok"]
                assert report["backend_delivery"]["results"]["status_code"] == 201
                assert report["backend_delivery"]["events"]["status_code"] == 201
                assert worker.poll_once() is None
                status = client.get(f"jobs/{key}").json()
                assert status["status"] == "PARTIAL"
                assert status["report"]["sha256"] == report["package_hash"]
                assert status["report"]["sandbox_results"]["status"] == "success"
        finally:
            server.should_exit = True
            thread.join(5)
            assert not thread.is_alive()
