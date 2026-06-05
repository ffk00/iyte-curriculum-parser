from __future__ import annotations

from collections import Counter
from pathlib import Path

from catalog_extractor.models import CatalogReport, ValidationIssue


def write_catalog_report(output_dir: Path, report: CatalogReport) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "# IYTE Catalog Extraction Report",
        "",
        "## Summary",
        "",
        f"- Sources processed: {report.sources_seen}",
        f"- Course rows seen before merge: {report.courses_seen}",
        f"- Courses exported: {report.courses_exported}",
        f"- Core courses exported: {report.core_courses_exported}",
        f"- Service courses exported: {report.service_courses_exported}",
        f"- Elective pool courses exported: {report.elective_pool_courses_exported}",
        f"- Curriculum items exported: {report.curriculum_items_exported}",
        f"- Curriculum slots exported: {report.curriculum_slots_exported}",
        f"- Validation issues: {len(report.issues)}",
        "",
        "## Enrichment",
        "",
        f"- Elective courses missing credits/ECTS after inference: {report.elective_courses_missing_credit_ects}",
        f"- Elective courses with curriculum-slot inferred credits/ECTS: {report.elective_courses_with_slot_inferred_credit}",
        (
            f"- {report.elective_courses_with_slot_inferred_credit} elective courses still lack direct course-level "
            "credit metadata/hours; enrichment requires UBYS, a richer course detail source, or manual overrides."
        ),
        "- Elective groups:",
        *_dict_lines(report.elective_group_counts),
        f"- Course detail pages checked: {report.detail_pages_processed}",
        f"- Course detail pages with credit/ECTS/hour metadata: {report.detail_pages_with_credit_metadata}",
        f"- Manually overridden rows: {report.manually_overridden_rows}",
        "",
        "## Consistency",
        "",
        f"- Course duplicate conflicts: {_issue_count(report.issues, 'COURSE_CONFLICT')}",
        f"- Course master/curriculum mismatches: {_issue_count(report.issues, 'CURRICULUM_COURSE_MASTER_MISMATCH')}",
        "",
        "## Provenance",
        "",
        "- Source URL remains the page where the row was extracted.",
        "- Detail URL is populated only when a course detail link is discovered; it does not imply the detail page was parsed.",
        "- Output rows by source type:",
        *_source_type_lines(report.row_source_types),
        "",
        "Processed source URLs:",
        *_processed_source_lines(report.processed_source_urls),
        "",
    ]
    lines.extend(_issue_section(report.issues))
    (output_dir / "catalog_report.md").write_text("\n".join(lines), encoding="utf-8")


def _issue_section(issues: list[ValidationIssue]) -> list[str]:
    if not issues:
        return ["## Validation", "", "No validation issues found.", ""]
    counts = Counter(issue.severity for issue in issues)
    lines = [
        "## Validation",
        "",
        f"- Errors: {counts.get('ERROR', 0)}",
        f"- High severity warnings: {counts.get('HIGH', 0)}",
        f"- Warnings: {counts.get('WARN', 0)}",
        "",
        "## Issues",
        "",
    ]
    for issue in issues:
        suffix = f" ({issue.row_key})" if issue.row_key else ""
        source = f" Source: {issue.source_url}" if issue.source_url else ""
        lines.append(f"- **{issue.severity} {issue.code}**{suffix}: {issue.message}{source}")
    lines.append("")
    return lines


def _source_type_lines(row_source_types: dict[str, int]) -> list[str]:
    if not row_source_types:
        return ["  - none: 0"]
    return [f"  - {source_type}: {count}" for source_type, count in row_source_types.items()]


def _dict_lines(values: dict[str, int]) -> list[str]:
    if not values:
        return ["  - none: 0"]
    return [f"  - {key}: {value}" for key, value in values.items()]


def _processed_source_lines(source_urls: list[str]) -> list[str]:
    if not source_urls:
        return ["- None"]
    return [f"- {url}" for url in source_urls]


def _issue_count(issues: list[ValidationIssue], code: str) -> int:
    return sum(1 for issue in issues if issue.code == code)
