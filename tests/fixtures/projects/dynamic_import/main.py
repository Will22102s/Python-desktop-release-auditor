"""Dynamic import fixture."""
import importlib

import requests


def load_plugin() -> object:
    """Load a plugin dynamically."""
    _ = requests.__name__
    return importlib.import_module("optional_plugin")
