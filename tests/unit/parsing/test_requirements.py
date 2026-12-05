"""Requirements parser tests."""

from __future__ import annotations

from pathlib import Path

from release_doctor.parsing.requirements import (
    is_dev_requirements,
    normalize_name,
    parse_requirement_line,
    parse_requirements_text,
    read_requirements_file,
)


def test_basic_requirement() -> None:
    record = parse_requirement_line("requests==2.32.3", source="requirements.txt", line_number=1)
    assert record is not None
    assert record.name == "requests"
    assert record.normalized_name == "requests"
    assert record.specifier == "==2.32.3"
    assert record.line == 1


def test_extras_and_marker() -> None:
    record = parse_requirement_line(
        "uvicorn[standard]>=0.30; sys_platform == 'win32'",
        source="requirements.txt",
    )
    assert record is not None
    assert record.name == "uvicorn"
    assert record.specifier == ">=0.30"
    assert "sys_platform" in record.marker


def test_comments_and_options_are_skipped() -> None:
    text = "\n".join(
        [
            "# comment",
            "--index-url https://example.invalid/simple",
            "-e .",
            "requests>=2",
            "flask  # inline comment",
        ]
    )
    records = parse_requirements_text(text, source="requirements.txt")
    assert [record.name for record in records] == ["requests", "flask"]


def test_line_continuation() -> None:
    records = parse_requirements_text(
        "requests>=2,\n    <3\n",
        source="requirements.txt",
    )
    assert len(records) == 1
    assert records[0].name == "requests"
    assert records[0].specifier.startswith(">=2")


def test_name_normalization_and_dev_detection() -> None:
    assert normalize_name("PySide6") == "pyside6"
    assert normalize_name("python-dateutil") == "python_dateutil"
    assert is_dev_requirements("requirements-dev.txt")
    assert is_dev_requirements("requirements/test.txt")
    assert not is_dev_requirements("requirements.txt")


def test_requirements_source_path_is_posix(tmp_path: Path) -> None:
    nested = tmp_path / "requirements"
    nested.mkdir()
    path = nested / "base.txt"
    path.write_text("requests==2.32.3\n", encoding="utf-8")
    records = read_requirements_file(path, root=tmp_path)
    assert records[0].source == "requirements/base.txt"
