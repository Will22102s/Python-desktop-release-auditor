"""Shared test fixtures and helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.context import make_context, snapshot_tree

__all__ = ["make_context", "project_dir", "snapshot_tree"]


@pytest.fixture
def project_dir(tmp_path: Path) -> Path:
    root = tmp_path / "My Project ü"
    root.mkdir()
    (root / "README.md").write_text("test project\n", encoding="utf-8")
    return root
