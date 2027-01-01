import io
import json
import zipfile

from fastapi.testclient import TestClient

from app.main import create_app
from conftest import API, finish


PACKAGE = b'{"name":"fixture","version":"1.0.0","dependencies":{"express":"4.18.2"}}'
LOCK = {
    "name": "fixture",
    "version": "1.0.0",
    "lockfileVersion": 3,
    "requires": True,
    "packages": {
        "": {
            "name": "fixture",
            "version": "1.0.0",
            "dependencies": {"express": "4.18.2"},
        },
        "node_modules/express": {
            "version": "4.18.2",
            "resolved": "https://registry.npmjs.org/express/-/express-4.18.2.tgz",
            "integrity": "sha512-p/dDeXt4sBSW1BmueQGDf5Gv+ygKd3kFvFuuCrc5bBbl/1h4HLGGp63I6cUypub0Oueae9d5Zi1lQVQ9a5b6w==",
        },
    },
}


def archive_with_lock():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("package.json", PACKAGE)
        z.writestr("package-lock.json", json.dumps(LOCK))
    return b.getvalue()


def test_archive_lockfile_is_used(config):
    config.risk_engine_mode = "real"
    with TestClient(create_app(config)) as c:
        uploaded = c.post(
            API + "/packages/upload",
            files={"file": ("project.zip", archive_with_lock())},
        )
        assert uploaded.status_code == 201
        started = c.post(
            API + "/analysis", json={"package_id": uploaded.json()["package_id"]}
        )
        assert started.status_code == 202
        path = API + "/analysis/" + started.json()["analysis_id"]
        finish(c, path)
        report = c.get(path + "/report").json()
        risk = report["risk_engine_results"]
        assert risk["status"] == "success"
        assert risk["evidence"]["analysis"]["status"] == "success"
        assert risk["evidence"]["completeness"]["lockfile"] is True
        assert risk["evidence"]["completeness"]["dependencies_resolved"] is True