import unittest

from catalog_extractor.models import CourseRecord, CurriculumItemRecord
from catalog_extractor.pipeline import apply_curriculum_slot_credit_inference


class CreditInferenceTests(unittest.TestCase):
    def test_ceng_electives_receive_slot_inferred_credit_metadata(self) -> None:
        courses = [
            CourseRecord(
                university_code="IYTE",
                course_code="CENG 323",
                course_name_en="Project Management",
                owning_department_code="CENG",
                course_type="ELECTIVE",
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

        apply_curriculum_slot_credit_inference(courses, curriculum_items)

        self.assertEqual(courses[0].credits, "3")
        self.assertEqual(courses[0].ects, "6")
        self.assertEqual(courses[0].hours, "")
        self.assertEqual(courses[0].credit_source_type, "CURRICULUM_SLOT_INFERRED")
        self.assertEqual(courses[0].credit_source_url, curriculum_items[0].source_url)
        self.assertEqual(courses[0].confidence, "MEDIUM")


if __name__ == "__main__":
    unittest.main()
