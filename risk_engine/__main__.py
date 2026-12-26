"""Command-line interface for the InstallJail risk engine."""

from __future__ import annotations

import argparse
from pathlib import Path

from . import analyze_package
from .reports.report_generator import report_to_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze a package with the InstallJail risk engine.")
    parser.add_argument("package_path", help="Path to a package directory or package.json")
    parser.add_argument("--json-out", help="Write the full JSON report to this file")
    parser.add_argument("--timeout", type=float, default=10.0, help="OSV request timeout in seconds")
    parser.add_argument("--retries", type=int, default=2, help="OSV retry count")
    parser.add_argument("--no-dev", action="store_true", help="Exclude development dependencies from OSV scanning")
    parser.add_argument("--no-osv", action="store_true", help="Do not invoke OSV; mark the scan as skipped")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print the report to stdout")
    args = parser.parse_args(argv)

    report = analyze_package(
        args.package_path,
        include_dev_dependencies=not args.no_dev,
        osv_enabled=not args.no_osv,
        osv_timeout_seconds=args.timeout,
        osv_retries=args.retries,
    )

    text = report_to_json(report, indent=2 if args.pretty else None)
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8")
        print(f"Wrote report to {args.json_out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())