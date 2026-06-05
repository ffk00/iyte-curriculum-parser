from __future__ import annotations

from pathlib import Path
from typing import Any

from catalog_extractor.models import Department, DepartmentSource, SourceRegistry


def load_source_registry(path: Path) -> SourceRegistry:
    text = path.read_text(encoding="utf-8")
    data = _load_yaml(text)
    departments: list[Department] = []

    for department_data in data.get("departments", []):
        sources = [
            DepartmentSource(
                type=str(source.get("type", "")).strip(),
                url=str(source.get("url", "")).strip(),
                parser=str(source.get("parser", "")).strip(),
                priority=int(source.get("priority", 99)),
                source_family=str(source.get("source_family", "UNKNOWN")).strip().upper(),
                academic_year=str(source.get("academic_year", source.get("catalog_year", ""))).strip(),
                curriculum_version=str(source.get("curriculum_version", "")).strip(),
                enabled=bool(source.get("enabled", True)),
                enrichers=_parse_list(source.get("enrichers", [])),
                notes=str(source.get("notes", "")).strip(),
            )
            for source in department_data.get("sources", [])
        ]
        departments.append(
            Department(
                code=str(department_data.get("code", "")).strip().upper(),
                name=str(department_data.get("name", "")).strip(),
                faculty=str(department_data.get("faculty", "")).strip(),
                enrichers=_parse_list(department_data.get("enrichers", [])),
                sources=sources,
            )
        )

    return SourceRegistry(
        university=str(data.get("university", "IYTE")).strip().upper(),
        catalog_year=str(data.get("catalog_year", "current")).strip(),
        departments=departments,
    )


def _load_yaml(text: str) -> dict[str, Any]:
    try:
        import yaml  # type: ignore

        loaded = yaml.safe_load(text)
        return loaded or {}
    except ModuleNotFoundError:
        return _load_registry_subset(text)


def _load_registry_subset(text: str) -> dict[str, Any]:
    """Parse the limited YAML subset used by config/iyte.sources.yml."""
    data: dict[str, Any] = {"departments": []}
    current_department: dict[str, Any] | None = None
    current_source: dict[str, Any] | None = None

    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()

        if indent == 0 and ":" in line:
            key, value = line.split(":", 1)
            if key.strip() != "departments":
                data[key.strip()] = _parse_scalar(value)
            continue

        if indent == 2 and line.startswith("- "):
            current_department = {}
            current_source = None
            data["departments"].append(current_department)
            remainder = line[2:].strip()
            if remainder:
                key, value = remainder.split(":", 1)
                current_department[key.strip()] = _parse_scalar(value)
            continue

        if current_department is None:
            continue

        if indent == 4 and line == "sources:":
            current_department["sources"] = []
            current_source = None
            continue

        if indent == 4 and ":" in line:
            key, value = line.split(":", 1)
            current_department[key.strip()] = _parse_scalar(value)
            continue

        if indent == 6 and line.startswith("- "):
            current_source = {}
            current_department.setdefault("sources", []).append(current_source)
            remainder = line[2:].strip()
            if remainder:
                key, value = remainder.split(":", 1)
                current_source[key.strip()] = _parse_scalar(value)
            continue

        if indent == 8 and current_source is not None and ":" in line:
            key, value = line.split(":", 1)
            current_source[key.strip()] = _parse_scalar(value)

    return data


def _parse_scalar(value: str) -> Any:
    value = value.strip()
    if not value:
        return ""
    if value[0:1] in {"'", '"'} and value[-1:] == value[0]:
        return value[1:-1]
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    try:
        return int(value)
    except ValueError:
        return value


def _parse_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return []
