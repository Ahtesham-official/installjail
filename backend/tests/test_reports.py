import json
from uuid import uuid4

from conftest import API, finish, start


def test_reports(client, config):
    assert client.get(API + "/reports/" + str(uuid4())).status_code == 404
    path = start(client)
    j = finish(client, path)
    assert j["status"] == "COMPLETED" and j["progress"] == 100
    report = client.get(path + "/report").json()
    assert report["is_mock"] and report["overall_assessment"] == "INCONCLUSIVE"
    for key in ("risk_engine_results", "sandbox_results"):
        assert (
            report[key]["integration_mode"] == "mock"
            and report[key]["status"] == "success"
        )
    key = report["report_id"]
    assert json.loads((config.report_dir / (key + ".json")).read_text()) == report
    url = API + "/reports/" + key
    assert (
        client.get(url).json()
        == report
        == client.get(API + "/reports").json()["items"][0]
    )
    r = client.get(url + "/download")
    assert r.json() == report and "attachment" in r.headers["Content-Disposition"]
    assert (
        client.get(API + "/sandbox/" + j["analysis_id"]).json()
        == report["sandbox_results"]
    )
