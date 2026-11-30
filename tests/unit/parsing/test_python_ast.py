"""Static AST analysis tests."""

from __future__ import annotations

import pytest

from release_doctor.parsing.python_ast import (
    PythonParseError,
    analyze_source,
)


def test_imports_and_roots() -> None:
    analysis = analyze_source(
        "import os\nimport requests\nfrom PySide6.QtWidgets import QApplication\n"
    )
    roots = [record.root for record in analysis.imports]
    assert roots == ["os", "requests", "PySide6"]


def test_relative_imports_are_ignored() -> None:
    analysis = analyze_source("from . import local\nfrom .module import value\n")
    assert analysis.imports == ()


def test_guarded_import_is_marked() -> None:
    analysis = analyze_source(
        "try:\n"
        "    import optional_dependency\n"
        "except ImportError:\n"
        "    optional_dependency = None\n"
    )
    assert len(analysis.imports) == 1
    assert analysis.imports[0].guarded is True


def test_platform_condition_is_recorded() -> None:
    analysis = analyze_source("import sys\nif sys.platform == 'win32':\n    import pywin32\n")
    record = next(record for record in analysis.imports if record.root == "pywin32")
    assert record.platform_condition is not None
    assert "sys.platform" in record.platform_condition


def test_type_checking_import_is_marked() -> None:
    analysis = analyze_source(
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import pandas\n"
    )
    record = next(record for record in analysis.imports if record.root == "pandas")
    assert record.type_checking is True


def test_dynamic_imports_literal_and_computed() -> None:
    analysis = analyze_source(
        "import importlib\n"
        "importlib.import_module('plugin_one')\n"
        "name = 'plugin_two'\n"
        "importlib.import_module(name)\n"
        "__import__('plugin_three')\n"
    )
    modules = [record.module for record in analysis.dynamic_imports]
    assert "plugin_one" in modules
    assert "" in modules
    assert "plugin_three" in modules


def test_syntax_error_is_reported() -> None:
    with pytest.raises(PythonParseError):
        analyze_source("def broken(:\n")
