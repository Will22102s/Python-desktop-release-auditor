"""Markdown release-checklist writer.

The checklist is a human rendering of the same evaluated ``DoctorReport`` used by
the JSON writer. It never recomputes findings, counts, readiness, or policy.
"""

from __future__ import annotations

from release_doctor.domain.enums import CheckStatus, FindingStatus, Severity
from release_doctor.domain.errors import ReportError
from release_doctor.domain.models import CheckResult, DoctorReport, Finding
from release_doctor.io.redaction import PatternRedactor, Redactor


def render_markdown(report: DoctorReport, *, redactor: Redactor | None = None) -> str:
    """Render a deterministic Markdown release checklist."""
    active = redactor or PatternRedactor()
    if report.readiness is None or report.policy is None:
        raise ReportError("report is not evaluated; readiness and policy are required")

    lines: list[str] = []
    name = _text(report.project.name or "unknown project", active)
    lines.append(f"# Release Auditor Checklist — {name}")
    lines.append("")
    lines.append(
        "> Static audit only. This checklist is not a clean-machine validation and does "
        "not prove runtime compatibility."
    )
    lines.append("")

    lines.append("## Result")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("|---|---|")
    lines.append(f"| Project | {_cell(name, active)} |")
    lines.append(f"| Target | {_cell(report.target.id, active)} |")
    lines.append(f"| Host | {_cell(f'{report.host.os.value}/{report.host.arch}', active)} |")
    lines.append(f"| Engine | {_cell(report.audit.engine_status.value, active)} |")
    lines.append(f"| Completeness | {_cell(report.completeness.status.value, active)} |")
    lines.append(f"| Readiness | {_cell(report.readiness.status.value, active)} |")
    lines.append(f"| Policy | {_cell(report.policy.result.value, active)} |")
    lines.append(f"| Fail on | {_cell(report.policy.fail_on.value, active)} |")
    lines.append(f"| Findings | {report.summary.findings_total} |")
    lines.append(f"| Checks | {report.summary.checks_total} |")
    lines.append("")

    lines.append("## Summary")
    lines.append("")
    lines.append("| Severity | Findings |")
    lines.append("|---|---:|")
    for severity in Severity.ordered():
        lines.append(f"| {severity.value} | {report.summary.severity_counts.get(severity, 0)} |")
    lines.append("")
    lines.append("| Check status | Count |")
    lines.append("|---|---:|")
    for status in CheckStatus:
        lines.append(f"| {status.value} | {report.summary.status_counts.get(status, 0)} |")
    lines.append("")

    lines.append("## Release checklist")
    lines.append("")
    if report.findings:
        for finding in report.findings:
            lines.extend(_render_finding(finding, active))
    else:
        lines.append("- [x] No findings were reported.")
        lines.append("")

    lines.append("## Coverage")
    lines.append("")
    if report.completeness.skipped_checks:
        lines.append("Skipped checks are coverage gaps, not passes.")
        lines.append("")
        for skipped in report.completeness.skipped_checks:
            lines.append(
                f"- [ ] `{_text(skipped.check_id, active)}` — "
                f"{_text(skipped.reason.value, active)}: {_text(skipped.detail, active)}"
            )
        lines.append("")
    if report.completeness.errors:
        lines.append("Operational errors:")
        lines.append("")
        for error in report.completeness.errors:
            module = f" ({error.module_id})" if error.module_id else ""
            lines.append(
                f"- [ ] `{_text(error.code, active)}`{module}: {_text(error.message, active)}"
            )
        lines.append("")
    if report.readiness.coverage_gaps:
        lines.append("Readiness coverage gaps:")
        lines.append("")
        for gap in report.readiness.coverage_gaps:
            lines.append(f"- {_text(gap, active)}")
        lines.append("")
    if not (
        report.completeness.skipped_checks
        or report.completeness.errors
        or report.readiness.coverage_gaps
    ):
        lines.append("- No coverage gaps were recorded.")
        lines.append("")

    lines.append("## Checks")
    lines.append("")
    lines.append("| Check | Module | Status | Skip reason | Detail |")
    lines.append("|---|---|---|---|---|")
    for check in report.checks:
        lines.append(_render_check_row(check, active))
    lines.append("")

    if report.artifacts is not None:
        lines.append("## Artifact")
        lines.append("")
        lines.append("| Field | Value |")
        lines.append("|---|---|")
        lines.append(f"| Release root | {_cell(report.artifacts.release_root, active)} |")
        lines.append(f"| Manifest | {_cell(report.artifacts.manifest_path, active)} |")
        lines.append(f"| Files | {report.artifacts.file_count} |")
        lines.append(f"| Total bytes | {report.artifacts.total_bytes} |")
        lines.append("")

    lines.append("## Policy")
    lines.append("")
    lines.append(f"- Result: **{_text(report.policy.result.value, active)}**")
    lines.append(f"- Fail on: {_text(report.policy.fail_on.value, active)}")
    lines.append("- Allow incomplete: " + ("yes" if report.policy.allow_incomplete else "no"))
    lines.append(
        "- Required checks: "
        + (", ".join(_text(item, active) for item in report.policy.required_checks) or "none")
    )
    if report.policy.blocking_finding_ids:
        lines.append(
            "- Blocking findings: "
            + ", ".join(_text(item, active) for item in report.policy.blocking_finding_ids)
        )
    for reason in report.policy.reasons:
        lines.append(f"- Reason: {_text(reason, active)}")
    lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(
        "Generated by Python Desktop Release Auditor. Findings are evidence-backed but a "
        "static audit cannot guarantee clean-machine behavior."
    )
    lines.append("")
    return "\n".join(lines)


def _render_finding(finding: Finding, redactor: Redactor) -> list[str]:
    box = "x" if finding.status is FindingStatus.INFO else " "
    title = _text(finding.title, redactor)
    location = f" — `{_text(finding.file, redactor)}`" if finding.file else ""
    lines = [
        f"- [{box}] **{finding.severity.value}** `{finding.rule_id}` "
        f"({finding.finding_id}) {title}{location}",
        "",
        f"  Status: {finding.status.value}; confidence: {finding.confidence.value}; "
        f"category: {finding.category.value}.",
        "",
        f"  {_text(finding.description, redactor)}",
        "",
        f"  **Impact:** {_text(finding.impact, redactor)}",
        "",
        f"  **Recommendation:** {_text(finding.recommendation, redactor)}",
        "",
    ]
    if finding.evidence:
        lines.append("  Evidence:")
        lines.append("")
        for evidence in finding.evidence:
            marker = " (redacted)" if evidence.redacted else ""
            lines.append(
                f"  - `{_text(evidence.kind, redactor)}`{marker}: "
                f"{_text(evidence.summary, redactor)}"
            )
        lines.append("")
    if finding.references:
        lines.append(
            "  References: " + ", ".join(_text(item, redactor) for item in finding.references)
        )
        lines.append("")
    return lines


def _render_check_row(check: CheckResult, redactor: Redactor) -> str:
    skip = "" if check.skip_reason is None else check.skip_reason.value
    detail = "" if check.detail is None else check.detail
    return (
        f"| `{_cell(check.check_id, redactor)}` "
        f"| {_cell(check.module_id, redactor)} "
        f"| {_cell(check.status.value, redactor)} "
        f"| {_cell(skip, redactor)} "
        f"| {_cell(detail, redactor)} |"
    )


def _text(value: str, redactor: Redactor) -> str:
    collapsed = " ".join(redactor.redact(value).split())
    return collapsed.replace("<", "&lt;").replace(">", "&gt;")


def _cell(value: str, redactor: Redactor) -> str:
    return _text(value, redactor).replace("|", "\\|")
