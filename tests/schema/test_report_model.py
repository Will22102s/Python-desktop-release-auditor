"""Schema validation for the report model.

Phase 1 does not write report files; it validates the model serialization that
Phase 6 will reuse.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from tests.support.engine import run_modules
from tests.support.modules import HighFindingModule, PassingModule

from release_doctor.domain.errors import ReportError

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "schemas" / "report.schema.json"
EXAMPLE_PATH = ROOT / "docs" / "examples" / "report.example.json"


def load_schema() -> dict[str, object]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def test_checked_in_example_matches_schema() -> None:
    example = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
    jsonschema.validate(example, load_schema())


def test_evaluated_report_matches_schema(project_dir: Path) -> None:
    report = run_modules(project_dir, [HighFindingModule()])
    document = report.as_dict()
    jsonschema.validate(document, load_schema())
    assert document["schema_version"] == "1.0"
    assert document["findings"][0]["finding_id"] == "F-0001"


def test_passing_report_matches_schema(project_dir: Path) -> None:
    report = run_modules(project_dir, [PassingModule()])
    jsonschema.validate(report.as_dict(), load_schema())


def test_unevaluated_report_cannot_serialize(project_dir: Path) -> None:
    report = run_modules(project_dir, [])
    with pytest.raises(ReportError):
        report.as_dict()
