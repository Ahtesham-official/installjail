"""OSV-backed dependency vulnerability checking.

The checker queries the OSV API for exact npm versions, including transitive
dependencies discovered from package-lock.json. Network and parsing failures are
reported as scan errors; they are never converted into empty or fabricated
vulnerability results.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from ..config import (
    DETAIL_FETCH_ATTEMPTS,
    DETAIL_FETCH_WORKERS,
    ECOSYSTEM_NPM,
    OSV_QUERY_BATCH_ENDPOINT,
    OSV_VULN_ENDPOINT,
    QUERY_BATCH_SIZE,
    SCAN_STATUSES,
    RiskEngineConfig,
)
from ..static_analysis.package_analyzer import Dependency
from ..detection.vulnerability_detection import (
    normalize_osv_vulnerability,
    severity_counts,
)


class OsvError(Exception):
    """Base class for OSV client errors."""


class OsvTransportError(OsvError):
    """A network, timeout, or invalid-response error occurred."""


class OsvHttpStatusError(OsvError):
    """OSV returned an HTTP error status."""

    def __init__(self, status: int, body: str = "", retry_after: str | None = None):
        super().__init__(f"OSV returned HTTP {status}")
        self.status = status
        self.body = body
        self.retry_after = retry_after


class HttpClient(Protocol):
    def post_json(self, url: str, payload: Mapping[str, Any], timeout: float) -> Any:
        ...

    def get_json(self, url: str, timeout: float) -> Any:
        ...


class UrllibHttpClient:
    """Small stdlib HTTP client used by default."""

    def __init__(self, user_agent: str):
        self.user_agent = user_agent

    def _request(
        self,
        method: str,
        url: str,
        payload: Mapping[str, Any] | None,
        timeout: float,
    ) -> Any:
        data = None
        headers = {
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=timeout) as response:
                body = response.read()
                return json.loads(body)
        except HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            raise OsvHttpStatusError(exc.code, body, retry_after) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise OsvTransportError(str(exc)) from exc
        except json.JSONDecodeError as exc:
            raise OsvTransportError(f"OSV returned invalid JSON: {exc}") from exc

    def post_json(self, url: str, payload: Mapping[str, Any], timeout: float) -> Any:
        return self._request("POST", url, payload, timeout)

    def get_json(self, url: str, timeout: float) -> Any:
        return self._request("GET", url, None, timeout)


@dataclass
class ScanSkip:
    name: str
    version: str | None
    reason: str
    detail: str = ""


@dataclass
class DependencyScan:
    status: str = "skipped"
    vulnerabilities: tuple[dict[str, Any], ...] = ()
    dependencies_checked: int = 0
    skipped: tuple[ScanSkip, ...] = ()
    excluded: tuple[ScanSkip, ...] = ()
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    details_unavailable: tuple[str, ...] = ()
    osv_base_url: str = ""
    scanned_at: str | None = None

    @property
    def counts(self) -> dict[str, int]:
        return severity_counts(self.vulnerabilities)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "scan_status": self.status,
            "ecosystem": ECOSYSTEM_NPM,
            "api": self.osv_base_url or None,
            "dependencies_checked": self.dependencies_checked,
            "vulnerabilities": list(self.vulnerabilities),
            "vulnerability_count": len(self.vulnerabilities),
            "counts_by_severity": self.counts,
            "skipped": [item.__dict__ for item in self.skipped],
            "excluded": [item.__dict__ for item in self.excluded],
            "details_unavailable": list(self.details_unavailable),
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "scanned_at": self.scanned_at,
        }


class OsvDependencyChecker:
    def __init__(
        self,
        *,
        base_url: str = "https://api.osv.dev",
        timeout: float = 10.0,
        retries: int = 2,
        retry_backoff_seconds: float = 0.5,
        http_client: HttpClient | None = None,
        user_agent: str = "InstallJail-RiskEngine/1.0.0",
        batch_size: int = QUERY_BATCH_SIZE,
        detail_workers: int = DETAIL_FETCH_WORKERS,
        detail_attempts: int = DETAIL_FETCH_ATTEMPTS,
        details_limit: int = 12_000,
        config: RiskEngineConfig | None = None,
    ):
        resolved = config or RiskEngineConfig()
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout or resolved.osv_timeout_seconds)
        self.retries = max(0, int(retries))
        self.retry_backoff_seconds = float(retry_backoff_seconds)
        self.http_client: HttpClient = http_client or UrllibHttpClient(user_agent)
        self.batch_size = max(1, int(batch_size))
        self.detail_workers = max(1, int(detail_workers))
        self.detail_attempts = max(1, int(detail_attempts))
        self.details_limit = int(details_limit)
        self.user_agent = user_agent

    def scan(
        self,
        dependencies: Iterable[Dependency],
        *,
        include_dev: bool = True,
    ) -> DependencyScan:
        dependencies = list(dependencies)
        skipped: list[ScanSkip] = []
        excluded: list[ScanSkip] = []
        queries: list[tuple[Dependency, str]] = []

        for dependency in dependencies:
            if dependency.peer and not include_dev:
                excluded.append(
                    ScanSkip(
                        dependency.name,
                        dependency.resolved_version,
                        "peer_dependency_excluded",
                        "Peer dependencies were excluded by include_dev=False.",
                    )
                )
                continue
            if dependency.dev and not include_dev:
                excluded.append(
                    ScanSkip(
                        dependency.name,
                        dependency.resolved_version,
                        "dev_dependency_excluded",
                        "Development dependencies were excluded by include_dev=False.",
                    )
                )
                continue
            if not dependency.registry:
                skipped.append(
                    ScanSkip(
                        dependency.name,
                        dependency.resolved_version,
                        "non_registry",
                        "The dependency is not an npm registry package; OSV version lookup does not apply.",
                    )
                )
                continue
            version = dependency.resolved_version
            if version is None:
                if dependency.version_status == "exact":
                    version = dependency.spec
                else:
                    skipped.append(
                        ScanSkip(
                            dependency.name,
                            None,
                            "no_resolved_version",
                            "No exact resolved version is available for an OSV query.",
                        )
                    )
                    continue
            if dependency.version_status in {"range", "unresolved"}:
                skipped.append(
                    ScanSkip(
                        dependency.name,
                        version,
                        "unpinned_range",
                        "The dependency version is a range and was not resolved to an exact version.",
                    )
                )
                continue
            queries.append((dependency, version))

        unique: dict[tuple[str, str], tuple[Dependency, str]] = {}
        for dependency, version in queries:
            unique.setdefault((dependency.name, version), (dependency, version))

        if not unique:
            status = "skipped" if not skipped else "partial"
            return DependencyScan(
                status=status,
                skipped=tuple(skipped),
                excluded=tuple(excluded),
                osv_base_url=self.base_url,
                warnings=["No npm registry dependencies were available to query."] if not skipped else [],
            )

        query_items = list(unique.values())
        vulnerability_map: dict[str, dict[str, Any]] = {}
        query_errors: list[str] = []
        failed_queries = 0
        details_unavailable: list[str] = []
        pagination_complete = True

        for start in range(0, len(query_items), self.batch_size):
            chunk = query_items[start : start + self.batch_size]
            payload = {
                "queries": [
                    {
                        "package": {"name": dependency.name, "ecosystem": ECOSYSTEM_NPM},
                        "version": version,
                    }
                    for dependency, version in chunk
                ]
            }
            results, pagination_ok = self._query_batch(payload, len(chunk), query_errors)
            pagination_complete = pagination_complete and pagination_ok
            if results is None:
                failed_queries += len(chunk)
                continue

            for (dependency, version), query_results in zip(chunk, results):
                for result in query_results:
                    if not isinstance(result, Mapping):
                        failed_queries += 1
                        query_errors.append(
                            f"OSV returned an invalid result for {dependency.name}@{version}."
                        )
                        continue
                    for entry in result.get("vulns") or []:
                        if not isinstance(entry, Mapping):
                            continue
                        vulnerability_id = entry.get("id")
                        if not isinstance(vulnerability_id, str) or not vulnerability_id:
                            continue
                        match = vulnerability_map.setdefault(
                            vulnerability_id,
                            {"id": vulnerability_id, "packages": []},
                        )
                        package_key = (dependency.name, version)
                        if package_key not in match["packages"]:
                            match["packages"].append(package_key)

        detail_ids = list(vulnerability_map)
        details: dict[str, Any] = {}
        if detail_ids:
            with ThreadPoolExecutor(max_workers=self.detail_workers) as executor:
                future_map = {
                    executor.submit(self._fetch_detail, vulnerability_id): vulnerability_id
                    for vulnerability_id in detail_ids
                }
                for future in as_completed(future_map):
                    vulnerability_id = future_map[future]
                    try:
                        details[vulnerability_id] = future.result()
                    except OsvError as exc:
                        details[vulnerability_id] = {"__error__": str(exc)}

        vulnerabilities: list[dict[str, Any]] = []
        for vulnerability_id, match in vulnerability_map.items():
            detail = details.get(vulnerability_id)
            if isinstance(detail, Mapping) and "__error__" not in detail:
                normalized = normalize_osv_vulnerability(
                    detail,
                    ecosystem=ECOSYSTEM_NPM,
                    details_limit=self.details_limit,
                )
                if normalized is None:
                    details_unavailable.append(vulnerability_id)
                    stub = self._stub_vulnerability(vulnerability_id, "OSV detail had no id")
                    stub["affected_packages"] = [
                        {"name": name, "version": version} for name, version in match["packages"]
                    ]
                    vulnerabilities.append(stub)
                    continue
                normalized["affected_packages"] = [
                    {"name": name, "version": version} for name, version in match["packages"]
                ]
                vulnerabilities.append(normalized)
            else:
                error_message = detail.get("__error__", "OSV detail request failed") if isinstance(detail, Mapping) else "OSV detail request failed"
                details_unavailable.append(vulnerability_id)
                stub = self._stub_vulnerability(vulnerability_id, error_message)
                stub["affected_packages"] = [
                    {"name": name, "version": version} for name, version in match["packages"]
                ]
                vulnerabilities.append(stub)

        vulnerabilities.sort(
            key=lambda item: (
                -{"CRITICAL": 5, "HIGH": 4, "MODERATE": 3, "LOW": 2, "UNKNOWN": 1}.get(
                    str(item.get("severity", "UNKNOWN")).upper(), 0
                ),
                str(item.get("id", "")),
            )
        )

        if failed_queries == len(query_items) and query_items:
            status = "error"
        elif failed_queries or details_unavailable or skipped or not pagination_complete:
            status = "partial"
        else:
            status = "ok"

        warnings = list(query_errors[:20])
        if len(query_errors) > 20:
            warnings.append(f"...and {len(query_errors) - 20} additional query errors.")
        if details_unavailable:
            warnings.append(
                f"{len(details_unavailable)} vulnerability detail request(s) could not be retrieved."
            )
        if skipped:
            warnings.append(f"{len(skipped)} dependency/dependencies were not scanned by OSV.")

        return DependencyScan(
            status=status,
            vulnerabilities=tuple(vulnerabilities),
            dependencies_checked=len(query_items),
            skipped=tuple(skipped),
            excluded=tuple(excluded),
            errors=tuple(query_errors),
            warnings=tuple(warnings),
            details_unavailable=tuple(details_unavailable),
            osv_base_url=self.base_url,
        )

    def _query_batch(
        self,
        payload: Mapping[str, Any],
        expected: int,
        query_errors: list[str],
    ) -> tuple[list[list[Any]] | None, bool]:
        """Run a query batch, following OSV pagination until the token is exhausted."""
        url = self.base_url + OSV_QUERY_BATCH_ENDPOINT
        page_token: str | None = None
        results: list[list[Any]] = [[] for _ in range(expected)]
        seen_tokens: set[str] = set()
        while True:
            request_payload = dict(payload)
            if page_token:
                request_payload["page_token"] = page_token
            try:
                response = self._request_json(url, request_payload)
            except OsvError as exc:
                query_errors.append(f"OSV querybatch failed: {exc}")
                return None, False
            if not isinstance(response, Mapping) or not isinstance(response.get("results"), list):
                query_errors.append("OSV querybatch returned an unexpected response shape.")
                return None, False
            page_results = response.get("results") or []
            if len(page_results) != expected:
                query_errors.append(
                    f"OSV querybatch returned {len(page_results)} results for {expected} queries."
                )
                return None, False
            for index, page_result in enumerate(page_results):
                results[index].append(page_result)
            token = response.get("next_page_token")
            if not token:
                return results, True
            if not isinstance(token, str) or not token or token in seen_tokens:
                query_errors.append(
                    "OSV pagination token was repeated or invalid; results may be incomplete."
                )
                return results, False
            seen_tokens.add(token)
            page_token = token

    def _request_json(self, url: str, payload: Mapping[str, Any]) -> Any:
        attempts = self.retries + 1
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                return self.http_client.post_json(url, payload, self.timeout)
            except OsvHttpStatusError as exc:
                if exc.status in (429, 500, 502, 503, 504) and attempt < self.retries:
                    last_error = exc
                    self._sleep(self.retry_backoff_seconds * (2**attempt))
                    continue
                raise
            except (OsvTransportError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < self.retries:
                    self._sleep(self.retry_backoff_seconds * (2**attempt))
                    continue
                raise OsvTransportError(str(exc)) from exc
            except Exception as exc:
                last_error = exc
                if attempt < self.retries:
                    self._sleep(self.retry_backoff_seconds * (2**attempt))
                    continue
                raise OsvTransportError(str(exc)) from exc
        raise OsvTransportError(str(last_error or "OSV request failed"))

    def _fetch_detail(self, vulnerability_id: str) -> Any:
        url = self.base_url + OSV_VULN_ENDPOINT.format(
            vulnerability_id=quote(vulnerability_id, safe="")
        )
        attempts = self.detail_attempts
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                return self.http_client.get_json(url, self.timeout)
            except (OsvTransportError, OsvHttpStatusError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < attempts - 1:
                    self._sleep(0.25 * (2**attempt))
                    continue
            except Exception as exc:
                last_error = exc
                if attempt < attempts - 1:
                    self._sleep(0.25 * (2**attempt))
                    continue
        raise OsvTransportError(str(last_error or "OSV detail request failed"))

    def _stub_vulnerability(self, vulnerability_id: str, error: str) -> dict[str, Any]:
        return {
            "id": vulnerability_id,
            "aliases": [],
            "summary": "",
            "details": None,
            "severity": "UNKNOWN",
            "cvss": {
                "score": None,
                "vector": None,
                "version": None,
                "basis": "Detail unavailable",
            },
            "cvss_score": None,
            "database_severity": None,
            "reference_url": None,
            "references": [],
            "fixed_versions": [],
            "published": None,
            "updated": None,
            "source": "OSV",
            "details_available": False,
            "detail_error": error,
            "affected_packages": [],
            "query": {"ecosystem": ECOSYSTEM_NPM, "name": None, "version": None},
        }

    @staticmethod
    def _sleep(seconds: float) -> None:
        time.sleep(seconds)