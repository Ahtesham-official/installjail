import hashlib
import io
import stat
import tarfile
import zipfile

import pytest
from conftest import API, DATA, upload


def archive(name="package.json", mode=stat.S_IFREG):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        m = zipfile.ZipInfo(name)
        m.external_attr = mode << 16
        z.writestr(m, DATA)
    return b.getvalue()


def tar(link=False):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        m = tarfile.TarInfo("package/package.json")
        if link:
            m.type = tarfile.SYMTYPE
        m.size = len(DATA)
        t.addfile(m, io.BytesIO(DATA))
    return b.getvalue()


@pytest.mark.parametrize(
    "name,data",
    [
        ("x.zip", archive()),
        ("x.tar.gz", tar()),
        ("x.tgz", tar()),
        ("x.whl", archive("x.dist-info/WHEEL")),
        ("package.json", DATA),
    ],
)
def test_store(client, name, data):
    r = upload(client, name, data)
    assert r.status_code == 201
    p = r.json()
    assert p["sha256"] == hashlib.sha256(data).hexdigest()
    assert client.get(API + "/packages/" + p["package_id"]).json() == p
    dup = upload(client, name, data)
    assert dup.status_code == 200 and dup.json() == p
    assert client.get(API + "/packages").json()["total"] == 1


@pytest.mark.parametrize(
    "name,data,code",
    [
        ("a.exe", DATA, 415),
        ("a.zip", DATA, 400),
        ("a.zip", archive("../escape"), 400),
        ("a.zip", archive("C:/test"), 400),
        ("a.zip", archive("sym", stat.S_IFLNK), 400),
        ("a.tgz", tar(True), 400),
        ("package.json", b"[]", 400),
        ("a.zip", b"x" * 1048577, 413),
    ],
)
def test_reject(client, config, name, data, code):
    r = upload(client, name, data)
    assert r.status_code == code and r.json()["error"]["request_id"]
    assert not list(config.upload_dir.iterdir())
