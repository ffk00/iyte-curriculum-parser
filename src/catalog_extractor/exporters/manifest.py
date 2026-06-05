from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from catalog_extractor.models import CatalogReport


SCHEMA_VERSION = "1.0"


def current_generated_at() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def write_catalog_manifest(
    output_dir: Path,
    report: CatalogReport,
    university_code: str,
    enabled_departments: list[str],
    generated_at: str,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    errors = sum(1 for issue in report.issues if issue.severity == "ERROR")
    warnings = len(report.issues) - errors
    manifest = {
        "university_code": university_code,
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at,
        "tool_commit": _tool_commit(),
        "enabled_departments": enabled_departments,
        "source_families": sorted(report.source_family_counts),
        "outputs": {
            "courses": _manifest_path(output_dir / "iyte_courses.csv"),
            "curriculum_items": _manifest_path(output_dir / "iyte_curriculum_items.csv"),
            "sources": _manifest_path(output_dir / "iyte_course_sources.csv"),
            "report": _manifest_path(output_dir / "catalog_report.md"),
            "by_department": _manifest_path(output_dir / "by_department"),
        },
        "processed_source_urls": report.processed_source_urls,
        "summary": {
            "courses": report.courses_exported,
            "curriculum_items": report.curriculum_items_exported,
            "sources": report.sources_seen,
            "warnings": warnings,
            "errors": errors,
        },
        "validation_status": _validation_status(errors, warnings),
    }
    (output_dir / "catalog_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _validation_status(errors: int, warnings: int) -> str:
    if errors:
        return "FAILED"
    if warnings:
        return "PASSED_WITH_WARNINGS"
    return "PASSED"


def _manifest_path(path: Path) -> str:
    return path.as_posix()


def _tool_commit() -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""
