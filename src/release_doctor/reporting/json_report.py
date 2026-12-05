"""Authoritative JSON report writer.

The JSON document is the machine contract defined by ``schemas/report.schema.json``.
Markdown and HTML are renderings of the same evaluated model.
"""

from __future__ import annotations

import json

from release_doctor.domain.models import DoctorReport
from release_doctor.io.redaction import PatternRedactor, Redactor
from release_doctor.reporting.sanitize import redact_document


def render_json(report: DoctorReport, *, redactor: Redactor | None = None) -> str:
    """Serialize an evaluated report as deterministic JSON text."""
    active = redactor or PatternRedactor()
    document = redact_document(report.as_dict(), active)
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"
