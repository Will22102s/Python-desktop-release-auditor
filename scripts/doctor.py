#!/usr/bin/env python3
"""Bundled launcher for the Agensi skill.

This is a thin fallback for environments where the package is not installed.
It adds the repository's ``src/`` directory to ``sys.path`` and calls the
existing CLI entry point. It does not implement diagnostics and does not
execute target code.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _bootstrap() -> None:
    src = Path(__file__).resolve().parent.parent / "src"
    if src.is_dir():
        sys.path.insert(0, str(src))


def main() -> int:
    _bootstrap()
    from release_doctor.cli.app import main as cli_main

    return cli_main()


if __name__ == "__main__":
    raise SystemExit(main())
