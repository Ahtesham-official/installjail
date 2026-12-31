"""Sandbox worker that polls FastAPI for package analysis jobs and executes them."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from sandbox.backend_client import BackendClient
from sandbox.executor.execute_package import PackageExecutor
from sandbox.executor.launch import SandboxConfig, SandboxLauncher
from sandbox.worker.npm_fetcher import NpmFetcher


class SandboxWorker:
    """Polls the FastAPI job queue, pre-fetches npm tarballs, and runs isolated sandboxes."""

    def __init__(
        self,
        backend_client: BackendClient,
        executor: PackageExecutor | None = None,
        fetcher: NpmFetcher | None = None,
    ) -> None:
        self.backend_client = backend_client
        self.executor = executor or PackageExecutor(backend_client=backend_client)
        self.fetcher = fetcher or NpmFetcher()

    def fetch_next_job(self) -> dict[str, Any] | None:
        """Poll `GET /api/v1/sandbox/jobs/next` for a queued analysis job."""
        url = f"{self.backend_client.base_url}/api/v1/sandbox/jobs/next"
        headers = {"Accept": "application/json"}
        if self.backend_client.api_key:
            headers["Authorization"] = f"Bearer {self.backend_client.api_key}"

        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.backend_client.timeout_seconds) as resp:
                if resp.status == 204:
                    return None
                body = resp.read().decode("utf-8").strip()
                return json.loads(body) if body else None
        except urllib.error.HTTPError as exc:
            if exc.code in (204, 404):
                return None
            raise

    def process_job(self, job: dict[str, Any]) -> dict[str, Any]:
        """Execute a single queued job (`package_name` or `package_path`) in the sandbox."""
        job_id = job.get("job_id")
        package_name = job.get("package_name")
        version = job.get("version", "latest")
        package_path = job.get("package_path")

        if package_name:
            with tempfile.TemporaryDirectory() as tmp_dir:
                extracted_dir, meta = self.fetcher.download_and_extract(
                    str(package_name),
                    Path(tmp_dir) / "pkg",
                    version=str(version),
                )
                report = self.executor.execute_package(extracted_dir, job_id=job_id)
                report["package_name"] = meta.get("name", package_name)
                report["package_version"] = meta.get("version", version)
                return report

        if package_path:
            return self.executor.execute_package(str(package_path), job_id=job_id)

        raise ValueError("Job must include either 'package_name' or 'package_path'")

    def poll_once(self) -> dict[str, Any] | None:
        """Fetch and process one job if available; return the report or None."""
        job = self.fetch_next_job()
        if not job:
            return None
        return self.process_job(job)

    def run_forever(self, *, poll_interval: float = 3.0) -> None:
        """Continuously poll the backend queue until interrupted."""
        while True:
            try:
                self.poll_once()
            except KeyboardInterrupt:
                break
            except Exception as exc:  # noqa: BLE001
                print(f"[SandboxWorker] Error polling/processing job: {exc}")
            time.sleep(poll_interval)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the InstallJail sandbox queue worker.")
    parser.add_argument(
        "--backend-url",
        default=os.environ.get("INSTALLJAIL_BACKEND_URL", "http://127.0.0.1:8000"),
        help="FastAPI backend base URL (or set INSTALLJAIL_BACKEND_URL).",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("INSTALLJAIL_API_KEY"),
        help="Bearer token matching backend WORKER_TOKENS (or set INSTALLJAIL_API_KEY).",
    )
    parser.add_argument(
        "--runtime",
        default=os.environ.get("INSTALLJAIL_RUNTIME") or None,
        help="Optional Docker runtime (e.g. 'runsc' for gVisor).",
    )
    parser.add_argument("--poll-interval", type=float, default=3.0, help="Seconds between polls.")
    args = parser.parse_args()

    client = BackendClient(args.backend_url, api_key=args.api_key)
    launcher = SandboxLauncher(SandboxConfig(runtime=args.runtime))
    executor = PackageExecutor(launcher=launcher, backend_client=client)
    worker = SandboxWorker(backend_client=client, executor=executor)
    worker.run_forever(poll_interval=args.poll_interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
