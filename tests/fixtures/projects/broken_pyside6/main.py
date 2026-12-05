"""Broken PySide6 fixture: the Windows platform plugin is missing."""

from PySide6.QtWidgets import QApplication


def main() -> None:
    """Start the fixture application."""
    app = QApplication([])
    app.exec()


if __name__ == "__main__":
    main()
