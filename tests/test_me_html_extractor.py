import unittest

from catalog_extractor.extractors.base import ExtractContext
from catalog_extractor.extractors.me_html import MEHtmlExtractor
from catalog_extractor.models import Department, DepartmentSource


HTML = """
<html><body>
  <span>7. semester course plan</span>
  <table>
    <tr><td>Course Code</td><td>Course Name</td><td>Credit(T+A)</td><td>Prerequisite</td><td>ECTS</td></tr>
    <tr><td>ME401</td><td>ENGINEERING ECONOMICS AND DESIGN</td><td>(3+2)4</td><td></td><td>6</td></tr>
    <tr><td></td><td>TECHNICAL ELECTIVE COURSE</td><td>(3+0)3</td><td></td><td>5</td></tr>
    <tr><td></td><td></td><td></td><td>Total ECTS</td><td>30</td></tr>
  </table>
  <h4>ME 421 Hvac Equipment (3-0)3 ECTS:5</h4>
  <p>Equipment descriptions.</p>
  <h4>ME 401 Engineering Economics and Design (2-0)2 ECTS:4</h4>
  <h4>ME 300 Machining Internship (0-0)0 ECTS:7</h4>
</body></html>
"""


class MEHtmlExtractorTests(unittest.TestCase):
    def test_extracts_me_table_courses_slots_and_heading_courses(self) -> None:
        result = MEHtmlExtractor().extract(HTML, self._context())

        by_code = {course.course_code: course for course in result.courses}
        self.assertEqual(by_code["ME 401"].credits, "4")
        self.assertEqual(by_code["ME 401"].ects, "6")
        self.assertEqual(by_code["ME 401"].hours, "(3+2)")
        self.assertEqual(by_code["ME 401"].credit_source_type, "DIRECT_COURSE_ROW")
        self.assertEqual(by_code["ME 421"].course_name_en, "Hvac Equipment")
        self.assertEqual(by_code["ME 421"].course_type, "ELECTIVE")
        self.assertEqual(by_code["ME 421"].credit_source_type, "DIRECT_COURSE_DETAIL")
        self.assertEqual(by_code["ME 401"].credits, "4")
        self.assertEqual(by_code["ME 401"].credit_source_type, "DIRECT_COURSE_ROW")

        slots = [item for item in result.curriculum_items if item.item_type != "COURSE"]
        self.assertEqual(len(slots), 1)
        self.assertEqual(slots[0].item_type, "TECHNICAL_ELECTIVE_SLOT")
        self.assertEqual(slots[0].credits, "3")
        self.assertEqual(slots[0].ects, "5")

    def _context(self) -> ExtractContext:
        return ExtractContext(
            university_code="IYTE",
            catalog_year="current",
            department=Department(code="ME", name="Mechanical Engineering", faculty="Engineering"),
            source=DepartmentSource(
                type="curriculum",
                url="https://me.iyte.edu.tr/en/current-undergraduate-curriculum_v1/",
                parser="me_html_curriculum",
                priority=2,
            ),
        )


if __name__ == "__main__":
    unittest.main()
