from conftest import API, finish, start
from fastapi.testclient import TestClient

from app.main import create_app
from app.models.analysis import Job


def test_real_risk_and_restart(config):
    config.risk_engine_mode = "real"
    with TestClient(create_app(config)) as c:
        path = start(c)
        job = finish(c, path)
        report = c.get(path + "/report").json()
        risk = report["risk_engine_results"]
        assert risk["integration_mode"] == "real" and risk["risk_score"] is not None
        assert (
            risk["evidence"]["analysis"]["checks"]["vulnerability_scan"]["status"]
            == "skipped"
        )
    from app.database.database import connect

    db = connect(config.database_url)
    with db.begin() as s:
        interrupted = Job(
            package_id=job["package_id"], status="RUNNING", integration_modes={}
        )
        s.add(interrupted)
    db.kw["bind"].dispose()
    with TestClient(create_app(config)) as c:
        assert c.get(path + "/report").json() == report
        assert (
            c.get(API + "/analysis/" + interrupted.analysis_id).json()["status"]
            == "FAILED"
        )
        assert c.get(API + "/packages").json()["total"] == 1
