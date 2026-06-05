from __future__ import annotations

import re
from collections import defaultdict

from catalog_extractor.models import CourseRecord, CurriculumItemRecord, ValidationIssue
from catalog_extractor.normalizers.course import detect_slot_type


COURSE_CODE_RE = re.compile(r"^[A-Z]{2,6} \d{3,4}[A-Z]?$")
NUMERIC_OR_NC_RE = re.compile(r"^(\d+(?:\.\d+)?|NC)$")
CONFIDENCE_VALUES = {"HIGH", "MEDIUM", "LOW"}
CREDIT_SOURCE_TYPES = {
    "DIRECT_COURSE_ROW",
    "DIRECT_COURSE_DETAIL",
    "CURRICULUM_SLOT_INFERRED",
    "MANUAL_OVERRIDE",
    "UNKNOWN",
}


def validate_catalog(
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
    conflict_courses: list[CourseRecord] | None = None,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    course_by_code = {course.course_code: course for course in courses if course.course_code}
    course_codes = set(course_by_code)

    for course in courses:
        key = course.course_code or course.course_name_en or course.source_url
        if not course.course_code:
            issues.append(_issue("ERROR", "COURSE_CODE_REQUIRED", "Course row is missing course_code.", key, course.source_url))
        elif not COURSE_CODE_RE.fullmatch(course.course_code):
            issues.append(_issue("ERROR", "COURSE_CODE_INVALID", f"Invalid course_code: {course.course_code}", key, course.source_url))
        if not course.source_url:
            issues.append(_issue("ERROR", "SOURCE_URL_REQUIRED", "Course row is missing source_url.", key))
        _validate_numeric(course.credits, "credits", key, course.source_url, issues)
        _validate_numeric(course.ects, "ects", key, course.source_url, issues)
        if course.confidence not in CONFIDENCE_VALUES:
            issues.append(_issue("ERROR", "CONFIDENCE_INVALID", f"Invalid confidence: {course.confidence}", key, course.source_url))
        if course.credit_source_type not in CREDIT_SOURCE_TYPES:
            issues.append(
                _issue("ERROR", "CREDIT_SOURCE_TYPE_INVALID", f"Invalid credit_source_type: {course.credit_source_type}", key, course.source_url)
            )
        if course.credit_source_type not in {"UNKNOWN", ""} and not course.credit_source_url:
            issues.append(_issue("ERROR", "CREDIT_SOURCE_URL_REQUIRED", "Credit source URL is required for sourced credit metadata.", key, course.source_url))
        if detect_slot_type(course.course_name_en or course.course_name_tr):
            issues.append(_issue("ERROR", "SLOT_AS_COURSE", "Elective slot was extracted as a real course.", key, course.source_url))
        if course.course_type == "ELECTIVE" and _looks_all_caps_name(course.course_name_en):
            issues.append(
                _issue(
                    "WARN",
                    "COURSE_NAME_ALL_CAPS",
                    f"Course name appears to be all uppercase: {course.course_name_en}",
                    key,
                    course.source_url,
                )
            )

    for item in curriculum_items:
        key = f"{item.department_code}:{item.semester}:{item.course_code or item.slot_name_en}"
        if not item.source_url:
            issues.append(_issue("ERROR", "SOURCE_URL_REQUIRED", "Curriculum item is missing source_url.", key))
        if item.item_type == "COURSE":
            if not item.course_code:
                issues.append(_issue("ERROR", "CURRICULUM_COURSE_CODE_REQUIRED", "COURSE item is missing course_code.", key, item.source_url))
            elif item.course_code not in course_codes:
                issues.append(
                    _issue(
                        "ERROR",
                        "CURRICULUM_COURSE_NOT_FOUND",
                        f"COURSE item references missing course: {item.course_code}",
                        key,
                        item.source_url,
                    )
                )
            else:
                issues.extend(_validate_curriculum_course_consistency(item, course_by_code[item.course_code]))
        elif item.course_code:
            issues.append(_issue("WARN", "SLOT_HAS_COURSE_CODE", "Elective slot should not carry course_code.", key, item.source_url))
        _validate_numeric(item.credits, "credits", key, item.source_url, issues)
        _validate_numeric(item.ects, "ects", key, item.source_url, issues)
        if item.confidence not in CONFIDENCE_VALUES:
            issues.append(_issue("ERROR", "CONFIDENCE_INVALID", f"Invalid confidence: {item.confidence}", key, item.source_url))

    issues.extend(_detect_course_conflicts(conflict_courses or courses))
    issues.extend(_detect_elective_enrichment_gaps(courses))
    issues.extend(_detect_slot_inferred_credit(courses))
    return issues


def _validate_curriculum_course_consistency(
    item: CurriculumItemRecord,
    course: CourseRecord,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for field in ("credits", "ects"):
        item_value = getattr(item, field)
        course_value = getattr(course, field)
        if item_value and course_value and not _equivalent_field_value(field, item_value, course_value):
            issues.append(
                _issue(
                    "HIGH",
                    "CURRICULUM_COURSE_MASTER_MISMATCH",
                    (
                        f"{item.course_code} has curriculum {field}={item_value} "
                        f"but exported course master {field}={course_value}."
                    ),
                    f"{item.department_code}:{item.semester}:{item.course_code}",
                    item.source_url,
                )
            )
    return issues


def _validate_numeric(
    value: str,
    field: str,
    key: str,
    source_url: str,
    issues: list[ValidationIssue],
) -> None:
    if value and not NUMERIC_OR_NC_RE.fullmatch(value):
        issues.append(_issue("ERROR", "NUMERIC_FIELD_INVALID", f"{field} must be numeric or NC: {value}", key, source_url))


def _detect_course_conflicts(courses: list[CourseRecord]) -> list[ValidationIssue]:
    by_code: dict[str, list[CourseRecord]] = defaultdict(list)
    for course in courses:
        if course.course_code:
            by_code[course.course_code].append(course)

    issues: list[ValidationIssue] = []
    for code, rows in by_code.items():
        if len(rows) < 2:
            continue
        for field in ("credits", "ects", "hours"):
            values_by_key = {_field_compare_key(field, getattr(row, field)): getattr(row, field) for row in rows if getattr(row, field)}
            values = set(values_by_key)
            if len(values) > 1:
                issues.append(
                    _issue(
                        "WARN",
                        "COURSE_CONFLICT",
                        f"{code} has conflicting {field}: {', '.join(sorted(values_by_key.values()))}",
                        code,
                        rows[0].source_url,
                    )
                )
    return issues


def _detect_elective_enrichment_gaps(courses: list[CourseRecord]) -> list[ValidationIssue]:
    missing = [
        course
        for course in courses
        if course.course_type == "ELECTIVE" and (not course.credits or not course.ects)
    ]
    if not missing:
        return []
    sample = ", ".join(course.course_code for course in missing[:10])
    if len(missing) > 10:
        sample += f", and {len(missing) - 10} more"
    return [
        _issue(
            "WARN",
            "ELECTIVE_COURSE_ENRICHMENT_REQUIRED",
            (
                f"{len(missing)} elective courses missing credits/ECTS; enrichment required "
                    f"from course detail, UBYS, or manual overrides. Examples: {sample}"
            ),
            source_url=missing[0].source_url,
        )
    ]


def _detect_slot_inferred_credit(courses: list[CourseRecord]) -> list[ValidationIssue]:
    inferred = [course for course in courses if course.credit_source_type == "CURRICULUM_SLOT_INFERRED"]
    if not inferred:
        return []
    sample = ", ".join(course.course_code for course in inferred[:10])
    if len(inferred) > 10:
        sample += f", and {len(inferred) - 10} more"
    return [
        _issue(
            "WARN",
            "ELECTIVE_CREDIT_SLOT_INFERRED",
            (
                f"{len(inferred)} elective courses use curriculum-slot inferred credits/ECTS. "
                f"Do not treat these as direct course metadata. Examples: {sample}"
            ),
            source_url=inferred[0].source_url,
        )
    ]


def _issue(severity: str, code: str, message: str, row_key: str = "", source_url: str = "") -> ValidationIssue:
    return ValidationIssue(severity=severity, code=code, message=message, row_key=row_key, source_url=source_url)


def _equivalent_field_value(field: str, left: str, right: str) -> bool:
    return _field_compare_key(field, left) == _field_compare_key(field, right)


def _field_compare_key(field: str, value: str) -> str:
    normalized = value.strip().upper()
    if field == "credits" and normalized in {"0", "0.0", "NC"}:
        return "NON_CREDIT"
    return normalized


def _looks_all_caps_name(value: str) -> bool:
    letters = [character for character in value if character.isalpha()]
    if len(letters) < 8:
        return False
    return all(not character.islower() for character in letters)
