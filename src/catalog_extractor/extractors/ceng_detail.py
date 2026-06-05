from __future__ import annotations

import re
from html.parser import HTMLParser

from catalog_extractor.extractors.base import ExtractContext, ExtractResult
from catalog_extractor.models import CourseRecord
from catalog_extractor.normalizers.course import normalize_course_code, normalize_credits, normalize_hours


class _HeadingTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[tuple[str, str]] = []
        self.text_parts: list[str] = []
        self._heading_tag: str | None = None
        self._heading_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h2", "h3"}:
            self._heading_tag = tag
            self._heading_parts = []

    def handle_data(self, data: str) -> None:
        self.text_parts.append(data)
        if self._heading_tag is not None:
            self._heading_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == self._heading_tag:
            text = _clean_text(" ".join(self._heading_parts))
            if text:
                self.headings.append((tag, text))
            self._heading_tag = None

    @property
    def full_text(self) -> str:
        return _clean_text(" ".join(self.text_parts))


class CengCourseDetailExtractor:
    def extract(self, html: str, context: ExtractContext) -> ExtractResult:
        parser = _HeadingTextParser()
        parser.feed(html)

        course_code = ""
        course_name = ""
        for tag, text in parser.headings:
            normalized = normalize_course_code(text)
            if tag == "h1" and normalized:
                course_code = normalized
            elif course_code and tag == "h2" and not normalize_course_code(text):
                course_name = text
                break

        if not course_code:
            course_code = normalize_course_code(context.source.url)
        if not course_code:
            return ExtractResult()

        hours = _extract_hours(parser.full_text)
        credits = _extract_labeled_number(parser.full_text, "credits?")
        ects = _extract_labeled_number(parser.full_text, "ects")
        notes = ""
        confidence = "LOW"
        if credits or ects or hours:
            notes = "Credit metadata enriched from course detail page."
            confidence = "MEDIUM"
        else:
            notes = "Course detail page checked; credits/ECTS/hours not exposed."

        owning_department = course_code.split(" ", 1)[0]
        return ExtractResult(
            courses=[
                CourseRecord(
                    university_code=context.university_code,
                    course_code=course_code,
                    course_name_en=course_name,
                    credits=credits,
                    ects=ects,
                    hours=hours,
                    credit_source_type="DIRECT_COURSE_DETAIL" if credits or ects or hours else "UNKNOWN",
                    credit_source_url=context.source.url if credits or ects or hours else "",
                    credit_source_note="Parsed from course detail page." if credits or ects or hours else "",
                    owning_department_code=owning_department,
                    is_service_course=str(owning_department != context.department.code).lower(),
                    course_type="ELECTIVE" if owning_department == context.department.code else "SERVICE",
                    extracted_from_source_type=context.source.type,
                    detail_url=context.source.url,
                    source_url=context.source.url,
                    catalog_year=context.catalog_year,
                    confidence=confidence,
                    notes=notes,
                )
            ]
        )


def _extract_hours(text: str) -> str:
    patterns = [
        r"\b(?:hours?|credit\s*\(?t\+a\)?)\s*[:=]?\s*(\(\d+\s*[+-]\s*\d+\))",
        r"(\(\d+\s*[+-]\s*\d+\))\s*\d+\s*(?:ects|credits?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return normalize_hours(match.group(1))
    return ""


def _extract_labeled_number(text: str, label_pattern: str) -> str:
    match = re.search(rf"\b{label_pattern}\b\s*[:=]?\s*(\d+(?:[.,]\d+)?|NC|Kredisiz)\b", text, re.I)
    if not match:
        return ""
    return normalize_credits(match.group(1))


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()
