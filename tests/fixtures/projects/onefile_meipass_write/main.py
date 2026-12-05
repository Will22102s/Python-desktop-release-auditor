"""Fixture that writes into the PyInstaller one-file extraction directory."""

from __future__ import annotations

import sys
from pathlib import Path


def save_settings() -> None:
    """Write to a temporary extracted resource."""
    (Path(sys._MEIPASS) / "cache" / "settings.json").write_text("{}", encoding="utf-8")


def main() -> None:
    """Start the fixture application."""
    save_settings()


if __name__ == "__main__":
    main()
