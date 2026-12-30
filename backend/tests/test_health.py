from uuid import UUID

import pytest
from conftest import API, DATA


def test_health(client):
    for path in ("/health", API + "/health", API + "/health/ready"):
        r = client.get(path)
        assert r.headers["X-Request-ID"]
        assert r.json() == {
            "status": "ok",
            "database": True,
            "storage": True,
            "risk_engine": "mock",
            "sandbox": "mock",
            "version": "1.0.0",
        }
    paths = client.get("/openapi.json").json()["paths"]
    assert len(paths) == 21
    assert {
        API + path for path in ("/analyze", "/sandbox/jobs/next", "/jobs/{job_id}")
    } <= paths.keys()


def test_cors(client):
    origin = "http://localhost:5173"
    r = client.options(
        API + "/analysis",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert r.headers["access-control-allow-origin"] == origin
    assert (
        client.get(
            API + "/analysis", headers={"Origin": "https://unknown.test"}
        ).status_code
        == 403
    )


@pytest.mark.parametrize("origin", ["http://127.0.0.1:8000", "http://localhost:8000"])
def test_swagger_upload(client, origin):
    url = API + "/packages/upload"
    headers = {"Origin": origin}
    preflight = client.options(
        url, headers={**headers, "Access-Control-Request-Method": "POST"}
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin
    result = client.post(url, headers=headers, files={"file": ("package.json", DATA)})
    assert result.status_code == 201
    assert result.headers["access-control-allow-origin"] == origin
    assert UUID(result.json()["package_id"]).version == 4


@pytest.mark.parametrize(
    "origin",
    [
        "https://unknown.test",
        "http://localhost:8001",
        "http://127.0.0.1.evil.test:8000",
    ],
)
def test_denied_upload(client, origin):
    result = client.post(
        API + "/packages/upload",
        headers={"Origin": origin},
        files={"file": ("package.json", DATA)},
    )
    assert result.status_code == 403
    assert result.json()["error"]["message"] == "Origin denied"
    assert "access-control-allow-origin" not in result.headers
    assert client.get(API + "/packages").json()["total"] == 0
