import unittest

import risk_engine.tests._path  # noqa: F401
from risk_engine.scoring.risk_calculator import (
    RiskScoringConfig,
    calculate_risk_score,
    risk_level_for_score,
)


class TestRiskCalculator(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(risk_level_for_score(0), "low")
        self.assertEqual(risk_level_for_score(20), "low")
        self.assertEqual(risk_level_for_score(21), "moderate")
        self.assertEqual(risk_level_for_score(40), "moderate")
        self.assertEqual(risk_level_for_score(41), "medium")
        self.assertEqual(risk_level_for_score(60), "medium")
        self.assertEqual(risk_level_for_score(61), "high")
        self.assertEqual(risk_level_for_score(80), "high")
        self.assertEqual(risk_level_for_score(81), "critical")

    def test_clean_zero(self):
        result = calculate_risk_score([], [], [])
        self.assertEqual(result["score"], 0)
        self.assertEqual(result["level"], "low")

    def test_critical_floor(self):
        findings = [{"rule_id": "X", "severity": "CRITICAL", "category": "code_execution", "priority": 1}]
        result = calculate_risk_score([], findings, [])
        self.assertGreaterEqual(result["score"], 85)
        self.assertEqual(result["level"], "critical")

    def test_dedupe(self):
        vulns = [
            {"id": "CVE-1", "severity": "HIGH", "affected_packages": []},
            {"id": "CVE-1", "severity": "HIGH", "affected_packages": []},
        ]
        result = calculate_risk_score(vulns, [], [])
        self.assertEqual(result["deduped"]["vulnerability_duplicates_removed"], 1)

    def test_caps(self):
        vulns = [
            {"id": f"CVE-{i}", "severity": "LOW", "affected_packages": []} for i in range(100)
        ]
        result = calculate_risk_score(vulns, [], [])
        self.assertLessEqual(result["category_totals"]["vulnerabilities"], 60)

    def test_scan_error_penalty(self):
        result = calculate_risk_score([], [], [], scan_status="error")
        self.assertEqual(result["category_totals"]["scan_unverified"], 25)

    def test_config_override(self):
        config = RiskScoringConfig(vulnerability_cap=5)
        vulns = [{"id": "CVE-1", "severity": "HIGH", "affected_packages": []}]
        result = calculate_risk_score(vulns, [], [], config=config)
        self.assertLessEqual(result["category_totals"]["vulnerabilities"], 5)


if __name__ == "__main__":
    unittest.main()