import unittest
from pathlib import Path

from catalog_extractor.config import load_source_registry


class ConfigTests(unittest.TestCase):
    def test_load_registry_with_fallback_parser(self) -> None:
        registry = load_source_registry(Path("config/iyte.sources.yml"))

        self.assertEqual(registry.university, "IYTE")
        self.assertGreaterEqual(len(registry.departments), 4)
        ceng = next(dept for dept in registry.departments if dept.code == "CENG")
        self.assertEqual(ceng.sources[0].parser, "linked_curriculum_table")
        self.assertTrue(ceng.sources[0].enabled)


if __name__ == "__main__":
    unittest.main()

