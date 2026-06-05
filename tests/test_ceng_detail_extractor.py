import unittest

from catalog_extractor.extractors.base import ExtractContext
from catalog_extractor.extractors.ceng_detail import CengCourseDetailExtractor
from catalog_extractor.models import Department, DepartmentSource


class CengDetailExtractorTests(unittest.TestCase):
    def test_detail_without_credit_metadata_does_not_fabricate_values(self) -> None:
        result = CengCourseDetailExtractor().extract(
            """
            <html><body>
              <h1>CENG 463</h1>
              <h2>Introduction to Machine Learning</h2>
              <p>Course Objectives</p>
            </body></html>
            """,
            self._context("https://ceng.iyte.edu.tr/courses/ceng-463/"),
        )

        self.assertEqual(len(result.courses), 1)
        course = result.courses[0]
        self.assertEqual(course.course_code, "CENG 463")
        self.assertEqual(course.course_name_en, "Introduction to Machine Learning")
        self.assertEqual(course.credits, "")
        self.assertEqual(course.ects, "")
        self.assertEqual(course.hours, "")
        self.assertEqual(course.credit_source_type, "UNKNOWN")
        self.assertEqual(course.confidence, "LOW")
        self.assertIn("not exposed", course.notes)

    def test_detail_with_labeled_metadata_extracts_values(self) -> None:
        result = CengCourseDetailExtractor().extract(
            """
            <html><body>
              <h1>CENG 999</h1>
              <h2>Example Elective</h2>
              <p>Hours: (3+0) Credits: 3 ECTS: 6</p>
            </body></html>
            """,
            self._context("https://ceng.iyte.edu.tr/courses/ceng-999/"),
        )

        course = result.courses[0]
        self.assertEqual(course.hours, "(3+0)")
        self.assertEqual(course.credits, "3")
        self.assertEqual(course.ects, "6")
        self.assertEqual(course.credit_source_type, "DIRECT_COURSE_DETAIL")

    def _context(self, url: str) -> ExtractContext:
        return ExtractContext(
            university_code="IYTE",
            catalog_year="current",
            department=Department(code="CENG", name="Computer Engineering", faculty="Engineering"),
            source=DepartmentSource(type="course_detail", url=url, parser="ceng_course_detail", priority=4),
        )


if __name__ == "__main__":
    unittest.main()
