"""Fixture whose resource exists but is not declared in PyInstaller datas."""

from __future__ import annotations

from pathlib import Path


def load_logo() -> bytes:
    """Read a resource next to this module."""
    return (Path(__file__).parent / "assets" / "logo.png").read_bytes()


def main() -> None:
    """Start the fixture application."""
    _ = load_logo()


if __name__ == "__main__":
    main()
