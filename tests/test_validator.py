import unittest

from catalog_extractor.models import CourseRecord, CurriculumItemRecord
from catalog_extractor.validators import validate_catalog


class ValidatorTests(unittest.TestCase):
    def test_curriculum_course_must_reference_real_course(self) -> None:
        issues = validate_catalog(
            courses=[],
            curriculum_items=[
                CurriculumItemRecord(
                    university_code="IYTE",
                    department_code="CENG",
                    catalog_year="current",
                    semester="1",
                    item_type="COURSE",
                    course_code="CENG 111",
                    source_url="https://example.test",
                )
            ],
        )

        self.assertTrue(any(issue.code == "CURRICULUM_COURSE_NOT_FOUND" for issue in issues))

    def test_duplicate_conflicting_credits_are_reported(self) -> None:
        courses = [
            CourseRecord(
                university_code="IYTE",
                course_code="CENG 111",
                course_name_en="Concepts in Computer Engineering",
                credits="3",
                source_url="https://example.test/a",
            ),
            CourseRecord(
                university_code="IYTE",
                course_code="CENG 111",
                course_name_en="Concepts in Computer Engineering",
                credits="4",
                source_url="https://example.test/b",
            ),
        ]

        issues = validate_catalog(courses, [])

        self.assertTrue(any(issue.code == "COURSE_CONFLICT" for issue in issues))

    def test_zero_and_nc_credits_are_equivalent_for_conflicts(self) -> None:
        courses = [
            CourseRecord(
                university_code="IYTE",
                course_code="HIST 201",
                course_name_en="Principles of Ataturk I",
                credits="0",
                ects="2",
                source_url="https://example.test/a",
            ),
            CourseRecord(
                university_code="IYTE",
                course_code="HIST 201",
                course_name_en="Principles of Ataturk I",
                credits="NC",
                ects="2",
                source_url="https://example.test/b",
            ),
        ]

        issues = validate_catalog(courses, [])

        self.assertFalse(any(issue.code == "COURSE_CONFLICT" for issue in issues))

    def test_curriculum_course_mismatch_against_exported_master_is_reported(self) -> None:
        courses = [
            CourseRecord(
                university_code="IYTE",
                course_code="CENG 213",
                course_name_en="Theory of Computation",
                credits="4",
                ects="5",
                source_url="https://example.test/curriculum",
            )
        ]
        curriculum_items = [
            CurriculumItemRecord(
                university_code="IYTE",
                department_code="CENG",
                catalog_year="current",
                semester="3",
                item_type="COURSE",
                course_code="CENG 213",
                credits="3",
                ects="5",
                source_url="https://example.test/curriculum",
            )
        ]

        issues = validate_catalog(courses, curriculum_items)

        self.assertTrue(any(issue.code == "CURRICULUM_COURSE_MASTER_MISMATCH" for issue in issues))

    def test_elective_pool_missing_credits_is_warning_not_error(self) -> None:
        issues = validate_catalog(
            courses=[
                CourseRecord(
                    university_code="IYTE",
                    course_code="CENG 421",
                    course_name_en="Network Programming",
                    owning_department_code="CENG",
                    course_type="ELECTIVE",
                    source_url="https://example.test/curriculum",
                    confidence="MEDIUM",
                )
            ],
            curriculum_items=[],
        )

        enrichment_issues = [issue for issue in issues if issue.code == "ELECTIVE_COURSE_ENRICHMENT_REQUIRED"]
        self.assertEqual(len(enrichment_issues), 1)
        self.assertEqual(enrichment_issues[0].severity, "WARN")

    def test_slot_inferred_credit_is_reported(self) -> None:
        issues = validate_catalog(
            courses=[
                CourseRecord(
                    university_code="IYTE",
                    course_code="CENG 323",
                    course_name_en="Project Management",
                    credits="3",
                    ects="6",
                    credit_source_type="CURRICULUM_SLOT_INFERRED",
                    credit_source_url="https://example.test/curriculum",
                    owning_department_code="CENG",
                    course_type="ELECTIVE",
                    source_url="https://example.test/curriculum",
                    confidence="MEDIUM",
                )
            ],
            curriculum_items=[],
        )

        self.assertTrue(any(issue.code == "ELECTIVE_CREDIT_SLOT_INFERRED" for issue in issues))

    def test_all_caps_course_name_is_cosmetic_warning(self) -> None:
        issues = validate_catalog(
            courses=[
                CourseRecord(
                    university_code="IYTE",
                    course_code="CENG 467",
                    course_name_en="NATURAL LANGUAGE UNDERSTANDING AND GENERATION",
                    credits="3",
                    ects="6",
                    course_type="ELECTIVE",
                    source_url="https://example.test/curriculum",
                )
            ],
            curriculum_items=[],
        )

        self.assertTrue(any(issue.code == "COURSE_NAME_ALL_CAPS" for issue in issues))


if __name__ == "__main__":
    unittest.main()
