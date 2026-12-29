import asyncio
import socket
import sys
import threading
import time

import httpx
import uvicorn
from conftest import API, DATA
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.main import create_app


async def smoke(port, key):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp.server"],
        env={"MCP_PORT": str(port), "MCP_HOST": "127.0.0.1", "API_TOKEN": "test-token"},
    )
    async with stdio_client(params) as streams, ClientSession(*streams) as s:
        await s.initialize()
        assert {t.name for t in (await s.list_tools()).tools} == {
            "check_health",
            "get_package_info",
            "list_packages",
            "analyze_package",
            "get_analysis_status",
            "get_analysis_result",
            "get_risk_report",
            "get_sandbox_report",
            "get_unified_report",
            "list_analyses",
            "cancel_analysis",
        }

        async def call(name, **args):
            r = await s.call_tool(name, args)
            assert not r.isError and r.structuredContent, r.content
            return r.structuredContent

        assert (await call("check_health"))["database"]
        assert (await call("get_package_info", package_id=key))["package_id"] == key
        assert (await call("list_packages"))["total"] == 1
        job = await call("analyze_package", package_id=key)
        args = {"analysis_id": job["analysis_id"]}
        for _ in range(50):
            if (await call("get_analysis_status", **args))["status"] == "COMPLETED":
                break
            await asyncio.sleep(0.05)
        report = await call("get_unified_report", **args)
        assert await call("get_analysis_result", **args) == report
        assert await call("get_risk_report", **args) == report["risk_engine_results"]
        assert await call("get_sandbox_report", **args) == report["sandbox_results"]
        assert (await call("list_analyses"))["total"] == 1
        assert (await s.call_tool("cancel_analysis", args)).isError
        return report


def test_stdio(config):
    config.api_token = type(config.api_token)("test-token")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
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
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}" + API + "/", trust_env=False
            ) as c:
                assert c.get("packages").status_code == 401
                c.headers["Authorization"] = "Bearer test-token"
                key = c.post(
                    "packages/upload", files={"file": ("package.json", DATA)}
                ).json()["package_id"]
                report = asyncio.run(asyncio.wait_for(smoke(port, key), 30))
                assert c.get("reports/" + report["report_id"]).json() == report
        finally:
            server.should_exit = True
            thread.join(5)
            assert not thread.is_alive()
