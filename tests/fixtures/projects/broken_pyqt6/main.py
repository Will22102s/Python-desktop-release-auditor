"""Broken PyQt6 fixture: the resource path is relative and the file is absent."""

from __future__ import annotations

from PyQt6.QtGui import QPixmap


def load_logo() -> QPixmap:
    """Load a missing resource through a relative path."""
    return QPixmap("assets/logo.png")


def main() -> None:
    """Start the fixture application."""
    _ = load_logo()


if __name__ == "__main__":
    main()
