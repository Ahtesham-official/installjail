"""FastAPI backend client for delivering sandbox execution results and monitoring events."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any


class BackendClient:
    """Sends sandbox telemetry and execution reports to the InstallJail FastAPI backend."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: int = 10,
        api_key: str | None = None,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.5,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.api_key = api_key
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def send_execution_report(self, report: dict[str, Any]) -> dict[str, Any]:
        """POST a full sandbox execution report to `/api/v1/sandbox/results`."""
        return self._post_json(f"{self.base_url}/api/v1/sandbox/results", report)

    def send_events(self, events: list[dict[str, Any]]) -> dict[str, Any]:
        """POST a batch of behavioral monitoring events to `/api/v1/sandbox/events`."""
        return self._post_json(f"{self.base_url}/api/v1/sandbox/events", {"events": events})

    def send_event(self, event: dict[str, Any]) -> dict[str, Any]:
        """POST a single behavioral monitoring event to `/api/v1/sandbox/events`."""
        return self._post_json(f"{self.base_url}/api/v1/sandbox/events", event)

    def _post_json(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        last_result: dict[str, Any] = {
            "ok": False,
            "status_code": None,
            "response": None,
            "error": "No attempts made",
        }
        attempts = max(1, self.max_retries + 1)

        for attempt in range(attempts):
            request = urllib.request.Request(url, data=data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                    body = response.read().decode("utf-8", errors="replace")
                    return {
                        "ok": 200 <= response.status < 300,
                        "status_code": response.status,
                        "response": body,
                        "error": None,
                    }
            except urllib.error.HTTPError as exc:
                last_result = {
                    "ok": False,
                    "status_code": exc.code,
                    "response": exc.read().decode("utf-8", errors="replace"),
                    "error": str(exc),
                }
                if exc.code < 500:
                    break
            except urllib.error.URLError as exc:
                last_result = {
                    "ok": False,
                    "status_code": None,
                    "response": None,
                    "error": str(exc.reason),
                }

            if attempt < attempts - 1 and self.retry_backoff_seconds > 0:
                time.sleep(self.retry_backoff_seconds * (attempt + 1))

        return last_result
