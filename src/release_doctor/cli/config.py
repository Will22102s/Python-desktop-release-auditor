"""``release-doctor.toml`` parsing and policy/scan configuration.

Phase 6 introduces project configuration. The file is optional; when present it
may set release-policy values, source-scan excludes, and bounded-scan limits.
Configuration is parsed with ``tomllib`` and never executed.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from release_doctor.domain.enums import Severity
from release_doctor.domain.errors import InputError
from release_doctor.domain.ids import validate_rule_id
from release_doctor.io.limits import Limits
from release_doctor.io.safe_fs import read_text_bounded, resolve_file

CONFIG_FILENAME = "release-doctor.toml"
_MAX_CONFIG_BYTES = 1024 * 1024

_ALLOWED_TOP_LEVEL = frozenset({"policy", "scan"})
_ALLOWED_POLICY_KEYS = frozenset({"fail-on", "required-checks", "allow-incomplete"})
_ALLOWED_SCAN_KEYS = frozenset({"exclude", "limits"})
_INTEGER_LIMITS = frozenset(
    {
        "max-file-size-bytes",
        "max-total-bytes",
        "max-files",
        "max-depth",
        "max-findings",
        "max-evidence-items",
        "max-line-length",
        "max-ast-nodes",
    }
)
_FLOAT_LIMITS = frozenset({"module-timeout-seconds", "audit-timeout-seconds"})


@dataclass(frozen=True, slots=True)
class PolicyConfig:
    """Configured release-policy defaults."""

    fail_on: Severity = Severity.HIGH
    required_checks: tuple[str, ...] = ()
    allow_incomplete: bool = False


@dataclass(frozen=True, slots=True)
class DoctorConfig:
    """Effective project configuration before CLI overrides."""

    path: Path | None = None
    policy: PolicyConfig = field(default_factory=PolicyConfig)
    exclude_dirs: tuple[str, ...] = ()
    limits: Limits = field(default_factory=Limits)


def load_config(project_root: Path, *, explicit_path: str | None = None) -> DoctorConfig:
    """Load configuration, or return defaults when no file is present.

    ``explicit_path`` is resolved relative to the current working directory and
    must exist. Auto-discovery only looks at ``<project>/release-doctor.toml``.
    """
    path: Path | None
    if explicit_path is not None:
        path = resolve_file(explicit_path, label="config")
    else:
        candidate = project_root / CONFIG_FILENAME
        path = candidate if candidate.is_file() else None

    if path is None:
        return DoctorConfig()

    try:
        text = read_text_bounded(path, max_bytes=_MAX_CONFIG_BYTES, label="config")
    except OSError as exc:
        raise InputError(f"cannot read configuration {path}: {exc}") from exc

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise InputError(f"invalid configuration {path}: {exc}") from exc

    return _parse_config(data, path)


def _parse_config(data: dict[str, Any], path: Path) -> DoctorConfig:
    _reject_unknown(data, _ALLOWED_TOP_LEVEL, f"configuration {path.name}")

    policy = _parse_policy(_section(data, "policy", path), path)
    exclude_dirs, limits = _parse_scan(_section(data, "scan", path), path)
    return DoctorConfig(path=path, policy=policy, exclude_dirs=exclude_dirs, limits=limits)


def _parse_policy(data: dict[str, Any], path: Path) -> PolicyConfig:
    _reject_unknown(data, _ALLOWED_POLICY_KEYS, f"[policy] in {path.name}")

    fail_on_raw = data.get("fail-on", "HIGH")
    if not isinstance(fail_on_raw, str):
        raise InputError(f"[policy].fail-on in {path.name} must be a string")
    try:
        fail_on = Severity(fail_on_raw.upper())
    except ValueError as exc:
        allowed = ", ".join(severity.value for severity in Severity.ordered())
        raise InputError(f"[policy].fail-on in {path.name} must be one of: {allowed}") from exc

    required = _string_list(
        data.get("required-checks", []),
        f"[policy].required-checks in {path.name}",
    )
    for check_id in required:
        try:
            validate_rule_id(check_id)
        except ValueError as exc:
            raise InputError(
                f"[policy].required-checks in {path.name} contains an invalid rule id: {check_id!r}"
            ) from exc

    allow_incomplete = data.get("allow-incomplete", False)
    if not isinstance(allow_incomplete, bool):
        raise InputError(f"[policy].allow-incomplete in {path.name} must be a boolean")

    return PolicyConfig(
        fail_on=fail_on,
        required_checks=required,
        allow_incomplete=allow_incomplete,
    )


def _parse_scan(data: dict[str, Any], path: Path) -> tuple[tuple[str, ...], Limits]:
    _reject_unknown(data, _ALLOWED_SCAN_KEYS, f"[scan] in {path.name}")

    exclude = _string_list(data.get("exclude", []), f"[scan].exclude in {path.name}")
    for name in exclude:
        _validate_exclude_name(name, path)

    raw_limits = data.get("limits", {})
    if not isinstance(raw_limits, dict):
        raise InputError(f"[scan].limits in {path.name} must be a table")
    allowed = _INTEGER_LIMITS | _FLOAT_LIMITS
    _reject_unknown(raw_limits, allowed, f"[scan.limits] in {path.name}")

    defaults = Limits()
    values: dict[str, int | float] = {}
    for key, value in raw_limits.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InputError(f"[scan.limits].{key} in {path.name} must be a number")
        if value <= 0:
            raise InputError(f"[scan.limits].{key} in {path.name} must be positive")
        if key in _INTEGER_LIMITS and not isinstance(value, int):
            raise InputError(f"[scan.limits].{key} in {path.name} must be an integer")
        values[key] = value

    limits = Limits(
        max_file_size_bytes=_int_value(values, "max-file-size-bytes", defaults.max_file_size_bytes),
        max_total_bytes=_int_value(values, "max-total-bytes", defaults.max_total_bytes),
        max_files=_int_value(values, "max-files", defaults.max_files),
        max_depth=_int_value(values, "max-depth", defaults.max_depth),
        max_findings=_int_value(values, "max-findings", defaults.max_findings),
        max_evidence_items=_int_value(values, "max-evidence-items", defaults.max_evidence_items),
        max_line_length=_int_value(values, "max-line-length", defaults.max_line_length),
        max_ast_nodes=_int_value(values, "max-ast-nodes", defaults.max_ast_nodes),
        module_timeout_seconds=_float_value(
            values, "module-timeout-seconds", defaults.module_timeout_seconds
        ),
        audit_timeout_seconds=_float_value(
            values, "audit-timeout-seconds", defaults.audit_timeout_seconds
        ),
    )
    return exclude, limits


def _section(data: dict[str, Any], name: str, path: Path) -> dict[str, Any]:
    value = data.get(name, {})
    if not isinstance(value, dict):
        raise InputError(f"[{name}] in {path.name} must be a table")
    return value


def _reject_unknown(data: dict[str, Any], allowed: frozenset[str], label: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise InputError(f"{label} contains unknown key(s): {', '.join(unknown)}")


def _string_list(value: object, label: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise InputError(f"{label} must be an array of strings")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise InputError(f"{label} must contain non-empty strings")
        result.append(item.strip())
    return tuple(result)


def _validate_exclude_name(name: str, path: Path) -> None:
    if name in {".", ".."} or "/" in name or "\\" in name or "\x00" in name:
        raise InputError(
            f"[scan].exclude in {path.name} must contain directory names, got {name!r}"
        )


def _int_value(values: dict[str, int | float], key: str, default: int) -> int:
    value = values.get(key, default)
    return int(value)


def _float_value(values: dict[str, int | float], key: str, default: float) -> float:
    value = values.get(key, default)
    return float(value)
