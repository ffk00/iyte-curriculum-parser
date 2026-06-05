from __future__ import annotations

from collections import Counter
from pathlib import Path

from catalog_extractor.models import CatalogReport, CourseRecord, CurriculumItemRecord, SourceRecord, ValidationIssue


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
        "## By Department",
        "",
        *_summary_table_lines(report.department_summaries),
        "",
        "## By Source Family",
        "",
        *_dict_lines(report.source_family_counts),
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
        "- Credit source types:",
        *_dict_lines(report.credit_source_counts),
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
        "- Issues by source family:",
        *_nested_count_lines(report.issue_counts_by_source_family),
        "- Issues by department:",
        *_nested_count_lines(report.issue_counts_by_department),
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
    for issue in sorted(issues, key=lambda item: (item.row_key, item.code, item.message)):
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


def _summary_table_lines(values: dict[str, dict[str, int]]) -> list[str]:
    if not values:
        return ["No departments processed."]
    lines = ["| Department | Courses | Curriculum Items | Slots | Sources | Warnings | Errors |", "|---|---:|---:|---:|---:|---:|---:|"]
    for department_code, summary in values.items():
        lines.append(
            "| "
            f"{department_code} | {summary.get('courses', 0)} | {summary.get('curriculum_items', 0)} | "
            f"{summary.get('curriculum_slots', 0)} | {summary.get('sources', 0)} | "
            f"{summary.get('warnings', 0)} | {summary.get('errors', 0)} |"
        )
    return lines


def _nested_count_lines(values: dict[str, dict[str, int]]) -> list[str]:
    if not values:
        return ["  - none: warnings=0, errors=0"]
    return [
        f"  - {key}: warnings={counts.get('warnings', 0)}, errors={counts.get('errors', 0)}"
        for key, counts in values.items()
    ]


def _processed_source_lines(source_urls: list[str]) -> list[str]:
    if not source_urls:
        return ["- None"]
    return [f"- {url}" for url in source_urls]


def _issue_count(issues: list[ValidationIssue], code: str) -> int:
    return sum(1 for issue in issues if issue.code == code)


def write_department_report(
    output_dir: Path,
    department_code: str,
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
    sources: list[SourceRecord],
    issues: list[ValidationIssue],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    credit_source_counts = Counter(course.credit_source_type or "UNKNOWN" for course in courses)
    source_urls = [source.url for source in sources if source.enabled == "true" and source.cache_path]
    errors = sum(1 for issue in issues if issue.severity == "ERROR")
    warnings = len(issues) - errors
    lines = [
        f"# {department_code} Catalog Review Report",
        "",
        "## Summary",
        "",
        f"- Courses: {len(courses)}",
        f"- Curriculum items: {len(curriculum_items)}",
        f"- Curriculum slots: {sum(1 for item in curriculum_items if item.item_type != 'COURSE')}",
        f"- Warnings: {warnings}",
        f"- Errors: {errors}",
        "",
        "## Credit Source Types",
        "",
        *_dict_lines(dict(sorted(credit_source_counts.items()))),
        "",
        "## Processed Sources",
        "",
        *_processed_source_lines(source_urls),
        "",
    ]
    lines.extend(_issue_section(issues))
    (output_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
