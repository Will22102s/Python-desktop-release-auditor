"""Authenticode boundary tests."""

from __future__ import annotations

from pathlib import Path

from tests.support.pe_builder import build_pe

from release_doctor.parsing.authenticode import (
    STATE_ERROR,
    STATE_EXPIRED,
    STATE_INVALID,
    STATE_UNSIGNED,
    STATE_UNVERIFIED,
    STATE_VALID,
    SigntoolVerifier,
    has_embedded_signature,
    parse_signtool_output,
)
from release_doctor.parsing.pe import parse_pe


def test_unsigned_pe_has_no_certificate_table(tmp_path: Path) -> None:
    path = tmp_path / "unsigned.exe"
    path.write_bytes(build_pe(has_signature=False))
    info = parse_pe(path)
    assert info.is_pe
    assert info.has_signature is False
    assert has_embedded_signature(info) is False


def test_signed_placeholder_has_certificate_table(tmp_path: Path) -> None:
    path = tmp_path / "signed.exe"
    path.write_bytes(build_pe(has_signature=True))
    info = parse_pe(path)
    assert info.has_signature is True


def test_non_pe_has_unknown_signature_state(tmp_path: Path) -> None:
    path = tmp_path / "app.txt"
    path.write_text("not a PE", encoding="utf-8")
    info = parse_pe(path)
    assert info.is_pe is False
    assert info.has_signature is None


def test_parse_signtool_success() -> None:
    output = (
        "Verifying: C:\\build\\App.exe\n"
        "Issued to: Fixture Publisher\n"
        "Successfully verified: C:\\build\\App.exe\n"
        "The signature is timestamped: 2026-01-01 00:00:00\n"
    )
    info = parse_signtool_output(output, returncode=0)
    assert info.state == STATE_VALID
    assert info.signer == "Fixture Publisher"
    assert info.timestamped is True


def test_parse_signtool_unsigned() -> None:
    info = parse_signtool_output("SignTool Error: No signature found.", returncode=1)
    assert info.state == STATE_UNSIGNED


def test_parse_signtool_invalid() -> None:
    info = parse_signtool_output(
        "SignTool Error: A certificate chain could not be built.",
        returncode=1,
    )
    assert info.state == STATE_INVALID


def test_parse_signtool_expired() -> None:
    info = parse_signtool_output(
        "SignTool Error: A certificate in the chain has expired.",
        returncode=1,
    )
    assert info.state == STATE_EXPIRED


def test_parse_signtool_unrecognized_output() -> None:
    info = parse_signtool_output("something unexpected", returncode=0)
    assert info.state == STATE_UNVERIFIED


def test_missing_signtool_binary_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "app.exe"
    path.write_bytes(build_pe())
    info = SigntoolVerifier(tmp_path / "missing-signtool").verify(path)
    assert info.state == STATE_ERROR
