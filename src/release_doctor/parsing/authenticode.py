"""Authenticode verification boundary.

The only external process Phase 5 may run is ``signtool verify`` with a fixed
argument list. It is used solely to report signature facts; it never signs,
timestamps, or executes the inspected file. When the capability is absent the
caller must report ``SKIPPED``/``CAPABILITY_UNAVAILABLE`` rather than guessing.

The committed fixtures contain synthetic PE headers. A valid cryptographic
signature cannot be generated without a certificate and signing tool, so
fixtures exercise the capability boundary with an injected verifier in tests.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from release_doctor.parsing.pe import PeInfo

_MAX_OUTPUT_BYTES = 1024 * 1024
_TIMEOUT_SECONDS = 15.0

STATE_UNSIGNED = "UNSIGNED"
STATE_VALID = "VALID"
STATE_INVALID = "INVALID"
STATE_EXPIRED = "EXPIRED"
STATE_UNVERIFIED = "UNVERIFIED"
STATE_ERROR = "ERROR"

_SIGNER_RE = re.compile(r"Issued to:\s*(.+)", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class SignatureInfo:
    """Signature facts obtained from a verifier or from static PE inspection."""

    state: str
    signer: str | None = None
    timestamped: bool | None = None
    detail: str | None = None

    def __post_init__(self) -> None:
        if self.state not in {
            STATE_UNSIGNED,
            STATE_VALID,
            STATE_INVALID,
            STATE_EXPIRED,
            STATE_UNVERIFIED,
            STATE_ERROR,
        }:
            raise ValueError(f"unknown signature state: {self.state}")

    @property
    def is_signed(self) -> bool:
        return self.state not in {STATE_UNSIGNED, STATE_UNVERIFIED, STATE_ERROR}


class SignatureVerifier(Protocol):
    def verify(self, path: Path) -> SignatureInfo:
        """Return signature facts for a file without executing it."""
        ...


def has_embedded_signature(pe_info: PeInfo) -> bool | None:
    """Return whether a PE has an embedded certificate table.

    ``None`` means the file is not a parseable PE. A ``False`` result is strong
    evidence of an unsigned executable, but catalog signing is not ruled out.
    """
    return pe_info.has_signature


class SigntoolVerifier:
    """Run ``signtool verify /pa /all`` with a fixed argument list."""

    def __init__(self, executable: Path) -> None:
        self._executable = executable

    @classmethod
    def from_host(cls) -> SigntoolVerifier | None:
        for name in ("signtool", "signtool.exe"):
            found = shutil.which(name)
            if found:
                return cls(Path(found))
        return None

    def verify(self, path: Path) -> SignatureInfo:
        try:
            completed = subprocess.run(
                [
                    str(self._executable),
                    "verify",
                    "/pa",
                    "/all",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=_TIMEOUT_SECONDS,
                shell=False,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return SignatureInfo(
                state=STATE_ERROR,
                detail=_summarize(f"{type(exc).__name__}: {exc}"),
            )

        output = _bounded_output(completed.stdout, completed.stderr)
        return parse_signtool_output(output, returncode=completed.returncode)


def parse_signtool_output(output: str, *, returncode: int) -> SignatureInfo:
    """Translate signtool text into signature facts.

    Signtool output is localized on some systems. Only unambiguous English
    markers are used; anything else becomes ``UNVERIFIED`` or ``INVALID``
    instead of a fabricated pass.
    """
    lowered = output.lower()
    signer = _signer(output)

    if "no signature found" in lowered or "is not signed" in lowered:
        return SignatureInfo(state=STATE_UNSIGNED, detail="no embedded signature found")
    if "expired" in lowered or "not yet valid" in lowered:
        return SignatureInfo(
            state=STATE_EXPIRED,
            signer=signer,
            detail="signing certificate is outside its validity period",
        )
    if returncode == 0 and (
        "successfully verified" in lowered or "number of files successfully verified" in lowered
    ):
        return SignatureInfo(
            state=STATE_VALID,
            signer=signer,
            timestamped="timestamp" in lowered,
            detail="signature verified",
        )
    if returncode != 0:
        return SignatureInfo(
            state=STATE_INVALID,
            signer=signer,
            detail=_first_meaningful_line(output),
        )
    return SignatureInfo(
        state=STATE_UNVERIFIED,
        signer=signer,
        detail=_first_meaningful_line(output),
    )


def _bounded_output(stdout: str | None, stderr: str | None) -> str:
    combined = f"{stdout or ''}\n{stderr or ''}"
    if len(combined) > _MAX_OUTPUT_BYTES:
        return combined[:_MAX_OUTPUT_BYTES]
    return combined


def _signer(output: str) -> str | None:
    match = _SIGNER_RE.search(output)
    if match is None:
        return None
    value = _summarize(match.group(1))
    return value or None


def _first_meaningful_line(output: str) -> str:
    for line in output.splitlines():
        collapsed = _summarize(line)
        if collapsed:
            return collapsed
    return "verification did not produce a recognizable result"


def _summarize(value: str) -> str:
    collapsed = _WHITESPACE_RE.sub(" ", value).strip()
    return collapsed[:200]
