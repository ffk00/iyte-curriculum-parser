from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from catalog_extractor.config import load_source_registry
from catalog_extractor.exporters import export_csv_files, export_seed_sql
from catalog_extractor.extractors import CengCourseDetailExtractor, IYTEHtmlTableExtractor
from catalog_extractor.extractors.base import ExtractContext
from catalog_extractor.fetch import SourceCache
from catalog_extractor.models import (
    CatalogReport,
    CourseRecord,
    CurriculumItemRecord,
    SourceRecord,
)
from catalog_extractor.overrides import apply_manual_overrides
from catalog_extractor.report import write_catalog_report
from catalog_extractor.validators import validate_catalog, validate_csv_round_trip


PARSER_REGISTRY = {
    "ceng_course_detail": CengCourseDetailExtractor(),
    "linked_curriculum_table": IYTEHtmlTableExtractor(),
    "generic_html_table": IYTEHtmlTableExtractor(),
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

    for department in registry.departments:
        if department_filter and department.code != department_filter.upper():
            continue
        for source in sorted(department.sources, key=lambda item: item.priority):
            source_record = SourceRecord(
                university_code=registry.university,
                department_code=department.code,
                source_type=source.type,
                url=source.url,
                parser=source.parser,
                priority=str(source.priority),
                enabled=str(source.enabled).lower(),
                notes=source.notes,
            )
            source_records.append(source_record)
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

    override_stats = apply_manual_overrides(override_dir, courses, curriculum_items)
    merged_courses = merge_courses(courses)
    apply_curriculum_slot_credit_inference(merged_courses, curriculum_items)
    export_csv_files(output_dir, merged_courses, curriculum_items, source_records)
    if emit_sql:
        export_seed_sql(output_dir, merged_courses, curriculum_items)
    issues = validate_catalog(merged_courses, curriculum_items, conflict_courses=courses)
    issues.extend(validate_csv_round_trip(output_dir))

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


def apply_curriculum_slot_credit_inference(
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
) -> None:
    inference_by_department = _slot_credit_inference_by_department(curriculum_items)
    for course in courses:
        if course.course_type != "ELECTIVE":
            continue
        if course.credits or course.ects:
            continue
        inferred = inference_by_department.get(course.owning_department_code)
        if inferred is None:
            continue
        credits, ects, source_url, slot_types = inferred
        course.credits = credits
        course.ects = ects
        course.credit_source_type = "CURRICULUM_SLOT_INFERRED"
        course.credit_source_url = source_url
        course.credit_source_note = (
            "Inferred from curriculum elective slot metadata "
            f"({', '.join(slot_types)}: {credits} credits / {ects} ECTS); "
            "not parsed from the individual course detail page."
        )
        course.confidence = "MEDIUM"


def _slot_credit_inference_by_department(
    curriculum_items: list[CurriculumItemRecord],
) -> dict[str, tuple[str, str, str, list[str]]]:
    eligible_types = {"LIMITED_ELECTIVE_SLOT", "TECHNICAL_ELECTIVE_SLOT"}
    by_department: dict[str, list[CurriculumItemRecord]] = {}
    for item in curriculum_items:
        if item.item_type in eligible_types and item.credits and item.ects:
            by_department.setdefault(item.department_code, []).append(item)

    result: dict[str, tuple[str, str, str, list[str]]] = {}
    for department_code, items in by_department.items():
        credit_pairs = {(item.credits, item.ects) for item in items}
        if len(credit_pairs) != 1:
            continue
        credits, ects = next(iter(credit_pairs))
        slot_types = sorted({item.item_type for item in items})
        result[department_code] = (credits, ects, items[0].source_url, slot_types)
    return result


def _row_source_types(
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in [*courses, *curriculum_items]:
        source_type = row.extracted_from_source_type or "unknown"
        counts[source_type] = counts.get(source_type, 0) + 1
    return dict(sorted(counts.items()))
