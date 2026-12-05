"""Configuration parsing tests for release-doctor.toml."""

from __future__ import annotations

from pathlib import Path

import pytest

from release_doctor.cli.config import DoctorConfig, load_config
from release_doctor.domain.enums import Severity
from release_doctor.domain.errors import InputError


def write_config(root: Path, text: str) -> Path:
    path = root / "release-doctor.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_missing_config_returns_defaults(tmp_path: Path) -> None:
    config = load_config(tmp_path)
    assert config == DoctorConfig()
    assert config.policy.fail_on is Severity.HIGH
    assert config.policy.allow_incomplete is False
    assert config.exclude_dirs == ()
    assert config.limits.max_files == 50_000


def test_auto_discovered_config_is_parsed(tmp_path: Path) -> None:
    path = write_config(
        tmp_path,
        """
[policy]
fail-on = "critical"
required-checks = ["SEC-006", "ART-001"]
allow-incomplete = true

[scan]
exclude = ["generated", "vendor"]

[scan.limits]
max-files = 123
max-depth = 7
audit-timeout-seconds = 12.5
""",
    )
    config = load_config(tmp_path)
    assert config.path == path
    assert config.policy.fail_on is Severity.CRITICAL
    assert config.policy.required_checks == ("SEC-006", "ART-001")
    assert config.policy.allow_incomplete is True
    assert config.exclude_dirs == ("generated", "vendor")
    assert config.limits.max_files == 123
    assert config.limits.max_depth == 7
    assert config.limits.audit_timeout_seconds == 12.5
    assert config.limits.max_total_bytes == 512 * 1024 * 1024


def test_severity_is_case_insensitive(tmp_path: Path) -> None:
    write_config(tmp_path, '[policy]\nfail-on = "medium"\n')
    assert load_config(tmp_path).policy.fail_on is Severity.MEDIUM


def test_explicit_config_path_is_used(tmp_path: Path) -> None:
    path = tmp_path / "custom.toml"
    path.write_text('[policy]\nfail-on = "low"\n', encoding="utf-8")
    config = load_config(tmp_path, explicit_path=str(path))
    assert config.path == path
    assert config.policy.fail_on is Severity.LOW


def test_explicit_missing_config_is_an_input_error(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="does not exist"):
        load_config(tmp_path, explicit_path=str(tmp_path / "missing.toml"))


def test_invalid_toml_is_an_input_error(tmp_path: Path) -> None:
    write_config(tmp_path, "[policy\nfail-on = ")
    with pytest.raises(InputError, match="invalid configuration"):
        load_config(tmp_path)


@pytest.mark.parametrize(
    "text",
    [
        "[unknown]\nvalue = 1\n",
        "[policy]\nunknown = true\n",
        "[scan]\nunknown = true\n",
        "[scan.limits]\nunknown = 1\n",
    ],
)
def test_unknown_keys_are_rejected(tmp_path: Path, text: str) -> None:
    write_config(tmp_path, text)
    with pytest.raises(InputError, match="unknown key"):
        load_config(tmp_path)


def test_invalid_severity_is_rejected(tmp_path: Path) -> None:
    write_config(tmp_path, '[policy]\nfail-on = "urgent"\n')
    with pytest.raises(InputError, match="fail-on"):
        load_config(tmp_path)


def test_invalid_required_check_id_is_rejected(tmp_path: Path) -> None:
    write_config(tmp_path, '[policy]\nrequired-checks = ["not-a-rule"]\n')
    with pytest.raises(InputError, match="invalid rule id"):
        load_config(tmp_path)


def test_invalid_allow_incomplete_type_is_rejected(tmp_path: Path) -> None:
    write_config(tmp_path, '[policy]\nallow-incomplete = "yes"\n')
    with pytest.raises(InputError, match="allow-incomplete"):
        load_config(tmp_path)


@pytest.mark.parametrize("name", ["../outside", "nested/dir", "nested\\\\dir", "."])
def test_invalid_exclude_names_are_rejected(tmp_path: Path, name: str) -> None:
    write_config(tmp_path, f'[scan]\nexclude = ["{name}"]\n')
    with pytest.raises(InputError, match="exclude"):
        load_config(tmp_path)


@pytest.mark.parametrize(
    "text",
    [
        "[scan.limits]\nmax-files = 0\n",
        "[scan.limits]\nmax-files = 1.5\n",
        "[scan.limits]\nmax-files = true\n",
        "[scan.limits]\naudit-timeout-seconds = -1\n",
    ],
)
def test_invalid_limits_are_rejected(tmp_path: Path, text: str) -> None:
    write_config(tmp_path, text)
    with pytest.raises(InputError):
        load_config(tmp_path)


def test_section_must_be_a_table(tmp_path: Path) -> None:
    write_config(tmp_path, 'policy = "strict"\n')
    with pytest.raises(InputError, match="must be a table"):
        load_config(tmp_path)
