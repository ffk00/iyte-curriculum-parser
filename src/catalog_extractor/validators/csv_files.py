from __future__ import annotations

import csv
from pathlib import Path

from catalog_extractor.models import COURSE_FIELDS, CURRICULUM_ITEM_FIELDS, SOURCE_FIELDS, ValidationIssue


CSV_SCHEMAS = {
    "iyte_courses.csv": COURSE_FIELDS,
    "iyte_curriculum_items.csv": CURRICULUM_ITEM_FIELDS,
    "iyte_course_sources.csv": SOURCE_FIELDS,
}


def validate_csv_round_trip(output_dir: Path) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for file_name, expected_fields in CSV_SCHEMAS.items():
        path = output_dir / file_name
        if not path.exists():
            issues.append(
                ValidationIssue(
                    severity="ERROR",
                    code="CSV_FILE_MISSING",
                    message=f"Expected CSV file was not generated: {file_name}",
                    row_key=file_name,
                )
            )
            continue
        issues.extend(_validate_one_csv(path, expected_fields))
    by_department_dir = output_dir / "by_department"
    if by_department_dir.exists():
        for department_dir in sorted(path for path in by_department_dir.iterdir() if path.is_dir()):
            issues.extend(_validate_one_csv(department_dir / "courses.csv", COURSE_FIELDS))
            issues.extend(_validate_one_csv(department_dir / "curriculum_items.csv", CURRICULUM_ITEM_FIELDS))
    return issues


def _validate_one_csv(path: Path, expected_fields: list[str]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not path.exists():
        return [
            ValidationIssue(
                severity="ERROR",
                code="CSV_FILE_MISSING",
                message=f"Expected CSV file was not generated: {path}",
                row_key=str(path),
            )
        ]
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != expected_fields:
            issues.append(
                ValidationIssue(
                    severity="ERROR",
                    code="CSV_SCHEMA_MISMATCH",
                    message=(
                        f"{path.name} columns differ from schema. "
                        f"Expected {expected_fields}; got {reader.fieldnames or []}."
                    ),
                    row_key=path.name,
                )
            )
            return issues

        expected_set = set(expected_fields)
        for line_number, row in enumerate(reader, start=2):
            if None in row:
                issues.append(
                    ValidationIssue(
                        severity="ERROR",
                        code="CSV_ROW_EXTRA_FIELDS",
                        message=f"{path.name}:{line_number} has extra unheaded fields: {row[None]}",
                        row_key=f"{path.name}:{line_number}",
                    )
                )
            actual_keys = {key for key in row if key is not None}
            if actual_keys != expected_set:
                issues.append(
                    ValidationIssue(
                        severity="ERROR",
                        code="CSV_ROW_SCHEMA_MISMATCH",
                        message=f"{path.name}:{line_number} row keys differ from schema.",
                        row_key=f"{path.name}:{line_number}",
                    )
                )
            missing_values = [key for key, value in row.items() if key is not None and value is None]
            if missing_values:
                issues.append(
                    ValidationIssue(
                        severity="ERROR",
                        code="CSV_ROW_MISSING_FIELDS",
                        message=f"{path.name}:{line_number} is missing values for columns: {missing_values}",
                        row_key=f"{path.name}:{line_number}",
                    )
                )
    return issues
