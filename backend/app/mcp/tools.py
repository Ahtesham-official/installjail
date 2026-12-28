from uuid import UUID

import httpx

from ..schemas.common import Behavior, Risk
from ..schemas.response import Health, JobInfo, PackageInfo, Page, Unified
from .schemas import Limit, Offset


def register(server, c):
    token = c.api_token.get_secret_value()
    headers = {"Authorization": "Bearer " + token} if token else {}
    base = f"http://{c.mcp_host}:{c.mcp_port}/api/v1/"

    async def call(path, method="GET", **kwargs):
        try:
            async with httpx.AsyncClient(
                base_url=base, headers=headers, trust_env=False, timeout=15
            ) as client:
                res = await client.request(method, path, **kwargs)
        except httpx.HTTPError:
            raise ValueError("InstallJail backend unreachable") from None
        if res.is_error:
            raise ValueError(
                f"Backend HTTP {res.status_code}: " + res.json()["error"]["message"]
            )
        return res.json()

    @server.tool(structured_output=True)
    async def check_health() -> Health:
        """Check database, storage and configured integrations."""
        return Health.model_validate(await call("health"))

    @server.tool(structured_output=True)
    async def get_package_info(package_id: UUID) -> PackageInfo:
        """Read metadata and SHA-256."""
        return PackageInfo.model_validate(await call(f"packages/{package_id}"))

    @server.tool(structured_output=True)
    async def list_packages(limit: Limit = 20, offset: Offset = 0) -> Page[PackageInfo]:
        """Page through stored packages."""
        return Page[PackageInfo].model_validate(
            await call("packages", params={"limit": limit, "offset": offset})
        )

    @server.tool(structured_output=True)
    async def analyze_package(package_id: UUID) -> JobInfo:
        """Queue an existing package for analysis."""
        return JobInfo.model_validate(
            await call("analysis", "POST", json={"package_id": str(package_id)})
        )

    @server.tool(structured_output=True)
    async def get_analysis_status(analysis_id: UUID) -> JobInfo:
        """Check job state and progress."""
        return JobInfo.model_validate(await call(f"analysis/{analysis_id}/status"))

    @server.tool(structured_output=True)
    async def get_analysis_result(analysis_id: UUID) -> Unified:
        """Retrieve the finished analysis including partial results."""
        return Unified.model_validate(await call(f"analysis/{analysis_id}/report"))

    @server.tool(structured_output=True)
    async def get_risk_report(analysis_id: UUID) -> Risk:
        """Read static findings and risk evidence."""
        return Risk.model_validate(
            (await call(f"analysis/{analysis_id}/report"))["risk_engine_results"]
        )

    @server.tool(structured_output=True)
    async def get_sandbox_report(analysis_id: UUID) -> Behavior:
        """Read sandbox activity."""
        return Behavior.model_validate(await call(f"sandbox/{analysis_id}"))

    @server.tool(structured_output=True)
    async def get_unified_report(analysis_id: UUID) -> Unified:
        """Read the complete unified report."""
        return Unified.model_validate(await call(f"analysis/{analysis_id}/report"))

    @server.tool(structured_output=True)
    async def list_analyses(limit: Limit = 20, offset: Offset = 0) -> Page[JobInfo]:
        """Page through job history."""
        return Page[JobInfo].model_validate(
            await call("analysis", params={"limit": limit, "offset": offset})
        )

    @server.tool(structured_output=True)
    async def cancel_analysis(analysis_id: UUID) -> JobInfo:
        """Cancel a queued or running job."""
        return JobInfo.model_validate(
            await call(f"analysis/{analysis_id}/cancel", "POST")
        )
