"""FastAPI backend client for delivering sandbox execution results and monitoring events."""

from __future__ import annotations

import json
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
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.api_key = api_key

    def send_execution_report(self, report: dict[str, Any]) -> dict[str, Any]:
        """POST a full sandbox execution report to `/api/v1/sandbox/results`."""
        return self._post_json(f"{self.base_url}/api/v1/sandbox/results", report)

    def send_events(self, events: list[dict[str, Any]]) -> dict[str, Any]:
        """POST a batch of behavioral monitoring events to `/api/v1/sandbox/events`."""
        return self._post_json(f"{self.base_url}/api/v1/sandbox/events", {"events": events})

    def _post_json(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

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
            return {
                "ok": False,
                "status_code": exc.code,
                "response": exc.read().decode("utf-8", errors="replace"),
                "error": str(exc),
            }
        except urllib.error.URLError as exc:
            return {
                "ok": False,
                "status_code": None,
                "response": None,
                "error": str(exc.reason),
            }
