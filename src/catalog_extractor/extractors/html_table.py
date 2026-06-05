from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin

from catalog_extractor.extractors.base import ExtractContext, ExtractResult
from catalog_extractor.models import CourseRecord, CurriculumItemRecord
from catalog_extractor.normalizers.course import (
    detect_slot_type,
    normalize_course_code,
    normalize_credits,
    normalize_hours,
)


@dataclass
class Cell:
    text: str = ""
    links: list[str] = field(default_factory=list)


@dataclass
class Table:
    heading: str
    elective_group: str
    rows: list[list[Cell]]


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[Table] = []
        self._heading = ""
        self._elective_group = ""
        self._capturing_heading = False
        self._heading_parts: list[str] = []
        self._in_table = False
        self._current_rows: list[list[Cell]] = []
        self._current_row: list[Cell] | None = None
        self._current_cell: Cell | None = None
        self._cell_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h2", "h3", "h4", "h5"}:
            self._capturing_heading = True
            self._heading_parts = []
        elif tag == "table":
            self._in_table = True
            self._current_rows = []
        elif self._in_table and tag == "tr":
            self._current_row = []
        elif self._in_table and tag in {"td", "th"}:
            self._current_cell = Cell()
            self._cell_parts = []
        elif self._current_cell is not None and tag == "a":
            href = dict(attrs).get("href")
            if href:
                self._current_cell.links.append(href)

    def handle_data(self, data: str) -> None:
        if self._capturing_heading:
            self._heading_parts.append(data)
        if self._current_cell is not None:
            self._cell_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"h1", "h2", "h3", "h4", "h5"} and self._capturing_heading:
            heading = _clean_text(" ".join(self._heading_parts))
            if heading:
                self._heading = heading
                group = _elective_group_from_heading(heading)
                if group:
                    self._elective_group = group
            self._capturing_heading = False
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
            self.tables.append(Table(heading=self._heading, elective_group=self._elective_group, rows=self._current_rows))
            self._in_table = False


class IYTEHtmlTableExtractor:
    def extract(self, html: str, context: ExtractContext) -> ExtractResult:
        parser = _TableParser()
        parser.feed(html)
        result = ExtractResult()

        for table in parser.tables:
            if not table.rows:
                continue
            headers = [_header_key(cell.text) for cell in table.rows[0]]
            if not _looks_like_course_table(headers):
                continue
            if _looks_like_curriculum_table(headers):
                self._extract_curriculum_table(table, headers, context, result)
            else:
                self._extract_course_list_table(table, headers, context, result)

        return result

    def _extract_curriculum_table(
        self,
        table: Table,
        headers: list[str],
        context: ExtractContext,
        result: ExtractResult,
    ) -> None:
        semester = _semester_from_heading(table.heading)
        indices = _header_indices(headers)

        for row in table.rows[1:]:
            values = [cell.text for cell in row]
            if _is_summary_row(values):
                continue

            department = _cell(row, indices.get("department")).text.upper()
            number_or_code_cell = _cell(row, indices.get("course_code"))
            name = _cell(row, indices.get("course_name")).text
            if not name:
                continue

            raw_code = number_or_code_cell.text
            course_code = normalize_course_code(raw_code)
            if not course_code and department and raw_code:
                course_code = normalize_course_code(f"{department} {raw_code}")
            elif not course_code and department and re.fullmatch(r"\d{3,4}[A-Z]?", raw_code.strip(), re.I):
                course_code = normalize_course_code(f"{department} {raw_code}")

            hours = normalize_hours(_cell(row, indices.get("hours")).text)
            credits = normalize_credits(_cell(row, indices.get("credits")).text)
            ects = normalize_credits(_cell(row, indices.get("ects")).text)
            slot_type = detect_slot_type(name)

            if course_code and not slot_type:
                owning_department = course_code.split(" ", 1)[0]
                detail_url = _first_absolute_link(number_or_code_cell, context.source.url)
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
                        credit_source_note="Parsed from curriculum course row." if credits or ects or hours else "",
                        owning_department_code=owning_department,
                        is_service_course=str(owning_department != context.department.code).lower(),
                        course_type="SERVICE" if owning_department != context.department.code else "CORE",
                        extracted_from_source_type=context.source.type,
                        detail_url=detail_url,
                        source_url=context.source.url,
                        catalog_year=context.catalog_year,
                        confidence="HIGH" if credits or ects else "MEDIUM",
                    )
                )
                result.curriculum_items.append(
                    CurriculumItemRecord(
                        university_code=context.university_code,
                        department_code=context.department.code,
                        catalog_year=context.catalog_year,
                        semester=semester,
                        item_type="COURSE",
                        extracted_from_source_type=context.source.type,
                        course_code=course_code,
                        credits=credits,
                        ects=ects,
                        source_url=context.source.url,
                        confidence="HIGH",
                    )
                )
                continue

            if slot_type:
                result.curriculum_items.append(
                    CurriculumItemRecord(
                        university_code=context.university_code,
                        department_code=context.department.code,
                        catalog_year=context.catalog_year,
                        semester=semester,
                        item_type=slot_type,
                        extracted_from_source_type=context.source.type,
                        slot_name_en=name,
                        credits=credits,
                        ects=ects,
                        source_url=context.source.url,
                        confidence="HIGH" if credits or ects else "MEDIUM",
                    )
                )

    def _extract_course_list_table(
        self,
        table: Table,
        headers: list[str],
        context: ExtractContext,
        result: ExtractResult,
    ) -> None:
        indices = _header_indices(headers)
        for row in table.rows[1:]:
            code_cell = _cell(row, indices.get("course_code"))
            course_code = normalize_course_code(code_cell.text)
            name = _cell(row, indices.get("course_name")).text
            if not course_code or not name or detect_slot_type(name):
                continue
            owning_department = course_code.split(" ", 1)[0]
            result.courses.append(
                CourseRecord(
                    university_code=context.university_code,
                    course_code=course_code,
                    course_name_en=name,
                    owning_department_code=owning_department,
                    is_service_course=str(owning_department != context.department.code).lower(),
                    course_type="ELECTIVE" if owning_department == context.department.code else "SERVICE",
                    elective_group=table.elective_group if owning_department == context.department.code else "",
                    extracted_from_source_type=context.source.type,
                    detail_url=_first_absolute_link(code_cell, context.source.url),
                    source_url=context.source.url,
                    catalog_year=context.catalog_year,
                    confidence="MEDIUM",
                )
            )


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()


def _header_key(value: str) -> str:
    value = _clean_text(value).lower()
    value = value.replace("/", " ")
    value = value.replace("-", " ")
    return re.sub(r"[^a-z0-9]+", "_", value).strip("_")


def _elective_group_from_heading(heading: str) -> str:
    lowered = heading.lower()
    if "restricted elective" in lowered or "restrictive elective" in lowered:
        return "RESTRICTED_ELECTIVE"
    if "technical elective" in lowered:
        return "TECHNICAL_ELECTIVE"
    return ""


def _looks_like_course_table(headers: list[str]) -> bool:
    return any(header in {"course_code", "code"} for header in headers) and any(
        header in {"course_name", "name"} for header in headers
    )


def _looks_like_curriculum_table(headers: list[str]) -> bool:
    return any(header in {"credits", "credit_t_a", "credit"} for header in headers) or "ects" in headers


def _header_indices(headers: list[str]) -> dict[str, int]:
    aliases = {
        "department": {"department", "depertment", "dept"},
        "course_code": {"course_code", "code"},
        "course_name": {"course_name", "name"},
        "hours": {"hours", "credit_t_a", "credit_t_a_prerequisite_corequisite"},
        "credits": {"credits", "credit"},
        "ects": {"ects", "current_ects_credits"},
    }
    result: dict[str, int] = {}
    for field, keys in aliases.items():
        for index, header in enumerate(headers):
            if header in keys:
                result[field] = index
                break
    return result


def _cell(row: list[Cell], index: int | None) -> Cell:
    if index is None or index < 0 or index >= len(row):
        return Cell()
    return row[index]


def _is_summary_row(values: list[str]) -> bool:
    text = " ".join(values).lower()
    return (
        "semester credit" in text
        or "total ects" in text
        or "total credit" in text
        or "toplam kredi" in text
        or "donem kredisi" in text
        or "dönem kredisi" in text
    )


def _semester_from_heading(heading: str) -> str:
    text = heading.strip()
    match = re.search(r"(\d+)(?:st|nd|rd|th)?\s+semester", text, re.I)
    if match:
        return match.group(1)
    word_map = {
        "first": "1",
        "second": "2",
        "third": "3",
        "fourth": "4",
        "fifth": "5",
        "sixth": "6",
        "seventh": "7",
        "eighth": "8",
        "birinci": "1",
        "ikinci": "2",
        "ucuncu": "3",
        "üçüncü": "3",
        "dorduncu": "4",
        "dördüncü": "4",
        "besinci": "5",
        "beşinci": "5",
        "altinci": "6",
        "altıncı": "6",
        "yedinci": "7",
        "sekizinci": "8",
    }
    lowered = text.lower()
    for word, number in word_map.items():
        if word in lowered and ("semester" in lowered or "yariyil" in lowered or "yarıyıl" in lowered):
            return number
    return ""


def _first_absolute_link(cell: Cell, base_url: str) -> str:
    if not cell.links:
        return ""
    return urljoin(base_url, cell.links[0])
