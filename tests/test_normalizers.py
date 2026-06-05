import unittest

from catalog_extractor.normalizers.course import detect_slot_type, normalize_course_code, normalize_credits, normalize_hours


class NormalizerTests(unittest.TestCase):
    def test_normalize_course_code(self) -> None:
        self.assertEqual(normalize_course_code("CENG112"), "CENG 112")
        self.assertEqual(normalize_course_code("math 255"), "MATH 255")
        self.assertEqual(normalize_course_code("EE-342"), "EE 342")

    def test_normalize_credits(self) -> None:
        self.assertEqual(normalize_credits("3"), "3")
        self.assertEqual(normalize_credits("(3+0) 3"), "3")
        self.assertEqual(normalize_credits("Kredisiz"), "NC")
        self.assertEqual(normalize_credits("NC"), "NC")

    def test_normalize_hours(self) -> None:
        self.assertEqual(normalize_hours("(3+2)"), "(3+2)")
        self.assertEqual(normalize_hours("(3-0) 3"), "(3+0)")

    def test_detect_slot_type(self) -> None:
        self.assertEqual(detect_slot_type("Technical Elective I"), "TECHNICAL_ELECTIVE_SLOT")
        self.assertEqual(detect_slot_type("Restricted Elective"), "LIMITED_ELECTIVE_SLOT")
        self.assertEqual(detect_slot_type("Non-Technical Elective"), "NON_TECH_ELECTIVE_SLOT")
        self.assertEqual(detect_slot_type("Data Structures"), "")


if __name__ == "__main__":
    unittest.main()

