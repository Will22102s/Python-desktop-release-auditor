"""Reporting writers and helpers.

Phase 6 adds JSON, Markdown, and HTML report writers plus atomic output
selection. All writers consume the same evaluated ``DoctorReport`` model.
"""

from release_doctor.reporting.artifact_manifest import (
    ArtifactManifest,
    ManifestEntry,
    build_artifact_manifest,
    write_artifact_manifest,
)
from release_doctor.reporting.html_report import render_html
from release_doctor.reporting.json_report import render_json
from release_doctor.reporting.markdown_report import render_markdown
from release_doctor.reporting.output import (
    FORMAT_ALL,
    FORMAT_HTML,
    FORMAT_JSON,
    FORMAT_MARKDOWN,
    FORMATS,
    HTML_FILENAME,
    JSON_FILENAME,
    MANIFEST_FILENAME,
    MARKDOWN_FILENAME,
    OUTPUT_DIRNAME,
    ensure_output_available,
    output_filename,
    write_manifest_file,
    write_report_files,
)

__all__ = [
    "FORMATS",
    "FORMAT_ALL",
    "FORMAT_HTML",
    "FORMAT_JSON",
    "FORMAT_MARKDOWN",
    "HTML_FILENAME",
    "JSON_FILENAME",
    "MANIFEST_FILENAME",
    "MARKDOWN_FILENAME",
    "OUTPUT_DIRNAME",
    "ArtifactManifest",
    "ManifestEntry",
    "build_artifact_manifest",
    "ensure_output_available",
    "output_filename",
    "render_html",
    "render_json",
    "render_markdown",
    "write_artifact_manifest",
    "write_manifest_file",
    "write_report_files",
]
