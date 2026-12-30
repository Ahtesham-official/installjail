"""One-command end-to-end smoke test for the InstallJail sandbox."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sandbox.executor.execute_package import PackageExecutor
from sandbox.executor.launch import SandboxConfig, SandboxLauncher


def main() -> int:
    parser = argparse.ArgumentParser(description="Run InstallJail sandbox smoke test.")
    parser.add_argument(
        "--runtime",
        default=None,
        help="Optional Docker runtime (e.g. 'runsc' for gVisor).",
    )
    args = parser.parse_args()

    pkg_dir = Path(__file__).resolve().parent / "examples" / "smoke_test_pkg"
    launcher = SandboxLauncher(SandboxConfig(runtime=args.runtime))
    executor = PackageExecutor(launcher=launcher)
    report = executor.execute_package(pkg_dir)

    print("Job ID:", report["job_id"])
    print("Exit code:", report["exit_code"])
    print("Cleanup OK:", report["cleanup_ok"])
    if report.get("error"):
        print("Error:", report["error"])
    print("Summary:", json.dumps(report["summary"], indent=2))
    print("Suspicious patterns:", json.dumps(report["suspicious_patterns"], indent=2))
    print(f"Full JSON log: sandbox/logs/{report['job_id']}.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
