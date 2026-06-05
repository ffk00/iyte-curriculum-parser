from __future__ import annotations

from dataclasses import dataclass, field


COURSE_FIELDS = [
    "university_code",
    "course_code",
    "course_name_tr",
    "course_name_en",
    "credits",
    "ects",
    "hours",
    "credit_source_type",
    "credit_source_url",
    "credit_source_note",
    "owning_department_code",
    "is_service_course",
    "course_type",
    "elective_group",
    "extracted_from_source_type",
    "detail_url",
    "source_url",
    "catalog_year",
    "confidence",
    "active",
    "notes",
]

CURRICULUM_ITEM_FIELDS = [
    "university_code",
    "department_code",
    "catalog_year",
    "semester",
    "item_type",
    "extracted_from_source_type",
    "course_code",
    "slot_name_tr",
    "slot_name_en",
    "credits",
    "ects",
    "source_url",
    "confidence",
    "notes",
]

SOURCE_FIELDS = [
    "university_code",
    "department_code",
    "source_type",
    "source_family",
    "academic_year",
    "curriculum_version",
    "url",
    "parser",
    "priority",
    "enabled",
    "cache_path",
    "notes",
]


@dataclass(frozen=True)
class DepartmentSource:
    type: str
    url: str
    parser: str
    priority: int
    source_family: str = "UNKNOWN"
    academic_year: str = ""
    curriculum_version: str = ""
    enabled: bool = True
    enrichers: list[str] = field(default_factory=list)
    notes: str = ""


@dataclass(frozen=True)
class Department:
    code: str
    name: str
    faculty: str
    enrichers: list[str] = field(default_factory=list)
    sources: list[DepartmentSource] = field(default_factory=list)


@dataclass(frozen=True)
class SourceRegistry:
    university: str
    catalog_year: str
    departments: list[Department]


@dataclass
class CourseRecord:
    university_code: str
    course_code: str
    course_name_tr: str = ""
    course_name_en: str = ""
    credits: str = ""
    ects: str = ""
    hours: str = ""
    credit_source_type: str = "UNKNOWN"
    credit_source_url: str = ""
    credit_source_note: str = ""
    owning_department_code: str = ""
    is_service_course: str = "false"
    course_type: str = "CORE"
    elective_group: str = ""
    extracted_from_source_type: str = ""
    detail_url: str = ""
    source_url: str = ""
    catalog_year: str = ""
    confidence: str = "MEDIUM"
    active: str = "true"
    notes: str = ""


@dataclass
class CurriculumItemRecord:
    university_code: str
    department_code: str
    catalog_year: str
    semester: str
    item_type: str
    extracted_from_source_type: str = ""
    course_code: str = ""
    slot_name_tr: str = ""
    slot_name_en: str = ""
    credits: str = ""
    ects: str = ""
    source_url: str = ""
    confidence: str = "MEDIUM"
    notes: str = ""


@dataclass
class SourceRecord:
    university_code: str
    department_code: str
    source_type: str
    source_family: str
    academic_year: str
    curriculum_version: str
    url: str
    parser: str
    priority: str
    enabled: str
    cache_path: str = ""
    notes: str = ""


@dataclass(frozen=True)
class ValidationIssue:
    severity: str
    code: str
    message: str
    row_key: str = ""
    source_url: str = ""


@dataclass
class CatalogReport:
    courses_seen: int = 0
    courses_exported: int = 0
    curriculum_items_exported: int = 0
    sources_seen: int = 0
    core_courses_exported: int = 0
    service_courses_exported: int = 0
    elective_pool_courses_exported: int = 0
    curriculum_slots_exported: int = 0
    elective_courses_missing_credit_ects: int = 0
    elective_courses_with_slot_inferred_credit: int = 0
    manually_overridden_rows: int = 0
    detail_pages_processed: int = 0
    detail_pages_with_credit_metadata: int = 0
    row_source_types: dict[str, int] = field(default_factory=dict)
    elective_group_counts: dict[str, int] = field(default_factory=dict)
    department_summaries: dict[str, dict[str, int]] = field(default_factory=dict)
    source_family_counts: dict[str, int] = field(default_factory=dict)
    credit_source_counts: dict[str, int] = field(default_factory=dict)
    issue_counts_by_department: dict[str, dict[str, int]] = field(default_factory=dict)
    issue_counts_by_source_family: dict[str, dict[str, int]] = field(default_factory=dict)
    source_url_departments: dict[str, str] = field(default_factory=dict)
    source_url_families: dict[str, str] = field(default_factory=dict)
    processed_source_urls: list[str] = field(default_factory=list)
    issues: list[ValidationIssue] = field(default_factory=list)
