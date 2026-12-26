import json
import tempfile
import unittest
from pathlib import Path

import risk_engine.tests._path  # noqa: F401
from risk_engine import analyze_package
from risk_engine.static_analysis.package_analyzer import analyze_package_path, analyze_package_json


class TestPackageAnalyzer(unittest.TestCase):
    def test_missing_package_json(self):
        with tempfile.TemporaryDirectory() as d:
            result = analyze_package_path(d)
            self.assertFalse(result.present)
            self.assertEqual(result.status, "failed")

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "package.json").write_text("{ bad", encoding="utf-8")
            result = analyze_package_path(d)
            self.assertFalse(result.valid_json)
            self.assertEqual(result.status, "failed")

    def test_empty_dependencies(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "package.json").write_text(
                json.dumps({"name": "empty", "version": "1.0.0"}), encoding="utf-8"
            )
            result = analyze_package_path(d)
            self.assertEqual(result.status, "success")
            self.assertEqual(result.dependencies, ())

    def test_normal_package_with_lockfile(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "package.json").write_text(
                json.dumps(
                    {
                        "name": "app",
                        "version": "1.0.0",
                        "dependencies": {"foo": "^1.0.0"},
                        "devDependencies": {"bar": "2.0.0"},
                    }
                ),
                encoding="utf-8",
            )
            (Path(d) / "package-lock.json").write_text(
                json.dumps(
                    {
                        "name": "app",
                        "version": "1.0.0",
                        "lockfileVersion": 3,
                        "packages": {
                            "": {},
                            "node_modules/foo": {"version": "1.2.3"},
                            "node_modules/bar": {"version": "2.0.0", "dev": True},
                            "node_modules/foo/node_modules/baz": {"version": "0.1.0"},
                        },
                    }
                ),
                encoding="utf-8",
            )
            result = analyze_package_path(d)
            self.assertEqual(result.name, "app")
            self.assertEqual(result.version, "1.0.0")
            self.assertEqual(result.lockfile_version, 3)
            names = {dep.name for dep in result.dependencies}
            self.assertIn("foo", names)
            self.assertIn("baz", names)
            foo = next(dep for dep in result.dependencies if dep.name == "foo")
            self.assertEqual(foo.resolved_version, "1.2.3")
            self.assertEqual(foo.version_status, "locked")

    def test_malformed_lockfile(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "package.json").write_text(
                json.dumps({"name": "app", "version": "1.0.0", "dependencies": {"foo": "^1.0.0"}}),
                encoding="utf-8",
            )
            (Path(d) / "package-lock.json").write_text("{ bad", encoding="utf-8")
            result = analyze_package_path(d)
            self.assertFalse(result.lockfile_valid)
            self.assertTrue(result.warnings)
            self.assertEqual(result.status, "partial")

    def test_alias_and_non_registry(self):
        text = json.dumps(
            {
                "name": "app",
                "version": "1.0.0",
                "dependencies": {
                    "alias": "npm:real-pkg@1.2.3",
                    "gitdep": "git+https://example.com/repo.git",
                },
            }
        )
        result = analyze_package_json(text)
        names = {dep.name for dep in result.dependencies}
        self.assertIn("real-pkg", names)
        gitdep = next(dep for dep in result.dependencies if dep.name == "gitdep")
        self.assertFalse(gitdep.registry)

    def test_analyze_package_path_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "package.json"
            path.write_text(json.dumps({"name": "x", "version": "1.0.0"}), encoding="utf-8")
            result = analyze_package_path(path)
            self.assertEqual(result.name, "x")


if __name__ == "__main__":
    unittest.main()