"""Report output selection and atomic file writing.

JSON is the authoritative format. Markdown and HTML are rendered from the same
evaluated report. Existing files are never replaced unless ``force`` is true.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from pathlib import Path

from release_doctor.domain.errors import InputError
from release_doctor.domain.models import DoctorReport
from release_doctor.io.redaction import Redactor
from release_doctor.reporting.artifact_manifest import ArtifactManifest, write_artifact_manifest
from release_doctor.reporting.html_report import render_html
from release_doctor.reporting.json_report import render_json
from release_doctor.reporting.markdown_report import render_markdown

OUTPUT_DIRNAME = "release-doctor-output"
JSON_FILENAME = "release-doctor-report.json"
MARKDOWN_FILENAME = "release-checklist.md"
HTML_FILENAME = "release-doctor-report.html"
MANIFEST_FILENAME = "artifact-manifest.json"

FORMAT_JSON = "json"
FORMAT_MARKDOWN = "markdown"
FORMAT_HTML = "html"
FORMAT_ALL = "all"
FORMATS: tuple[str, ...] = (FORMAT_JSON, FORMAT_MARKDOWN, FORMAT_HTML)

_FILENAMES = {
    FORMAT_JSON: JSON_FILENAME,
    FORMAT_MARKDOWN: MARKDOWN_FILENAME,
    FORMAT_HTML: HTML_FILENAME,
}


def output_filename(fmt: str) -> str:
    """Return the fixed filename for a report format."""
    try:
        return _FILENAMES[fmt]
    except KeyError as exc:
        raise ValueError(f"unknown report format: {fmt!r}") from exc


def ensure_output_available(
    output_dir: Path,
    formats: tuple[str, ...],
    *,
    force: bool,
    include_manifest: bool = False,
) -> None:
    """Raise ``InputError`` before writing if an output would be overwritten."""
    if output_dir.exists() and not output_dir.is_dir():
        raise InputError(f"output path is not a directory: {output_dir}")
    if force:
        return
    targets = [output_dir / output_filename(fmt) for fmt in formats]
    if include_manifest:
        targets.append(output_dir / MANIFEST_FILENAME)
    existing = [str(path) for path in targets if path.exists()]
    if existing:
        raise InputError(
            "refusing to overwrite existing report file(s): "
            + ", ".join(existing)
            + "; use --force to replace them"
        )


def write_report_files(
    report: DoctorReport,
    output_dir: Path,
    formats: tuple[str, ...],
    *,
    force: bool,
    redactor: Redactor | None = None,
) -> dict[str, Path]:
    """Render and atomically write the selected report formats."""
    _validate_formats(formats)
    ensure_output_available(output_dir, formats, force=force)
    rendered = _render(report, formats, redactor)
    written: dict[str, Path] = {}
    for fmt, text in rendered.items():
        path = output_dir / output_filename(fmt)
        _atomic_write_text(path, text)
        written[fmt] = path
    return written


def write_manifest_file(
    output_dir: Path,
    manifest: ArtifactManifest,
    *,
    force: bool,
) -> Path:
    """Write the artifact manifest, honoring the overwrite policy."""
    ensure_output_available(output_dir, (), force=force, include_manifest=True)
    path = output_dir / MANIFEST_FILENAME
    write_artifact_manifest(path, manifest)
    return path


def _render(
    report: DoctorReport,
    formats: tuple[str, ...],
    redactor: Redactor | None,
) -> dict[str, str]:
    rendered: dict[str, str] = {}
    if FORMAT_JSON in formats:
        rendered[FORMAT_JSON] = render_json(report, redactor=redactor)
    if FORMAT_MARKDOWN in formats:
        rendered[FORMAT_MARKDOWN] = render_markdown(report, redactor=redactor)
    if FORMAT_HTML in formats:
        rendered[FORMAT_HTML] = render_html(report, redactor=redactor)
    return rendered


def _validate_formats(formats: tuple[str, ...]) -> None:
    if not formats:
        raise ValueError("at least one report format is required")
    unknown = [fmt for fmt in formats if fmt not in FORMATS]
    if unknown:
        raise ValueError(f"unknown report format(s): {', '.join(unknown)}")


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temporary_name, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporary_name)
        raise
