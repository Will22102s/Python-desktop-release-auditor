"""Report writer tests: schema, parity, escaping, redaction, and output policy."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import jsonschema
import pytest
from tests.support.engine import run_modules
from tests.support.modules import HighFindingModule, InfoModule, SkippedModule

from release_doctor.domain.errors import InputError, ReportError
from release_doctor.reporting.html_report import render_html
from release_doctor.reporting.json_report import render_json
from release_doctor.reporting.markdown_report import render_markdown
from release_doctor.reporting.output import write_report_files

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = json.loads((ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8"))
_SECRET = "sk-proj-FAKE000000000000000000000000000000000000000000"


def build_report(project_dir: Path):
    return run_modules(
        project_dir,
        [HighFindingModule(), InfoModule(), SkippedModule()],
    )


def test_json_report_is_deterministic_and_schema_valid(project_dir: Path) -> None:
    report = build_report(project_dir)
    first = render_json(report)
    second = render_json(report)
    assert first == second
    document = json.loads(first)
    jsonschema.validate(document, SCHEMA)
    assert document["summary"]["findings_total"] == len(document["findings"])
    assert document["summary"]["checks_total"] == len(document["checks"])


def test_json_report_redacts_dynamic_text(project_dir: Path) -> None:
    report = build_report(project_dir)
    finding = replace(report.findings[0], description=f"Leaked value: {_SECRET}")
    report = replace(report, findings=(finding, *report.findings[1:]))
    payload = render_json(report)
    assert _SECRET not in payload
    assert "[REDACTED" in payload


def test_markdown_checklist_contains_findings_and_coverage(project_dir: Path) -> None:
    report = build_report(project_dir)
    markdown = render_markdown(report)
    assert "# Release Auditor Checklist" in markdown
    assert "## Release checklist" in markdown
    assert "## Coverage" in markdown
    for finding in report.findings:
        assert finding.finding_id in markdown
        assert finding.rule_id in markdown
        assert finding.severity.value in markdown
    assert "Skipped checks are coverage gaps, not passes." in markdown
    assert "INPUT_NOT_PROVIDED" in markdown
    assert "TST-007" in markdown


def test_markdown_redacts_dynamic_text(project_dir: Path) -> None:
    report = build_report(project_dir)
    finding = replace(report.findings[0], impact=f"Leaked value: {_SECRET}")
    report = replace(report, findings=(finding, *report.findings[1:]))
    markdown = render_markdown(report)
    assert _SECRET not in markdown
    assert "[REDACTED" in markdown


def test_markdown_escapes_raw_html(project_dir: Path) -> None:
    report = build_report(project_dir)
    finding = replace(report.findings[0], title="<script>alert('x')</script>")
    report = replace(report, findings=(finding, *report.findings[1:]))
    markdown = render_markdown(report)
    assert "<script>" not in markdown
    assert "&lt;script&gt;" in markdown


def test_html_report_is_self_contained_and_escaped(project_dir: Path) -> None:
    report = build_report(project_dir)
    finding = replace(
        report.findings[0],
        title="<script>alert('x')</script>",
        description='<img src="https://example.invalid/x.png">',
    )
    report = replace(
        report,
        findings=(finding, *report.findings[1:]),
        project=replace(report.project, name="<b>Project</b>"),
    )
    document = render_html(report)
    assert "<script>" not in document
    assert "<b>Project</b>" not in document
    assert "&lt;script&gt;" in document
    assert "&lt;b&gt;Project&lt;/b&gt;" in document
    assert "Content-Security-Policy" in document
    assert "<link" not in document.lower()
    assert "<img src=" not in document.lower()
    assert "&lt;img src=" in document


def test_html_redacts_dynamic_text(project_dir: Path) -> None:
    report = build_report(project_dir)
    finding = replace(report.findings[0], recommendation=f"Remove {_SECRET}")
    report = replace(report, findings=(finding, *report.findings[1:]))
    document = render_html(report)
    assert _SECRET not in document
    assert "[REDACTED" in document


def test_all_formats_agree_on_findings(project_dir: Path) -> None:
    report = build_report(project_dir)
    document = json.loads(render_json(report))
    markdown = render_markdown(report)
    html = render_html(report)

    assert document["summary"]["findings_total"] == len(report.findings)
    for finding in document["findings"]:
        for rendered in (markdown, html):
            assert finding["finding_id"] in rendered
            assert finding["rule_id"] in rendered
            assert finding["title"] in rendered
    for finding in report.findings:
        assert finding.finding_id in markdown
        assert finding.finding_id in html


def test_all_formats_agree_on_counts(project_dir: Path) -> None:
    report = build_report(project_dir)
    document = json.loads(render_json(report))
    markdown = render_markdown(report)
    html = render_html(report)

    summary = document["summary"]
    assert f"| Findings | {summary['findings_total']} |" in markdown
    assert f"| Checks | {summary['checks_total']} |" in markdown
    for severity, count in summary["severity_counts"].items():
        assert f"| {severity} | {count} |" in markdown
        assert f"<td>{severity}</td><td>{count}</td>" in html
    for status, count in summary["status_counts"].items():
        assert f"| {status} | {count} |" in markdown
        assert f"<td>{status}</td><td>{count}</td>" in html


def test_writers_require_an_evaluated_report(project_dir: Path) -> None:
    report = run_modules(project_dir, [])
    with pytest.raises(ReportError):
        render_json(report)
    with pytest.raises(ReportError):
        render_markdown(report)
    with pytest.raises(ReportError):
        render_html(report)


def test_output_refuses_to_overwrite_without_force(project_dir: Path, tmp_path: Path) -> None:
    report = build_report(project_dir)
    output = tmp_path / "out"
    first = write_report_files(report, output, ("json", "markdown"), force=False)
    assert set(first) == {"json", "markdown"}
    with pytest.raises(InputError, match="refusing to overwrite"):
        write_report_files(report, output, ("json",), force=False)


def test_output_force_overwrites(project_dir: Path, tmp_path: Path) -> None:
    report = build_report(project_dir)
    output = tmp_path / "out"
    write_report_files(report, output, ("json",), force=False)
    written = write_report_files(report, output, ("json",), force=True)
    assert written["json"].is_file()
