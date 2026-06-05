from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

from catalog_extractor.extractors.base import ExtractContext, ExtractResult
from catalog_extractor.models import CourseRecord, CurriculumItemRecord
from catalog_extractor.normalizers.course import detect_slot_type, normalize_course_code, normalize_credits, normalize_hours


@dataclass
class Cell:
    text: str = ""


@dataclass
class Table:
    semester: str
    rows: list[list[Cell]] = field(default_factory=list)


class _MEParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[Table] = []
        self.headings: list[str] = []
        self._current_semester = ""
        self._heading_tag: str | None = None
        self._heading_parts: list[str] = []
        self._in_table = False
        self._current_rows: list[list[Cell]] = []
        self._current_row: list[Cell] | None = None
        self._current_cell: Cell | None = None
        self._cell_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h2", "h3", "h4", "span"}:
            self._heading_tag = tag
            self._heading_parts = []
        elif tag == "table":
            self._in_table = True
            self._current_rows = []
        elif self._in_table and tag == "tr":
            self._current_row = []
        elif self._in_table and tag in {"td", "th"}:
            self._current_cell = Cell()
            self._cell_parts = []

    def handle_data(self, data: str) -> None:
        if self._heading_tag is not None:
            self._heading_parts.append(data)
        if self._current_cell is not None:
            self._cell_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == self._heading_tag:
            text = _clean_text(" ".join(self._heading_parts))
            if text:
                self.headings.append(text)
                semester = _semester_from_text(text)
                if semester:
                    self._current_semester = semester
            self._heading_tag = None
        elif self._in_table and tag in {"td", "th"} and self._current_cell is not None:
            self._current_cell.text = _clean_text(" ".join(self._cell_parts))
            if self._current_row is not None:
                self._current_row.append(self._current_cell)
            self._current_cell = None
        elif self._in_table and tag == "tr":
            if self._current_row:
                self._current_rows.append(self._current_row)
            self._current_row = None
        elif tag == "table" and self._in_table:
            self.tables.append(Table(semester=self._current_semester, rows=self._current_rows))
            self._in_table = False


class MEHtmlExtractor:
    def extract(self, html: str, context: ExtractContext) -> ExtractResult:
        parser = _MEParser()
        parser.feed(html)
        result = ExtractResult()
        for table in parser.tables:
            self._extract_curriculum_table(table, context, result)
        curriculum_course_codes = {course.course_code for course in result.courses}
        for heading in parser.headings:
            self._extract_course_heading(heading, context, result, curriculum_course_codes)
        return result

    def _extract_curriculum_table(self, table: Table, context: ExtractContext, result: ExtractResult) -> None:
        if not table.rows or not _looks_like_me_table(table.rows[0]):
            return
        for row in table.rows[1:]:
            if len(row) < 5:
                continue
            raw_code = row[0].text
            name = row[1].text
            credit_cell = row[2].text
            ects = normalize_credits(row[4].text)
            if _is_summary_row(row) or not name:
                continue
            slot_type = detect_slot_type(name)
            hours, credits = _parse_credit_hours(credit_cell)
            if slot_type and not normalize_course_code(raw_code):
                result.curriculum_items.append(
                    CurriculumItemRecord(
                        university_code=context.university_code,
                        department_code=context.department.code,
                        catalog_year=context.catalog_year,
                        semester=table.semester,
                        item_type=slot_type,
                        extracted_from_source_type=context.source.type,
                        slot_name_en=name,
                        credits=credits,
                        ects=ects,
                        source_url=context.source.url,
                        confidence="HIGH" if credits or ects else "MEDIUM",
                    )
                )
                continue

            course_code = normalize_course_code(raw_code)
            if not course_code:
                continue
            owning_department = course_code.split(" ", 1)[0]
            notes = f"Original source code: {raw_code}" if "/" in raw_code else ""
            result.courses.append(
                CourseRecord(
                    university_code=context.university_code,
                    course_code=course_code,
                    course_name_en=name,
                    credits=credits,
                    ects=ects,
                    hours=hours,
                    credit_source_type="DIRECT_COURSE_ROW" if credits or ects or hours else "UNKNOWN",
                    credit_source_url=context.source.url if credits or ects or hours else "",
                    credit_source_note="Parsed from ME curriculum table row." if credits or ects or hours else "",
                    owning_department_code=owning_department,
                    is_service_course=str(owning_department != context.department.code).lower(),
                    course_type="SERVICE" if owning_department != context.department.code else "CORE",
                    extracted_from_source_type=context.source.type,
                    source_url=context.source.url,
                    catalog_year=context.catalog_year,
                    confidence="HIGH" if credits or ects else "MEDIUM",
                    notes=notes,
                )
            )
            result.curriculum_items.append(
                CurriculumItemRecord(
                    university_code=context.university_code,
                    department_code=context.department.code,
                    catalog_year=context.catalog_year,
                    semester=table.semester,
                    item_type="COURSE",
                    extracted_from_source_type=context.source.type,
                    course_code=course_code,
                    credits=credits,
                    ects=ects,
                    source_url=context.source.url,
                    confidence="HIGH" if credits or ects else "MEDIUM",
                    notes=notes,
                )
            )

    def _extract_course_heading(
        self,
        heading: str,
        context: ExtractContext,
        result: ExtractResult,
        curriculum_course_codes: set[str],
    ) -> None:
        parsed = _parse_course_heading(heading)
        if parsed is None:
            return
        course_code, name, hours, credits, ects = parsed
        if course_code in curriculum_course_codes:
            return
        owning_department = course_code.split(" ", 1)[0]
        result.courses.append(
            CourseRecord(
                university_code=context.university_code,
                course_code=course_code,
                course_name_en=name,
                credits=credits,
                ects=ects,
                hours=hours,
                credit_source_type="DIRECT_COURSE_DETAIL",
                credit_source_url=context.source.url,
                credit_source_note="Parsed from ME course heading on curriculum/detail page.",
                owning_department_code=owning_department,
                is_service_course=str(owning_department != context.department.code).lower(),
                course_type="ELECTIVE" if owning_department == context.department.code and _is_me_elective_code(course_code) else (
                    "SERVICE" if owning_department != context.department.code else "CORE"
                ),
                extracted_from_source_type=context.source.type,
                source_url=context.source.url,
                catalog_year=context.catalog_year,
                confidence="HIGH",
            )
        )


def _looks_like_me_table(header: list[Cell]) -> bool:
    text = " ".join(cell.text.lower() for cell in header)
    return "course code" in text and "course name" in text and "ects" in text


def _is_summary_row(row: list[Cell]) -> bool:
    return "total ects" in " ".join(cell.text.lower() for cell in row)


def _parse_credit_hours(value: str) -> tuple[str, str]:
    hours = normalize_hours(value.replace("-", "+"))
    credits = normalize_credits(re.sub(r"\([^)]*\)", "", value))
    if "non-credit" in value.lower() or "non credit" in value.lower():
        credits = "NC"
    return hours, credits


def _parse_course_heading(value: str) -> tuple[str, str, str, str, str] | None:
    text = _clean_text(value)
    pattern = re.compile(
        r"\b([A-Z]{2,6})\s*(\d{3,4})\b\s+(.+?)\s+\((\d+)\s*[-+]\s*(\d+)\)\s*(\d+|Non-credit|Kredisiz)\s+(?:ECTS|AKTS)\s*:\s*(\d+)",
        re.I,
    )
    match = pattern.search(text)
    if not match:
        return None
    course_code = normalize_course_code(f"{match.group(1)} {match.group(2)}")
    name = _clean_text(match.group(3))
    hours = f"({match.group(4)}+{match.group(5)})"
    credits = normalize_credits(match.group(6))
    ects = normalize_credits(match.group(7))
    return course_code, name, hours, credits, ects


def _is_me_elective_code(course_code: str) -> bool:
    match = re.search(r"\bME\s+(\d{3})\b", course_code)
    return bool(match and int(match.group(1)) >= 420)


def _semester_from_text(value: str) -> str:
    match = re.search(r"\b(\d+)\.\s*semester\s+course\s+plan\b", value, re.I)
    return match.group(1) if match else ""


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\xa0", " ").replace("Â", " ")).strip()
