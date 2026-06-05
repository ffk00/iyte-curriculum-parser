from __future__ import annotations

import re


COURSE_CODE_RE = re.compile(r"\b([A-Z]{2,6})\s*[-/]?\s*(\d{3,4}[A-Z]?)\b", re.I)


def normalize_course_code(value: str) -> str:
    value = value.replace("\xa0", " ").strip().upper()
    match = COURSE_CODE_RE.search(value)
    if not match:
        return ""
    return f"{match.group(1).upper()} {match.group(2).upper()}"


def normalize_credits(value: str) -> str:
    value = value.replace("\xa0", " ").strip()
    if not value:
        return ""
    lowered = value.lower()
    if "kredisiz" in lowered or lowered in {"nc", "non-credit", "non credit", "none"}:
        return "NC"
    match = re.search(r"(\d+(?:[.,]\d+)?)\s*$", value)
    if not match:
        match = re.search(r"(\d+(?:[.,]\d+)?)", value)
    if not match:
        return ""
    number = match.group(1).replace(",", ".")
    return number[:-2] if number.endswith(".0") else number


def normalize_hours(value: str) -> str:
    value = value.replace("\xa0", " ").strip()
    match = re.search(r"\((\d+)\s*[+-]\s*(\d+)\)", value)
    if not match:
        return ""
    return f"({match.group(1)}+{match.group(2)})"


def detect_slot_type(name: str) -> str:
    lowered = re.sub(r"\s+", " ", name.replace("-", " ")).strip().lower()
    if not lowered:
        return ""
    if "elective" not in lowered and "seçmeli" not in lowered and "secmeli" not in lowered:
        return ""
    if "non technical" in lowered or "teknik olmayan" in lowered:
        return "NON_TECH_ELECTIVE_SLOT"
    if "limited" in lowered or "restricted" in lowered or "kisitli" in lowered or "kısıtlı" in lowered:
        return "LIMITED_ELECTIVE_SLOT"
    if "departmental" in lowered or "department" in lowered or "bolum" in lowered or "bölüm" in lowered:
        return "DEPARTMENTAL_ELECTIVE_SLOT"
    if "technical" in lowered or "teknik" in lowered:
        return "TECHNICAL_ELECTIVE_SLOT"
    return "ELECTIVE_SLOT"

