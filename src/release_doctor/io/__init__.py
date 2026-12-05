"""I/O safety primitives."""

from release_doctor.io.limits import Limits
from release_doctor.io.paths import (
    normalize_relative_path,
    relative_error_text,
    relative_posix_path,
)
from release_doctor.io.redaction import (
    NoopRedactor,
    PatternRedactor,
    Redactor,
    redacted_length_summary,
)
from release_doctor.io.safe_fs import (
    DEFAULT_EXCLUDED_DIRS,
    SOURCE_EXCLUDED_DIRS,
    FileScan,
    is_relative_to,
    iter_files,
    read_text_bounded,
    resolve_directory,
    resolve_file,
    resolve_optional_directory,
    resolve_optional_file,
    scan_files,
)

__all__ = [
    "DEFAULT_EXCLUDED_DIRS",
    "SOURCE_EXCLUDED_DIRS",
    "FileScan",
    "Limits",
    "NoopRedactor",
    "PatternRedactor",
    "Redactor",
    "is_relative_to",
    "iter_files",
    "normalize_relative_path",
    "read_text_bounded",
    "redacted_length_summary",
    "relative_error_text",
    "relative_posix_path",
    "resolve_directory",
    "resolve_file",
    "resolve_optional_directory",
    "resolve_optional_file",
    "scan_files",
]
