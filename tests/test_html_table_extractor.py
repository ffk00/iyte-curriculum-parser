import unittest

from catalog_extractor.extractors.base import ExtractContext
from catalog_extractor.extractors.html_table import IYTEHtmlTableExtractor
from catalog_extractor.models import Department, DepartmentSource


HTML = """
<html>
  <body>
    <h3>5th Semester</h3>
    <table>
      <tr>
        <th>Depertment</th><th>Course Code</th><th>Course Name</th>
        <th>Hours</th><th>Prerequisites</th><th>Credits</th><th>ECTS</th>
      </tr>
      <tr><td></td><td></td><td></td><td></td><td></td><td>Semester Credit: 16</td><td>Total ECTS: 29</td></tr>
      <tr>
        <td>CENG</td><td><a href="/courses/ceng311">311</a></td><td>Computer Architecture</td>
        <td>(3+2)</td><td>CENG 214</td><td>4</td><td>8</td>
      </tr>
      <tr>
        <td></td><td></td><td>Technical Elective I</td>
        <td>(3+0)</td><td></td><td>3</td><td>6</td>
      </tr>
      <tr>
        <td>MATH</td><td>255</td><td>Differential Equations</td>
        <td>(4+0)</td><td></td><td>4</td><td>6</td>
      </tr>
    </table>
    <h3>Fourth Year</h3>
    <table>
      <tr><th>Course Code</th><th>Course Name</th><th>Prerequisite(s)</th></tr>
      <tr><td>CENG 421</td><td>Network Programming</td><td></td></tr>
    </table>
    <h3>Restricted Elective Courses</h3>
    <table>
      <tr><th>Course Code</th><th>Course Name</th><th>Prerequisite(s)</th></tr>
      <tr><td>CENG 323</td><td>Project Management</td><td></td></tr>
    </table>
    <h3>Technical Elective Courses</h3>
    <h4>Third Year</h4>
    <table>
      <tr><th>Course Code</th><th>Course Name</th><th>Prerequisite(s)</th></tr>
      <tr><td>CENG 370</td><td>Mainframe Computing</td><td></td></tr>
    </table>
  </body>
</html>
"""


class HtmlTableExtractorTests(unittest.TestCase):
    def test_extracts_courses_and_slots(self) -> None:
        context = ExtractContext(
            university_code="IYTE",
            catalog_year="current",
            department=Department(code="CENG", name="Computer Engineering", faculty="Engineering"),
            source=DepartmentSource(
                type="curriculum",
                url="https://ceng.iyte.edu.tr/education/undergraduate-program/undergraduate-curriculum/",
                parser="linked_curriculum_table",
                priority=2,
            ),
        )

        result = IYTEHtmlTableExtractor().extract(HTML, context)

        codes = {course.course_code for course in result.courses}
        self.assertIn("CENG 311", codes)
        self.assertIn("MATH 255", codes)
        self.assertIn("CENG 421", codes)
        self.assertIn("CENG 323", codes)
        self.assertIn("CENG 370", codes)
        self.assertEqual(
            [item.item_type for item in result.curriculum_items],
            ["COURSE", "TECHNICAL_ELECTIVE_SLOT", "COURSE"],
        )
        service = next(course for course in result.courses if course.course_code == "MATH 255")
        self.assertEqual(service.is_service_course, "true")
        restricted = next(course for course in result.courses if course.course_code == "CENG 323")
        technical = next(course for course in result.courses if course.course_code == "CENG 370")
        self.assertEqual(restricted.elective_group, "RESTRICTED_ELECTIVE")
        self.assertEqual(technical.elective_group, "TECHNICAL_ELECTIVE")


if __name__ == "__main__":
    unittest.main()
