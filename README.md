# iyte-course-catalog-extractor

Standalone developer-side tooling for extracting and validating IYTE undergraduate
course catalog data.

The main transfer management system should not scrape IYTE pages at runtime. This
tool runs offline or during development, then exports reviewed reference files
that can be imported as seed data.

## First milestone

- Config-driven source registry in `config/iyte.sources.yml`
- Cached source fetching
- One working HTML table extractor for the CENG undergraduate curriculum page
- Course code, credit, ECTS, and elective-slot normalization
- Validation with warnings and conflict reporting
- CSV exports:
  - `output/iyte_courses.csv`
  - `output/iyte_curriculum_items.csv`
  - `output/iyte_course_sources.csv`
- Markdown report:
  - `output/catalog_report.md`
- Optional SQL seed export

## Quick start

```powershell
python -m catalog_extractor.cli run --config config/iyte.sources.yml --output-dir output
```

Use cached pages only:

```powershell
python -m catalog_extractor.cli run --offline
```

Limit extraction to one department:

```powershell
python -m catalog_extractor.cli run --department CENG
```

Emit SQL as well as CSV:

```powershell
python -m catalog_extractor.cli run --emit-sql
```

## Design notes

The extractor separates real courses from curriculum requirement slots.

Real courses are exported to `iyte_courses.csv`, for example:

- `CENG 112` - Data Structures
- `MATH 255` - Differential Equations
- `EE 342` - Digital System Design

Curriculum requirement slots are exported to `iyte_curriculum_items.csv`, for
example:

- Technical Elective I
- Limited Elective II
- Non-Technical Elective
- Departmental Elective

`detail_url` is optional in v1. `source_url` is required for every extracted row.

Credit metadata has its own provenance:

- `DIRECT_COURSE_ROW`: parsed from a row for that real course.
- `DIRECT_COURSE_DETAIL`: parsed from that course's detail page.
- `CURRICULUM_SLOT_INFERRED`: inferred from matching curriculum elective slot metadata.
- `MANUAL_OVERRIDE`: supplied by a manual override file.
- `UNKNOWN`: no reliable credit source is known.

For example, CENG elective-pool courses may receive `3` credits and `6` ECTS
from CENG restricted/technical elective slot metadata. These values are useful
candidate data, but they are not direct course-detail metadata and should remain
reviewable in downstream import workflows.

Department-specific enrichment is opt-in through the department `enrichers`
config field. The CENG slot inference lives in a CENG-specific enricher, not in
the common normalizer, so future EEE/ME sources do not inherit it unless
explicitly configured.

When source structure supports it, elective-pool rows also include
`elective_group`, for example `RESTRICTED_ELECTIVE` or `TECHNICAL_ELECTIVE`.

## Source priority

The IYTE source hierarchy is:

1. UBYS / AKTS course catalog
2. Department undergraduate curriculum pages
3. Department course detail and elective-list pages
4. Manual override CSV files

v1 starts with department curriculum pages because they are easier to parse and
are enough to build the first searchable course dropdown seed data.

## Manual overrides

Optional override files can be placed under `data/manual_overrides/`.

`iyte_courses.csv` rows are matched by `course_code`; any non-empty field in the
override replaces the extracted value.

`iyte_curriculum_items.csv` rows are matched by:

```text
department_code,catalog_year,semester,item_type,course_code,slot_name_en
```

Use overrides for known corrections, not for hiding parser bugs. Ambiguous or
conflicting extracted rows should still appear in `catalog_report.md`.

## Development

Run tests:

```powershell
python -m unittest discover -s tests
```

The implementation intentionally uses the Python standard library only. If
`PyYAML` is installed, it is used for config loading; otherwise a small fallback
loader supports the source registry shape used in this repository.
