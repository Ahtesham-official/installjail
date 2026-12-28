from conftest import API
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.sandbox_service import normalize


def test_delivery(config):
    config.telemetry_token = type(config.api_token)("secret")
    data = {
        "run_id": "fixture",
        "exit_code": 0,
        "timed_out": False,
        "cleanup_ok": True,
        "error": None,
        "summary": {},
        "events": [
            {
                "event_type": "process_spawn",
                "severity": "high",
                "timestamp": "now",
                "process": "fixture",
            }
        ],
    }
    result = normalize(data)
    assert result.process_activity == result.findings and len(result.findings) == 1
    with TestClient(create_app(config)) as client:
        for path in ("events", "results"):
            url = API + "/sandbox/" + path
            assert client.post(url, json=data).status_code == 401
            assert (
                client.post(
                    url, json=data, headers={"Authorization": "Bearer secret"}
                ).status_code
                == 201
            )
