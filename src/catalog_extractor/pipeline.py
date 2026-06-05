from __future__ import annotations

import shutil
from dataclasses import asdict
from pathlib import Path

from catalog_extractor.config import load_source_registry
from catalog_extractor.enrichers import apply_ceng_slot_credit_inference
from catalog_extractor.exporters import export_csv_files, export_department_review_files, export_seed_sql
from catalog_extractor.exporters.manifest import current_generated_at, write_catalog_manifest
from catalog_extractor.extractors import CengCourseDetailExtractor, IYTEHtmlTableExtractor, MEHtmlExtractor
from catalog_extractor.extractors.base import ExtractContext
from catalog_extractor.fetch import SourceCache
from catalog_extractor.models import (
    CatalogReport,
    CourseRecord,
    CurriculumItemRecord,
    SourceRecord,
)
from catalog_extractor.overrides import apply_manual_overrides
from catalog_extractor.report import write_catalog_report, write_department_report
from catalog_extractor.validators import validate_catalog, validate_csv_round_trip


PARSER_REGISTRY = {
    "ceng_course_detail": CengCourseDetailExtractor(),
    "linked_curriculum_table": IYTEHtmlTableExtractor(),
    "generic_html_table": IYTEHtmlTableExtractor(),
    "me_html_curriculum": MEHtmlExtractor(),
}

ENRICHER_REGISTRY = {
    "ceng_slot_credit_inference": apply_ceng_slot_credit_inference,
}


def run_pipeline(
    config_path: Path,
    output_dir: Path,
    cache_dir: Path,
    override_dir: Path,
    department_filter: str = "",
    offline: bool = False,
    emit_sql: bool = False,
) -> CatalogReport:
    registry = load_source_registry(config_path)
    cache = SourceCache(cache_dir)
    courses: list[CourseRecord] = []
    curriculum_items: list[CurriculumItemRecord] = []
    source_records: list[SourceRecord] = []
    courses_by_department: dict[str, list[CourseRecord]] = {}
    curriculum_by_department: dict[str, list[CurriculumItemRecord]] = {}
    sources_by_department: dict[str, list[SourceRecord]] = {}

    for department in registry.departments:
        if department_filter and department.code != department_filter.upper():
            continue
        has_enabled_source = any(source.enabled for source in department.sources)
        if has_enabled_source:
            courses_by_department.setdefault(department.code, [])
            curriculum_by_department.setdefault(department.code, [])
            sources_by_department.setdefault(department.code, [])
        for source in sorted(department.sources, key=lambda item: item.priority):
            source_record = SourceRecord(
                university_code=registry.university,
                department_code=department.code,
                source_type=source.type,
                source_family=source.source_family,
                academic_year=source.academic_year,
                curriculum_version=source.curriculum_version,
                url=source.url,
                parser=source.parser,
                priority=str(source.priority),
                enabled=str(source.enabled).lower(),
                notes=source.notes,
            )
            source_records.append(source_record)
            if has_enabled_source:
                sources_by_department[department.code].append(source_record)
            if not source.enabled:
                continue
            extractor = PARSER_REGISTRY.get(source.parser)
            if extractor is None:
                continue
            fetch_result = cache.fetch(source.url, offline=offline)
            source_record.cache_path = str(fetch_result.cache_path)
            context = ExtractContext(
                university_code=registry.university,
                catalog_year=registry.catalog_year,
                department=department,
                source=source,
            )
            extracted = extractor.extract(fetch_result.html, context)
            courses.extend(extracted.courses)
            curriculum_items.extend(extracted.curriculum_items)
            courses_by_department[department.code].extend(extracted.courses)
            curriculum_by_department[department.code].extend(extracted.curriculum_items)

    override_stats = apply_manual_overrides(override_dir, courses, curriculum_items)
    merged_courses = merge_courses(courses)
    apply_configured_enrichers(registry, department_filter, merged_courses, curriculum_items)
    department_courses: dict[str, list[CourseRecord]] = {}
    for department_code, department_courses_raw in courses_by_department.items():
        department_merged_courses = merge_courses(department_courses_raw)
        apply_configured_enrichers(registry, department_code, department_merged_courses, curriculum_by_department[department_code])
        department_courses[department_code] = department_merged_courses

    export_csv_files(output_dir, merged_courses, curriculum_items, source_records)
    by_department_root = output_dir / "by_department"
    if by_department_root.exists():
        shutil.rmtree(by_department_root, ignore_errors=True)
    for department_code, department_merged_courses in department_courses.items():
        department_output_dir = by_department_root / department_code
        export_department_review_files(
            department_output_dir,
            department_merged_courses,
            curriculum_by_department[department_code],
        )
    if emit_sql:
        export_seed_sql(output_dir, merged_courses, curriculum_items)
    issues = validate_catalog(merged_courses, curriculum_items, conflict_courses=courses)
    issues.extend(validate_csv_round_trip(output_dir))

    generated_at = current_generated_at()
    enabled_departments = [
        department.code
        for department in registry.departments
        if (not department_filter or department.code == department_filter.upper())
        and any(source.enabled for source in department.sources)
    ]
    source_url_departments = {
        source.url: source.department_code for source in source_records if source.enabled == "true"
    }
    source_url_families = {
        source.url: source.source_family for source in source_records if source.enabled == "true"
    }
    issue_counts_by_department = _issue_counts_by_group(issues, source_url_departments)
    department_summaries = _department_summaries(department_courses, curriculum_by_department, sources_by_department)
    for department_code, counts in issue_counts_by_department.items():
        if department_code in department_summaries:
            department_summaries[department_code]["warnings"] = counts.get("warnings", 0)
            department_summaries[department_code]["errors"] = counts.get("errors", 0)

    report = CatalogReport(
        courses_seen=len(courses),
        courses_exported=len(merged_courses),
        curriculum_items_exported=len(curriculum_items),
        sources_seen=sum(1 for source in source_records if source.enabled == "true"),
        core_courses_exported=sum(1 for course in merged_courses if course.course_type == "CORE"),
        service_courses_exported=sum(1 for course in merged_courses if course.course_type == "SERVICE"),
        elective_pool_courses_exported=sum(1 for course in merged_courses if course.course_type == "ELECTIVE"),
        curriculum_slots_exported=sum(1 for item in curriculum_items if item.item_type != "COURSE"),
        elective_courses_missing_credit_ects=sum(
            1 for course in merged_courses if course.course_type == "ELECTIVE" and (not course.credits or not course.ects)
        ),
        elective_courses_with_slot_inferred_credit=sum(
            1 for course in merged_courses if course.credit_source_type == "CURRICULUM_SLOT_INFERRED"
        ),
        manually_overridden_rows=override_stats.total_rows,
        row_source_types=_row_source_types(merged_courses, curriculum_items),
        elective_group_counts=_elective_group_counts(merged_courses),
        department_summaries=department_summaries,
        source_family_counts=_source_family_counts(source_records),
        credit_source_counts=_credit_source_counts(merged_courses),
        issue_counts_by_department=issue_counts_by_department,
        issue_counts_by_source_family=_issue_counts_by_group(issues, source_url_families),
        source_url_departments=source_url_departments,
        source_url_families=source_url_families,
        processed_source_urls=[source.url for source in source_records if source.enabled == "true" and source.cache_path],
        detail_pages_processed=sum(
            1 for source in source_records if source.enabled == "true" and source.source_type == "course_detail" and source.cache_path
        ),
        detail_pages_with_credit_metadata=sum(
            1
            for course in courses
            if course.extracted_from_source_type == "course_detail" and (course.credits or course.ects or course.hours)
        ),
        issues=issues,
    )
    write_catalog_report(output_dir, report)
    for department_code, department_merged_courses in department_courses.items():
        write_department_report(
            output_dir / "by_department" / department_code,
            department_code,
            department_merged_courses,
            curriculum_by_department[department_code],
            sources_by_department[department_code],
            _issues_for_department(issues, department_code, source_url_departments),
        )
    write_catalog_manifest(output_dir, report, registry.university, enabled_departments, generated_at)
    return report


def merge_courses(courses: list[CourseRecord]) -> list[CourseRecord]:
    merged: dict[str, CourseRecord] = {}
    for course in courses:
        if not course.course_code:
            continue
        existing = merged.get(course.course_code)
        if existing is None:
            merged[course.course_code] = course
            continue
        _fill_blanks(existing, course)
        if _confidence_rank(course.confidence) > _confidence_rank(existing.confidence):
            preserved = asdict(existing)
            replacement = asdict(course)
            replacement.update({key: value for key, value in preserved.items() if value and not replacement.get(key)})
            merged[course.course_code] = CourseRecord(**replacement)
    return sorted(merged.values(), key=lambda item: item.course_code)


def _fill_blanks(existing: CourseRecord, candidate: CourseRecord) -> None:
    for key, value in asdict(candidate).items():
        if value and not getattr(existing, key):
            setattr(existing, key, value)


def _confidence_rank(value: str) -> int:
    return {"LOW": 1, "MEDIUM": 2, "HIGH": 3}.get(value, 0)


def apply_configured_enrichers(
    registry,
    department_filter: str,
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
) -> None:
    for department in registry.departments:
        if department_filter and department.code != department_filter.upper():
            continue
        for enricher_name in department.enrichers:
            enricher = ENRICHER_REGISTRY.get(enricher_name)
            if enricher is not None:
                enricher(courses, curriculum_items)


def _row_source_types(
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in [*courses, *curriculum_items]:
        source_type = row.extracted_from_source_type or "unknown"
        counts[source_type] = counts.get(source_type, 0) + 1
    return dict(sorted(counts.items()))


def _elective_group_counts(courses: list[CourseRecord]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for course in courses:
        if course.course_type != "ELECTIVE":
            continue
        group = course.elective_group or "UNKNOWN"
        counts[group] = counts.get(group, 0) + 1
    return dict(sorted(counts.items()))


def _department_summaries(
    courses_by_department: dict[str, list[CourseRecord]],
    curriculum_by_department: dict[str, list[CurriculumItemRecord]],
    sources_by_department: dict[str, list[SourceRecord]],
) -> dict[str, dict[str, int]]:
    summaries: dict[str, dict[str, int]] = {}
    for department_code, courses in courses_by_department.items():
        curriculum_items = curriculum_by_department.get(department_code, [])
        sources = sources_by_department.get(department_code, [])
        summaries[department_code] = {
            "courses": len(courses),
            "curriculum_items": len(curriculum_items),
            "curriculum_slots": sum(1 for item in curriculum_items if item.item_type != "COURSE"),
            "sources": sum(1 for source in sources if source.enabled == "true"),
            "warnings": 0,
            "errors": 0,
        }
    return dict(sorted(summaries.items()))


def _source_family_counts(sources: list[SourceRecord]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for source in sources:
        if source.enabled != "true":
            continue
        family = source.source_family or "UNKNOWN"
        counts[family] = counts.get(family, 0) + 1
    return dict(sorted(counts.items()))


def _credit_source_counts(courses: list[CourseRecord]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for course in courses:
        source_type = course.credit_source_type or "UNKNOWN"
        counts[source_type] = counts.get(source_type, 0) + 1
    return dict(sorted(counts.items()))


def _issue_counts_by_group(
    issues,
    source_url_groups: dict[str, str],
) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for issue in issues:
        group = source_url_groups.get(issue.source_url, "GLOBAL")
        group_counts = counts.setdefault(group, {"warnings": 0, "errors": 0})
        if issue.severity == "ERROR":
            group_counts["errors"] += 1
        else:
            group_counts["warnings"] += 1
    return dict(sorted(counts.items()))


def _issues_for_department(
    issues,
    department_code: str,
    source_url_departments: dict[str, str],
) -> list:
    return [
        issue
        for issue in issues
        if source_url_departments.get(issue.source_url) == department_code
        or issue.row_key.startswith(f"{department_code}:")
    ]
