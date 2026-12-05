"""Self-contained HTML executive-report writer.

The report is a static rendering of the evaluated ``DoctorReport``. It uses only
inline CSS, escapes every dynamic value, and references no external scripts,
stylesheets, images, or fonts.
"""

from __future__ import annotations

import html

from release_doctor.domain.enums import CheckStatus, Severity
from release_doctor.domain.errors import ReportError
from release_doctor.domain.models import CheckResult, DoctorReport, Finding
from release_doctor.io.redaction import PatternRedactor, Redactor

_STYLE = """
:root { color-scheme: light dark; }
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 2rem;
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
  line-height: 1.5;
  color: #1f2328;
  background: #ffffff;
}
main { max-width: 1100px; margin: 0 auto; }
h1, h2, h3 { line-height: 1.2; }
h1 { margin: 0 0 0.25rem; font-size: 1.8rem; }
h2 { margin-top: 2rem; border-bottom: 1px solid #d0d7de; padding-bottom: 0.35rem; }
h3 { margin-top: 1.5rem; }
.subtitle { color: #57606a; margin: 0 0 1.5rem; }
.notice {
  border-left: 4px solid #9a6700;
  background: #fff8c5;
  padding: 0.75rem 1rem;
  margin: 1rem 0;
}
.result {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0.75rem;
}
.card { border: 1px solid #d0d7de; border-radius: 8px; padding: 0.75rem 1rem; }
.card .label {
  color: #57606a;
  font-size: 0.8rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.card .value { font-size: 1.1rem; font-weight: 600; }
table { width: 100%; border-collapse: collapse; margin: 0.75rem 0 1.25rem; }
th, td {
  border: 1px solid #d0d7de;
  padding: 0.4rem 0.55rem;
  text-align: left;
  vertical-align: top;
}
th { background: #f6f8fa; }
code { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.9em; }
.finding { border: 1px solid #d0d7de; border-radius: 8px; padding: 1rem; margin: 1rem 0; }
.finding h3 { margin-top: 0; }
.badge {
  display: inline-block;
  border-radius: 999px;
  padding: 0.1rem 0.55rem;
  font-size: 0.78rem;
  font-weight: 700;
  margin-right: 0.4rem;
}
.sev-CRITICAL { background: #ffebe9; color: #a40e26; }
.sev-HIGH { background: #fff1e5; color: #953800; }
.sev-MEDIUM { background: #fff8c5; color: #7d4e00; }
.sev-LOW { background: #ddf4ff; color: #0550ae; }
.sev-INFO { background: #eaeef2; color: #424a53; }
.muted { color: #57606a; }
ul { padding-left: 1.25rem; }
footer { max-width: 1100px; margin: 2rem auto 0; color: #57606a; font-size: 0.85rem; }
@media (prefers-color-scheme: dark) {
  body { color: #e6edf3; background: #0d1117; }
  .subtitle, .muted, footer, .card .label { color: #8b949e; }
  .card, .finding, th, td { border-color: #30363d; }
  th { background: #161b22; }
  h2 { border-color: #30363d; }
  .notice { background: #341a00; border-color: #9a6700; }
  .sev-CRITICAL { background: #4c1119; color: #ffb3b8; }
  .sev-HIGH { background: #3d1d00; color: #ffc081; }
  .sev-MEDIUM { background: #3b2f00; color: #f5d76e; }
  .sev-LOW { background: #002b4d; color: #9ecbff; }
  .sev-INFO { background: #21262d; color: #c9d1d9; }
}
"""


def render_html(report: DoctorReport, *, redactor: Redactor | None = None) -> str:
    """Render a deterministic, self-contained HTML report."""
    active = redactor or PatternRedactor()
    if report.readiness is None or report.policy is None:
        raise ReportError("report is not evaluated; readiness and policy are required")

    name = _e(report.project.name or "unknown project", active)
    title = f"Release Auditor Report — {name}"
    parts: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        (
            '<meta http-equiv="Content-Security-Policy" '
            "content=\"default-src 'none'; style-src 'unsafe-inline'; "
            "base-uri 'none'; form-action 'none'\">"
        ),
        f"<title>{title}</title>",
        f"<style>{_STYLE}</style>",
        "</head>",
        "<body>",
        "<main>",
        f"<h1>{title}</h1>",
        '<p class="subtitle">Static audit report. Not a clean-machine validation.</p>',
    ]

    if (
        report.completeness.status.value != "COMPLETE"
        or report.readiness.status.value != "READY_FOR_MANUAL_VALIDATION"
    ):
        parts.append(
            '<div class="notice"><strong>Coverage notice:</strong> '
            f"completeness is {_e(report.completeness.status.value, active)} and "
            f"readiness is {_e(report.readiness.status.value, active)}. "
            "Skipped checks are not passes.</div>"
        )

    parts.append('<section aria-labelledby="result"><h2 id="result">Result</h2>')
    parts.append('<div class="result">')
    for label, value in (
        ("Readiness", report.readiness.status.value),
        ("Policy", report.policy.result.value),
        ("Completeness", report.completeness.status.value),
        ("Findings", str(report.summary.findings_total)),
        ("Checks", str(report.summary.checks_total)),
        ("Target", report.target.id),
    ):
        parts.append(
            f'<div class="card"><div class="label">{_e(label, active)}</div>'
            f'<div class="value">{_e(value, active)}</div></div>'
        )
    parts.append("</div></section>")

    parts.append('<section aria-labelledby="summary"><h2 id="summary">Summary</h2>')
    parts.append("<table><thead><tr><th>Severity</th><th>Findings</th></tr></thead><tbody>")
    for severity in Severity.ordered():
        parts.append(
            f"<tr><td>{severity.value}</td>"
            f"<td>{report.summary.severity_counts.get(severity, 0)}</td></tr>"
        )
    parts.append("</tbody></table>")
    parts.append("<table><thead><tr><th>Check status</th><th>Count</th></tr></thead><tbody>")
    for status in CheckStatus:
        parts.append(
            f"<tr><td>{status.value}</td>"
            f"<td>{report.summary.status_counts.get(status, 0)}</td></tr>"
        )
    parts.append("</tbody></table></section>")

    parts.append('<section aria-labelledby="findings"><h2 id="findings">Findings</h2>')
    if report.findings:
        for finding in report.findings:
            parts.append(_render_finding(finding, active))
    else:
        parts.append("<p>No findings were reported.</p>")
    parts.append("</section>")

    parts.append('<section aria-labelledby="coverage"><h2 id="coverage">Coverage</h2>')
    parts.extend(_render_coverage(report, active))
    parts.append("</section>")

    parts.append('<section aria-labelledby="checks"><h2 id="checks">Checks</h2>')
    parts.append(
        "<table><thead><tr><th>Check</th><th>Module</th><th>Status</th>"
        "<th>Skip reason</th><th>Detail</th></tr></thead><tbody>"
    )
    for check in report.checks:
        parts.append(_render_check_row(check, active))
    parts.append("</tbody></table></section>")

    if report.artifacts is not None:
        parts.append('<section aria-labelledby="artifact"><h2 id="artifact">Artifact</h2>')
        parts.append(
            "<table><tbody>"
            f"<tr><th>Release root</th><td>{_e(report.artifacts.release_root, active)}</td></tr>"
            f"<tr><th>Manifest</th><td>{_e(report.artifacts.manifest_path, active)}</td></tr>"
            f"<tr><th>Files</th><td>{report.artifacts.file_count}</td></tr>"
            f"<tr><th>Total bytes</th><td>{report.artifacts.total_bytes}</td></tr>"
            "</tbody></table></section>"
        )

    parts.append('<section aria-labelledby="policy"><h2 id="policy">Policy</h2><ul>')
    parts.append(f"<li>Result: <strong>{_e(report.policy.result.value, active)}</strong></li>")
    parts.append(f"<li>Fail on: {_e(report.policy.fail_on.value, active)}</li>")
    parts.append(f"<li>Allow incomplete: {'yes' if report.policy.allow_incomplete else 'no'}</li>")
    required = ", ".join(_e(item, active) for item in report.policy.required_checks) or "none"
    parts.append(f"<li>Required checks: {required}</li>")
    if report.policy.blocking_finding_ids:
        blocking = ", ".join(_e(item, active) for item in report.policy.blocking_finding_ids)
        parts.append(f"<li>Blocking findings: {blocking}</li>")
    for reason in report.policy.reasons:
        parts.append(f"<li>Reason: {_e(reason, active)}</li>")
    parts.append("</ul></section>")

    parts.append("</main>")
    parts.append(
        "<footer>Generated by Python Desktop Release Auditor. "
        "A static audit cannot guarantee clean-machine behavior.</footer>"
    )
    parts.append("</body>")
    parts.append("</html>")
    parts.append("")
    return "\n".join(parts)


def _render_finding(finding: Finding, redactor: Redactor) -> str:
    severity = finding.severity.value
    title = _e(finding.title, redactor)
    file_line = (
        f'<p class="muted">File: <code>{_e(finding.file, redactor)}</code></p>'
        if finding.file
        else ""
    )
    evidence = ""
    if finding.evidence:
        items = "".join(
            f"<li><code>{_e(item.kind, redactor)}</code>"
            f"{' (redacted)' if item.redacted else ''}: {_e(item.summary, redactor)}</li>"
            for item in finding.evidence
        )
        evidence = f"<h4>Evidence</h4><ul>{items}</ul>"
    references = ""
    if finding.references:
        refs = "".join(f"<li><code>{_e(item, redactor)}</code></li>" for item in finding.references)
        references = f"<h4>References</h4><ul>{refs}</ul>"
    return (
        f'<article class="finding" id="{_e(finding.finding_id, redactor)}">'
        f'<h3><span class="badge sev-{severity}">{severity}</span>'
        f"<code>{_e(finding.rule_id, redactor)}</code> {title}</h3>"
        f'<p class="muted">{_e(finding.finding_id, redactor)} · '
        f"{_e(finding.status.value, redactor)} · "
        f"confidence {_e(finding.confidence.value, redactor)} · "
        f"{_e(finding.category.value, redactor)}</p>"
        f"{file_line}"
        f"<p>{_e(finding.description, redactor)}</p>"
        f"<p><strong>Impact:</strong> {_e(finding.impact, redactor)}</p>"
        f"<p><strong>Recommendation:</strong> {_e(finding.recommendation, redactor)}</p>"
        f"{evidence}{references}"
        "</article>"
    )


def _render_coverage(report: DoctorReport, redactor: Redactor) -> list[str]:
    assert report.readiness is not None
    parts: list[str] = []
    if report.completeness.skipped_checks:
        parts.append("<p>Skipped checks are coverage gaps, not passes.</p><ul>")
        for skipped in report.completeness.skipped_checks:
            parts.append(
                f"<li><code>{_e(skipped.check_id, redactor)}</code> — "
                f"{_e(skipped.reason.value, redactor)}: "
                f"{_e(skipped.detail, redactor)}</li>"
            )
        parts.append("</ul>")
    if report.completeness.errors:
        parts.append("<h3>Operational errors</h3><ul>")
        for error in report.completeness.errors:
            module = f" ({_e(error.module_id, redactor)})" if error.module_id else ""
            parts.append(
                f"<li><code>{_e(error.code, redactor)}</code>{module}: "
                f"{_e(error.message, redactor)}</li>"
            )
        parts.append("</ul>")
    if report.readiness.coverage_gaps:
        parts.append("<h3>Readiness coverage gaps</h3><ul>")
        for gap in report.readiness.coverage_gaps:
            parts.append(f"<li>{_e(gap, redactor)}</li>")
        parts.append("</ul>")
    if not (
        report.completeness.skipped_checks
        or report.completeness.errors
        or report.readiness.coverage_gaps
    ):
        parts.append("<p>No coverage gaps were recorded.</p>")
    return parts


def _render_check_row(check: CheckResult, redactor: Redactor) -> str:
    skip = "" if check.skip_reason is None else check.skip_reason.value
    detail = "" if check.detail is None else check.detail
    return (
        f"<tr><td><code>{_e(check.check_id, redactor)}</code></td>"
        f"<td>{_e(check.module_id, redactor)}</td>"
        f"<td>{_e(check.status.value, redactor)}</td>"
        f"<td>{_e(skip, redactor)}</td>"
        f"<td>{_e(detail, redactor)}</td></tr>"
    )


def _e(value: str, redactor: Redactor) -> str:
    return html.escape(redactor.redact(value), quote=True)
