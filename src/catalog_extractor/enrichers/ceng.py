from __future__ import annotations

from catalog_extractor.models import CourseRecord, CurriculumItemRecord


GROUP_TO_SLOT_TYPES = {
    "RESTRICTED_ELECTIVE": {"LIMITED_ELECTIVE_SLOT"},
    "TECHNICAL_ELECTIVE": {"TECHNICAL_ELECTIVE_SLOT"},
}


def apply_ceng_slot_credit_inference(
    courses: list[CourseRecord],
    curriculum_items: list[CurriculumItemRecord],
) -> None:
    inference_by_group = _slot_credit_inference_by_group(curriculum_items)
    for course in courses:
        if course.owning_department_code != "CENG" or course.course_type != "ELECTIVE":
            continue
        if course.credits or course.ects:
            continue
        inferred = inference_by_group.get(course.elective_group)
        if inferred is None:
            continue
        credits, ects, source_url, slot_types = inferred
        course.credits = credits
        course.ects = ects
        course.credit_source_type = "CURRICULUM_SLOT_INFERRED"
        course.credit_source_url = source_url
        course.credit_source_note = (
            f"Inferred from CENG {course.elective_group} curriculum slot metadata "
            f"({', '.join(slot_types)}: {credits} credits / {ects} ECTS); "
            "not parsed from the individual course detail page."
        )
        course.confidence = "MEDIUM"


def _slot_credit_inference_by_group(
    curriculum_items: list[CurriculumItemRecord],
) -> dict[str, tuple[str, str, str, list[str]]]:
    result: dict[str, tuple[str, str, str, list[str]]] = {}
    ceng_items = [item for item in curriculum_items if item.department_code == "CENG"]
    for group, slot_types in GROUP_TO_SLOT_TYPES.items():
        matching_items = [
            item
            for item in ceng_items
            if item.item_type in slot_types and item.credits and item.ects
        ]
        if not matching_items:
            continue
        credit_pairs = {(item.credits, item.ects) for item in matching_items}
        if len(credit_pairs) != 1:
            continue
        credits, ects = next(iter(credit_pairs))
        result[group] = (credits, ects, matching_items[0].source_url, sorted(slot_types))
    return result

