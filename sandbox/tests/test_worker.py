"""Unit tests for NpmFetcher safe tarball extraction and SandboxWorker."""

import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from sandbox.backend_client import BackendClient
from sandbox.worker.npm_fetcher import safe_extract_tarball, validate_package_name
from sandbox.worker.queue_worker import SandboxWorker


def _make_tgz(files: dict[str, bytes], *, symlink: tuple[str, str] | None = None) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, content in files.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(content)
            tf.addfile(info, io.BytesIO(content))
        if symlink is not None:
            link_name, target = symlink
            sinfo = tarfile.TarInfo(name=link_name)
            sinfo.type = tarfile.SYMTYPE
            sinfo.linkname = target
            tf.addfile(sinfo)
    return buf.getvalue()


class TestWorkerAndFetcher(unittest.TestCase):
    def test_validate_package_name_rejects_injection(self) -> None:
        self.assertEqual(validate_package_name("lodash"), "lodash")
        self.assertEqual(validate_package_name("@scope/pkg-name"), "@scope/pkg-name")
        with self.assertRaises(ValueError):
            validate_package_name("../../etc/passwd")
        with self.assertRaises(ValueError):
            validate_package_name("pkg; rm -rf /")

    def test_safe_extract_tarball_blocks_traversal_and_symlinks(self) -> None:
        evil_traversal = _make_tgz({"package/../../evil.txt": b"pwned"})
        with tempfile.TemporaryDirectory() as tmp_dir:
            with self.assertRaises(ValueError):
                safe_extract_tarball(evil_traversal, Path(tmp_dir))

        evil_symlink = _make_tgz({}, symlink=("package/link", "/etc/passwd"))
        with tempfile.TemporaryDirectory() as tmp_dir:
            with self.assertRaises(ValueError):
                safe_extract_tarball(evil_symlink, Path(tmp_dir))

        good_tgz = _make_tgz({"package/package.json": b'{"name":"demo","version":"1.0.0"}'})
        with tempfile.TemporaryDirectory() as tmp_dir:
            out = safe_extract_tarball(good_tgz, Path(tmp_dir))
            self.assertTrue((out / "package.json").exists())

    def test_worker_processes_package_name_job(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            pkg_dir = Path(tmp_dir) / "extracted"
            pkg_dir.mkdir()
            (pkg_dir / "package.json").write_text('{"name":"demo","version":"1.2.3"}', encoding="utf-8")

            fake_fetcher = MagicMock()
            fake_fetcher.download_and_extract.return_value = (
                pkg_dir,
                {"name": "demo", "version": "1.2.3"},
            )
            fake_executor = MagicMock()
            fake_executor.execute_package.return_value = {"job_id": "job-1", "cleanup_ok": True}

            worker = SandboxWorker(
                backend_client=BackendClient("http://127.0.0.1:8000"),
                executor=fake_executor,
                fetcher=fake_fetcher,
            )
            report = worker.process_job({"job_id": "job-1", "package_name": "demo", "version": "1.2.3"})

            self.assertEqual(report["job_id"], "job-1")
            self.assertEqual(report["package_name"], "demo")
            self.assertEqual(report["package_version"], "1.2.3")
            fake_executor.execute_package.assert_called_once()


if __name__ == "__main__":
    unittest.main()
