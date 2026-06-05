from __future__ import annotations

from dataclasses import dataclass, field

from catalog_extractor.models import CourseRecord, CurriculumItemRecord, Department, DepartmentSource


@dataclass
class ExtractContext:
    university_code: str
    catalog_year: str
    department: Department
    source: DepartmentSource


@dataclass
class ExtractResult:
    courses: list[CourseRecord] = field(default_factory=list)
    curriculum_items: list[CurriculumItemRecord] = field(default_factory=list)

