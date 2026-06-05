from __future__ import annotations

import csv
from dataclasses import dataclass, fields
from pathlib import Path

from catalog_extractor.models import CourseRecord, CurriculumItemRecord


@dataclass(frozen=True)
class OverrideStats:
    course_rows: int = 0
    curriculum_item_rows: int = 0

    @property
    def total_rows(self) -> int:
        return self.course_rows + self.curriculum_item_rows


def apply_manual_overrides(
    override_dir: Path,
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
) -> OverrideStats:
    return OverrideStats(
        course_rows=_apply_course_overrides(override_dir / "iyte_courses.csv", courses),
        curriculum_item_rows=_apply_curriculum_overrides(override_dir / "iyte_curriculum_items.csv", curriculum_items),
    )


def _apply_course_overrides(path: Path, courses: list[CourseRecord]) -> int:
    if not path.exists():
        return 0
    by_code = {course.course_code: course for course in courses if course.course_code}
    field_names = {field.name for field in fields(CourseRecord)}
    count = 0
    for row in _read_rows(path):
        course_code = row.get("course_code", "").strip()
        if not course_code or course_code not in by_code:
            continue
        _apply_row(by_code[course_code], row, field_names)
        if _row_changes_credit_metadata(row):
            by_code[course_code].credit_source_type = row.get("credit_source_type") or "MANUAL_OVERRIDE"
            by_code[course_code].credit_source_url = row.get("credit_source_url") or str(path)
            by_code[course_code].credit_source_note = row.get("credit_source_note") or "Credit metadata supplied by manual override."
        count += 1
    return count


def _apply_curriculum_overrides(path: Path, curriculum_items: list[CurriculumItemRecord]) -> int:
    if not path.exists():
        return 0
    by_key = {_curriculum_key(item): item for item in curriculum_items}
    field_names = {field.name for field in fields(CurriculumItemRecord)}
    count = 0
    for row in _read_rows(path):
        key = (
            row.get("department_code", ""),
            row.get("catalog_year", ""),
            row.get("semester", ""),
            row.get("item_type", ""),
            row.get("course_code", ""),
            row.get("slot_name_en", ""),
        )
        if key in by_key:
            _apply_row(by_key[key], row, field_names)
            count += 1
    return count


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _apply_row(target: object, row: dict[str, str], field_names: set[str]) -> None:
    for key, value in row.items():
        if key in field_names and value != "":
            setattr(target, key, value)


def _row_changes_credit_metadata(row: dict[str, str]) -> bool:
    return any(row.get(field, "").strip() for field in ("credits", "ects", "hours"))


def _curriculum_key(item: CurriculumItemRecord) -> tuple[str, str, str, str, str, str]:
    return (
        item.department_code,
        item.catalog_year,
        item.semester,
        item.item_type,
        item.course_code,
        item.slot_name_en,
    )
