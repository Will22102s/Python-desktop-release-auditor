"""I/O safety primitives."""

from release_doctor.io.limits import Limits
from release_doctor.io.redaction import NoopRedactor, Redactor
from release_doctor.io.safe_fs import (
    DEFAULT_EXCLUDED_DIRS,
    SOURCE_EXCLUDED_DIRS,
    is_relative_to,
    iter_files,
    read_text_bounded,
    resolve_directory,
    resolve_file,
    resolve_optional_directory,
    resolve_optional_file,
)

__all__ = [
    "DEFAULT_EXCLUDED_DIRS",
    "SOURCE_EXCLUDED_DIRS",
    "Limits",
    "NoopRedactor",
    "Redactor",
    "is_relative_to",
    "iter_files",
    "read_text_bounded",
    "resolve_directory",
    "resolve_file",
    "resolve_optional_directory",
    "resolve_optional_file",
]
