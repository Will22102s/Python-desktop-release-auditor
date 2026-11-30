"""Dependency mismatch fixture."""
import pytest
import requests
import yaml


def main() -> None:
    """Use the imports so static analysis sees them."""
    _ = (pytest.__name__, requests.__name__, yaml.__name__)
