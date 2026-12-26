import unittest

import risk_engine.tests._path  # noqa: F401
from risk_engine.static_analysis.dependency_checker import OsvDependencyChecker, ScanSkip
from risk_engine.static_analysis.package_analyzer import Dependency


class FakeHttp:
    def __init__(self, query_response, detail_responses, fail_query=False, fail_detail=False):
        self.query_response = query_response
        self.detail_responses = detail_responses
        self.fail_query = fail_query
        self.fail_detail = fail_detail
        self.posts = 0
        self.gets = 0

    def post_json(self, url, payload, timeout):
        self.posts += 1
        if self.fail_query:
            raise RuntimeError("network down")
        return self.query_response

    def get_json(self, url, timeout):
        self.gets += 1
        if self.fail_detail:
            raise RuntimeError("detail down")
        # url contains vuln id at end
        vuln_id = url.rstrip("/").split("/")[-1]
        return self.detail_responses.get(vuln_id, {})


class TestDependencyChecker(unittest.TestCase):
    def _deps(self):
        return [
            Dependency(
                name="foo",
                spec="1.2.3",
                resolved_version="1.2.3",
                registry=True,
                version_status="locked",
            ),
            Dependency(
                name="bar",
                spec="^1.0.0",
                resolved_version=None,
                registry=True,
                version_status="range",
            ),
        ]

    def test_vulnerable_dependency(self):
        query = {"results": [{"vulns": [{"id": "GHSA-1234"}]}]}
        details = {
            "GHSA-1234": {
                "id": "GHSA-1234",
                "summary": "bad",
                "severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}],
                "references": [{"type": "ADVISORY", "url": "https://github.com/advisories/GHSA-1234"}],
                "affected": [],
            }
        }
        http = FakeHttp(query, details)
        checker = OsvDependencyChecker(http_client=http, retries=0, timeout=5)
        scan = checker.scan(self._deps(), include_dev=True)
        self.assertEqual(scan.status, "partial")
        self.assertEqual(len(scan.vulnerabilities), 1)
        vuln = scan.vulnerabilities[0]
        self.assertEqual(vuln["id"], "GHSA-1234")
        self.assertEqual(vuln["severity"], "CRITICAL")
        self.assertAlmostEqual(vuln["cvss_score"], 9.8)
        self.assertEqual(vuln["reference_url"], "https://github.com/advisories/GHSA-1234")

    def test_osv_failure(self):
        http = FakeHttp(None, {}, fail_query=True)
        checker = OsvDependencyChecker(http_client=http, retries=0, timeout=5)
        scan = checker.scan(self._deps(), include_dev=True)
        self.assertEqual(scan.status, "error")
        self.assertEqual(scan.vulnerabilities, ())
        self.assertTrue(scan.errors)

    def test_detail_failure_stub(self):
        query = {"results": [{"vulns": [{"id": "GHSA-9999"}]}]}
        http = FakeHttp(query, {}, fail_detail=True)
        checker = OsvDependencyChecker(http_client=http, retries=0, timeout=5)
        scan = checker.scan(self._deps(), include_dev=True)
        self.assertEqual(scan.status, "partial")
        self.assertEqual(scan.vulnerabilities[0]["details_available"], False)
        self.assertEqual(scan.vulnerabilities[0]["severity"], "UNKNOWN")

    def test_skipped_unpinned(self):
        deps = [
            Dependency(name="x", spec="^1.0.0", resolved_version=None, registry=True, version_status="range")
        ]
        http = FakeHttp({"results": []}, {})
        checker = OsvDependencyChecker(http_client=http, retries=0, timeout=5)
        scan = checker.scan(deps, include_dev=True)
        self.assertEqual(scan.status, "partial")
        self.assertEqual(len(scan.skipped), 1)
        self.assertEqual(scan.skipped[0].reason, "no_resolved_version")

    def test_pagination_follows_next_page_token(self):
        calls = {"page": 0}

        class PagedHttp:
            def post_json(self, url, payload, timeout):
                calls["page"] += 1
                if calls["page"] == 1:
                    return {"results": [{"vulns": [{"id": "GHSA-1"}]}], "next_page_token": "tok-2"}
                return {"results": [{"vulns": [{"id": "GHSA-2"}]}]}

            def get_json(self, url, timeout):
                vuln_id = url.rstrip("/").split("/")[-1]
                return {"id": vuln_id, "summary": vuln_id, "affected": []}

        checker = OsvDependencyChecker(http_client=PagedHttp(), retries=0, timeout=5)
        scan = checker.scan(
            [
                Dependency(
                    name="foo",
                    spec="1.0.0",
                    resolved_version="1.0.0",
                    registry=True,
                    version_status="locked",
                )
            ],
            include_dev=True,
        )
        self.assertEqual(scan.status, "ok")
        self.assertEqual({vulnerability["id"] for vulnerability in scan.vulnerabilities}, {"GHSA-1", "GHSA-2"})
        self.assertEqual(calls["page"], 2)

    def test_pagination_repeated_token_marks_partial(self):
        class PagedHttp:
            def post_json(self, url, payload, timeout):
                return {"results": [{"vulns": [{"id": "GHSA-1"}]}], "next_page_token": "same"}

            def get_json(self, url, timeout):
                return {"id": "GHSA-1", "summary": "x", "affected": []}

        checker = OsvDependencyChecker(http_client=PagedHttp(), retries=0, timeout=5)
        scan = checker.scan(
            [
                Dependency(
                    name="foo",
                    spec="1.0.0",
                    resolved_version="1.0.0",
                    registry=True,
                    version_status="locked",
                )
            ],
            include_dev=True,
        )
        self.assertEqual(scan.status, "partial")
        self.assertTrue(any("pagination" in error.lower() for error in scan.errors))


if __name__ == "__main__":
    unittest.main()