"""Healthy PySide6 fixture entry point."""
import requests
from PySide6.QtWidgets import QApplication

from acme_notes import __name__ as package_name


def main() -> None:
    """Start the fixture application."""
    _ = QApplication([])
    _ = requests.__name__
    _ = package_name


if __name__ == "__main__":
    main()
