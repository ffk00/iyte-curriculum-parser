import csv
import shutil
import unittest
from pathlib import Path

from catalog_extractor.models import COURSE_FIELDS, CURRICULUM_ITEM_FIELDS, SOURCE_FIELDS
from catalog_extractor.validators import validate_csv_round_trip


class CsvValidationTests(unittest.TestCase):
    def test_valid_csv_files_round_trip(self) -> None:
        with workspace_temp_dir() as tmp:
            output_dir = Path(tmp)
            self._write_csv(output_dir / "iyte_courses.csv", COURSE_FIELDS)
            self._write_csv(output_dir / "iyte_curriculum_items.csv", CURRICULUM_ITEM_FIELDS)
            self._write_csv(output_dir / "iyte_course_sources.csv", SOURCE_FIELDS)

            issues = validate_csv_round_trip(output_dir)

        self.assertEqual(issues, [])

    def test_extra_unheaded_field_is_reported(self) -> None:
        with workspace_temp_dir() as tmp:
            output_dir = Path(tmp)
            self._write_csv(output_dir / "iyte_curriculum_items.csv", CURRICULUM_ITEM_FIELDS)
            self._write_csv(output_dir / "iyte_course_sources.csv", SOURCE_FIELDS)
            (output_dir / "iyte_courses.csv").write_text(
                ",".join(COURSE_FIELDS) + "\n" + ",".join(["value"] * (len(COURSE_FIELDS) + 1)) + "\n",
                encoding="utf-8",
            )

            issues = validate_csv_round_trip(output_dir)

        self.assertTrue(any(issue.code == "CSV_ROW_EXTRA_FIELDS" for issue in issues))

    def _write_csv(self, path: Path, fields: list[str]) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerow({field: "" for field in fields})

class workspace_temp_dir:
    def __enter__(self) -> str:
        root = Path.cwd() / ".test-tmp"
        root.mkdir(exist_ok=True)
        self.path = root / f"case-{id(self)}"
        shutil.rmtree(self.path, ignore_errors=True)
        self.path.mkdir()
        return str(self.path)

    def __exit__(self, exc_type, exc, tb) -> None:
        shutil.rmtree(self.path, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
