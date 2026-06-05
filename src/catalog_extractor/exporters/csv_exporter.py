from __future__ import annotations

import csv
from dataclasses import asdict
from pathlib import Path

from catalog_extractor.models import (
    COURSE_FIELDS,
    CURRICULUM_ITEM_FIELDS,
    SOURCE_FIELDS,
    CourseRecord,
    CurriculumItemRecord,
    SourceRecord,
)


def export_csv_files(
    output_dir: Path,
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
    sources: list[SourceRecord],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(output_dir / "iyte_courses.csv", COURSE_FIELDS, courses)
    _write_csv(output_dir / "iyte_curriculum_items.csv", CURRICULUM_ITEM_FIELDS, curriculum_items)
    _write_csv(output_dir / "iyte_course_sources.csv", SOURCE_FIELDS, sources)


def export_department_review_files(
    output_dir: Path,
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(output_dir / "courses.csv", COURSE_FIELDS, courses)
    _write_csv(output_dir / "curriculum_items.csv", CURRICULUM_ITEM_FIELDS, curriculum_items)


def _write_csv(path: Path, fields: list[str], rows: list[object]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            data = {field: asdict(row).get(field, "") for field in fields}
            writer.writerow(data)
