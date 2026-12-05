"""Recursive redaction for serialized report documents.

The report model already redacts secret evidence. This module is a final
defense-in-depth pass so a rendering mistake cannot copy a detected secret into
JSON, Markdown, or HTML.
"""

from __future__ import annotations

from release_doctor.io.redaction import Redactor


def redact_document(value: object, redactor: Redactor) -> object:
    """Return a copy of ``value`` with every string redacted."""
    if isinstance(value, str):
        return redactor.redact(value)
    if isinstance(value, list):
        return [redact_document(item, redactor) for item in value]
    if isinstance(value, tuple):
        return [redact_document(item, redactor) for item in value]
    if isinstance(value, dict):
        return {str(key): redact_document(item, redactor) for key, item in value.items()}
    return value
