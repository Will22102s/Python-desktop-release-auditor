"""Capability-gate tests for the SignTool trust model."""

from __future__ import annotations

from pathlib import Path

from release_doctor.parsing.authenticode import (
    TRUST_BASIS_DIRECTORY_CONFINEMENT,
    TRUST_BASIS_PUBLISHER_VERIFIED,
    TrustedTool,
)
from release_doctor.platform import capabilities


def _tool(trust_basis: str) -> TrustedTool:
    return TrustedTool(
        executable=Path("C:/Program Files/Windows Kits/10/bin/10.0.1.0/x64/signtool.exe"),
        root=Path("C:/Program Files/Windows Kits/10/bin"),
        trust_basis=trust_basis,
        sdk_version="10.0.1.0",
        arch="x64",
    )


def _windows_host(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(capabilities.platform, "system", lambda: "Windows")
    monkeypatch.setattr(capabilities.platform, "machine", lambda: "AMD64")
    monkeypatch.setattr(capabilities.platform, "python_version", lambda: "3.13.0")


def test_confinement_only_tool_does_not_set_signtool(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _windows_host(monkeypatch)
    monkeypatch.setattr(
        "release_doctor.parsing.authenticode.find_trusted_signtool",
        lambda *args, **kwargs: _tool(TRUST_BASIS_DIRECTORY_CONFINEMENT),
    )
    host = capabilities.detect_host()
    assert host.capabilities["SIGNTOOL"] is False


def test_publisher_verified_tool_sets_signtool_only_when_increment_two_is_enabled(
    monkeypatch,
) -> None:  # type: ignore[no-untyped-def]
    _windows_host(monkeypatch)
    monkeypatch.setattr(
        "release_doctor.parsing.authenticode.find_trusted_signtool",
        lambda *args, **kwargs: _tool(TRUST_BASIS_PUBLISHER_VERIFIED),
    )
    monkeypatch.setattr(
        "release_doctor.parsing.authenticode.PUBLISHER_IDENTITY_VERIFIED",
        True,
    )
    host = capabilities.detect_host()
    assert host.capabilities["SIGNTOOL"] is True


def test_publisher_verified_tool_does_not_set_signtool_while_increment_two_is_blocked(
    monkeypatch,
) -> None:  # type: ignore[no-untyped-def]
    _windows_host(monkeypatch)
    monkeypatch.setattr(
        "release_doctor.parsing.authenticode.find_trusted_signtool",
        lambda *args, **kwargs: _tool(TRUST_BASIS_PUBLISHER_VERIFIED),
    )
    monkeypatch.setattr(
        "release_doctor.parsing.authenticode.PUBLISHER_IDENTITY_VERIFIED",
        False,
    )
    host = capabilities.detect_host()
    assert host.capabilities["SIGNTOOL"] is False
