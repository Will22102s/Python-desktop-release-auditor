#!/usr/bin/env python3
"""Static release gate for the V1 security invariants.

This script scans the production source tree for operations that the static
audit must never perform. It is intentionally simple and deterministic: it is a
backstop for code review, not a replacement for the security tests.

Exit code 0 means no forbidden operation was found.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "release_doctor"

FORBIDDEN_PATTERNS: dict[str, re.Pattern[str]] = {
    "shell=True": re.compile(r"shell\s*=\s*True"),
    "os.system(": re.compile(r"\bos\.system\s*\("),
    "eval(": re.compile(r"\beval\s*\("),
    "exec(": re.compile(r"\bexec\s*\("),
    "pickle.load(": re.compile(r"\bpickle\.loads?\s*\("),
    "network import": re.compile(
        r"^\s*(?:import|from)\s+(?:socket|urllib|http|requests|ftplib|smtplib|telnetlib)\b",
        re.MULTILINE,
    ),
}

SUBPROCESS_ALLOWLIST = {"parsing/authenticode.py"}


def _source_files() -> list[Path]:
    return sorted(path for path in SRC.rglob("*.py") if "__pycache__" not in path.parts)


def main() -> int:
    if not SRC.is_dir():
        print(f"error: source directory not found: {SRC}", file=sys.stderr)
        return 1

    violations: list[str] = []
    subprocess_files: set[str] = set()

    for path in _source_files():
        relative = path.relative_to(SRC).as_posix()
        text = path.read_text(encoding="utf-8")
        for label, pattern in FORBIDDEN_PATTERNS.items():
            if pattern.search(text):
                violations.append(f"{relative}: forbidden pattern {label}")
        if "subprocess" in text:
            subprocess_files.add(relative)
        if relative == "parsing/authenticode.py" and "shell=False" not in text:
            violations.append(f"{relative}: subprocess call must set shell=False")

    unexpected_subprocess = subprocess_files - SUBPROCESS_ALLOWLIST
    for relative in sorted(unexpected_subprocess):
        violations.append(f"{relative}: subprocess is not allowlisted")

    runtime_package = SRC / "runtime"
    if runtime_package.exists():
        violations.append("runtime/: V1 must not contain a runtime execution package")

    if violations:
        print("security invariants: FAILED", file=sys.stderr)
        for violation in violations:
            print(f"  - {violation}", file=sys.stderr)
        return 1

    print(
        "security invariants: OK "
        f"({len(_source_files())} source files; subprocess allowlist: "
        f"{', '.join(sorted(SUBPROCESS_ALLOWLIST))})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
