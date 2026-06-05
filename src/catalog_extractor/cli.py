from __future__ import annotations

import argparse
from pathlib import Path

from catalog_extractor.pipeline import run_pipeline
from catalog_extractor.validators import validate_csv_round_trip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="catalog-extractor")
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Fetch, extract, validate, and export catalog files.")
    run_parser.add_argument("--config", type=Path, default=Path("config/iyte.sources.yml"))
    run_parser.add_argument("--output-dir", type=Path, default=Path("output"))
    run_parser.add_argument("--cache-dir", type=Path, default=Path(".cache/sources"))
    run_parser.add_argument("--override-dir", type=Path, default=Path("data/manual_overrides"))
    run_parser.add_argument("--department", default="")
    run_parser.add_argument("--offline", action="store_true")
    run_parser.add_argument("--emit-sql", action="store_true")

    csv_parser = subparsers.add_parser("validate-csv", help="Validate generated CSV files against export schemas.")
    csv_parser.add_argument("--output-dir", type=Path, default=Path("output"))

    args = parser.parse_args(argv)
    if args.command == "validate-csv":
        issues = validate_csv_round_trip(args.output_dir)
        if issues:
            for issue in issues:
                print(f"{issue.severity} {issue.code}: {issue.message}")
        else:
            print("CSV round-trip validation passed.")
        return 1 if any(issue.severity == "ERROR" for issue in issues) else 0

    if args.command != "run":
        parser.print_help()
        return 2

    report = run_pipeline(
        config_path=args.config,
        output_dir=args.output_dir,
        cache_dir=args.cache_dir,
        override_dir=args.override_dir,
        department_filter=args.department,
        offline=args.offline,
        emit_sql=args.emit_sql,
    )
    print(
        "Exported "
        f"{report.courses_exported} courses and "
        f"{report.curriculum_items_exported} curriculum items "
        f"with {len(report.issues)} validation issues."
    )
    return 1 if any(issue.severity == "ERROR" for issue in report.issues) else 0


if __name__ == "__main__":
    raise SystemExit(main())
