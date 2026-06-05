import unittest

from catalog_extractor.models import Department, SourceRegistry
from catalog_extractor.models import CourseRecord, CurriculumItemRecord
from catalog_extractor.pipeline import apply_configured_enrichers


class CreditInferenceTests(unittest.TestCase):
    def test_ceng_electives_receive_slot_inferred_credit_metadata(self) -> None:
        courses = [
            CourseRecord(
                university_code="IYTE",
                course_code="CENG 323",
                course_name_en="Project Management",
                owning_department_code="CENG",
                course_type="ELECTIVE",
                elective_group="RESTRICTED_ELECTIVE",
                detail_url="https://ceng.iyte.edu.tr/courses/ceng-323/",
                source_url="https://ceng.iyte.edu.tr/education/undergraduate-program/undergraduate-curriculum/",
                confidence="MEDIUM",
            )
        ]
        curriculum_items = [
            CurriculumItemRecord(
                university_code="IYTE",
                department_code="CENG",
                catalog_year="current",
                semester="5",
                item_type="LIMITED_ELECTIVE_SLOT",
                slot_name_en="Restricted Elective",
                credits="3",
                ects="6",
                source_url="https://ceng.iyte.edu.tr/education/undergraduate-program/undergraduate-curriculum/",
            ),
            CurriculumItemRecord(
                university_code="IYTE",
                department_code="CENG",
                catalog_year="current",
                semester="6",
                item_type="TECHNICAL_ELECTIVE_SLOT",
                slot_name_en="Technical Elective II",
                credits="3",
                ects="6",
                source_url="https://ceng.iyte.edu.tr/education/undergraduate-program/undergraduate-curriculum/",
            ),
        ]

        registry = SourceRegistry(
            university="IYTE",
            catalog_year="current",
            departments=[Department(code="CENG", name="Computer Engineering", faculty="Engineering", enrichers=["ceng_slot_credit_inference"])],
        )

        apply_configured_enrichers(registry, "", courses, curriculum_items)

        self.assertEqual(courses[0].credits, "3")
        self.assertEqual(courses[0].ects, "6")
        self.assertEqual(courses[0].hours, "")
        self.assertEqual(courses[0].credit_source_type, "CURRICULUM_SLOT_INFERRED")
        self.assertEqual(courses[0].credit_source_url, curriculum_items[0].source_url)
        self.assertEqual(courses[0].confidence, "MEDIUM")

    def test_non_ceng_department_does_not_run_ceng_inference_without_config(self) -> None:
        courses = [
            CourseRecord(
                university_code="IYTE",
                course_code="EE 311",
                course_name_en="Digital Electronics",
                owning_department_code="EE",
                course_type="ELECTIVE",
                elective_group="TECHNICAL_ELECTIVE",
                source_url="https://example.test/ee",
                confidence="MEDIUM",
            )
        ]
        curriculum_items = [
            CurriculumItemRecord(
                university_code="IYTE",
                department_code="EE",
                catalog_year="current",
                semester="7",
                item_type="TECHNICAL_ELECTIVE_SLOT",
                slot_name_en="Electrical Engineering Elective",
                credits="3",
                ects="6",
                source_url="https://example.test/ee",
            )
        ]
        registry = SourceRegistry(
            university="IYTE",
            catalog_year="current",
            departments=[Department(code="EE", name="Electrical and Electronics Engineering", faculty="Engineering")],
        )

        apply_configured_enrichers(registry, "", courses, curriculum_items)

        self.assertEqual(courses[0].credits, "")
        self.assertEqual(courses[0].ects, "")
        self.assertEqual(courses[0].credit_source_type, "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
