# IYTE Catalog Extraction Report

## Summary

- Sources processed: 6
- Course rows seen before merge: 93
- Courses exported: 88
- Core courses exported: 22
- Service courses exported: 18
- Elective pool courses exported: 48
- Curriculum items exported: 52
- Curriculum slots exported: 12
- Validation issues: 2

## Enrichment

- 48 elective courses missing credits/ECTS; enrichment required from course detail, UBYS, or manual overrides.
- Course detail pages checked: 5
- Course detail pages with credit/ECTS/hour metadata: 0
- Manually overridden rows: 0

## Consistency

- Course duplicate conflicts: 0
- Course master/curriculum mismatches: 0

## Provenance

- Source URL remains the page where the row was extracted.
- Detail URL is populated only when a course detail link is discovered; it does not imply the detail page was parsed.
- Output rows by source type:
  - curriculum: 140

Processed source URLs:
- https://ceng.iyte.edu.tr/education/undergraduate-program/undergraduate-curriculum/
- https://ceng.iyte.edu.tr/courses/ceng-323/
- https://ceng.iyte.edu.tr/courses/ceng-418/
- https://ceng.iyte.edu.tr/courses/ceng-463/
- https://ceng.iyte.edu.tr/courses/ceng-471/
- https://ceng.iyte.edu.tr/courses/ceng-484/

## Validation

- Errors: 0
- High severity warnings: 0
- Warnings: 2

## Issues

- **WARN COURSE_NAME_ALL_CAPS** (CENG 467): Course name appears to be all uppercase: NATURAL LANGUAGE UNDERSTANDING AND GENERATION Source: https://ceng.iyte.edu.tr/education/undergraduate-program/undergraduate-curriculum/
- **WARN ELECTIVE_COURSE_ENRICHMENT_REQUIRED**: 48 elective courses missing credits/ECTS; enrichment required from course detail, UBYS, or manual overrides. Examples: CENG 323, CENG 370, CENG 381, CENG 382, CENG 383, CENG 384, CENG 385, CENG 386, CENG 388, CENG 389, and 38 more
