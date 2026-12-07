#!/usr/bin/env python3
"""Reduce a Git error log to one sanitized detail line.

The provisioning bootstrap never prints a raw Git transcript. This helper keeps only the
last non-empty line, replaces the user's home directory, masks URL credentials, redacts
authorization values and secret-like assignments, removes known token shapes, strips
control characters, and truncates the result.

If anything fails, it writes nothing and exits non-zero. The bootstrap treats that as
"no detail" and reports only the generic network classification. It never falls back to
the raw log.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MAX_DETAIL = 240
SECRET_KEY = (
    r"(?:password|passwd|pwd|token|secret|api[_-]?key|access[_-]?key|access[_-]?token|"
    r"auth(?:orization)?|credential|client[_-]?secret|private[_-]?key)"
)
TOKEN_PATTERNS = (
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
)


def sanitize(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    detail = lines[-1] if lines else ""
    home = str(Path.home())
    if home:
        detail = detail.replace(home, "~")
    detail = re.sub(r"(?i)\b([a-z][a-z0-9+.-]*://)([^/@\s]+)@", r"\1***@", detail)
    detail = re.sub(
        r"(?i)\b(authorization|proxy-authorization)\s*[:=]\s*"
        r"(?:bearer|basic|token|digest)?\s*[^\s,;]+",
        r"\1=[redacted]",
        detail,
    )
    detail = re.sub(
        r"(?i)\b(" + SECRET_KEY + r")\b\s*[:=]\s*[^\s,;]+",
        r"\1=[redacted]",
        detail,
    )
    for pattern in TOKEN_PATTERNS:
        detail = pattern.sub("[redacted]", detail)
    detail = "".join(character if character.isprintable() else " " for character in detail)
    detail = re.sub(r"\s+", " ", detail).strip()
    return detail[:MAX_DETAIL]


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1:
        return 2
    try:
        text = Path(arguments[0]).read_text(encoding="utf-8", errors="replace")
        sys.stdout.write(sanitize(text))
    except Exception:
        sys.stdout.write("")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
