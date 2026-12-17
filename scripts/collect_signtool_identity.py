#!/usr/bin/env python3
"""Collect Microsoft SignTool identity evidence without executing SignTool.

This is research tooling for ADR-0027 Increment 2. It is not part of the audit
path and it must never be imported by ``release_doctor``.

It reads the file as data, computes its SHA-256, asks the OS trust provider for
an Authenticode result, and asks Windows PowerShell for file-version and signer
metadata. It never runs ``signtool.exe``.

Run on a Windows host with a genuine Windows SDK installed:

    python scripts/collect_signtool_identity.py --output evidence.json

The output is evidence, not a trust decision. Do not hardcode any value from it
without reviewing the accepted matching policy.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

_SIGNTOOL_NAME = "signtool.exe"
_SDK_SHAPES = (("Windows Kits", "10", "bin"), ("Windows Kits", "8.1", "bin"))
_ARCH_ORDER = ("x64", "x86", "arm64")
_WTD_UI_NONE = 2
_WTD_REVOKE_NONE = 0
_WTD_CHOICE_FILE = 1
_WTD_STATEACTION_VERIFY = 1
_WTD_STATEACTION_CLOSE = 2
_WTD_CACHE_ONLY_URL_RETRIEVAL = 0x00001000
_WTD_REVOCATION_CHECK_NONE = 0x00000010
_WINTRUST_ACTION_GENERIC_VERIFY_V2 = UUID("00aac56b-cd44-11d0-8cc2-00c04fc295ee")


class _Guid(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class _WintrustFileInfo(ctypes.Structure):
    _fields_ = [
        ("cbStruct", ctypes.c_uint32),
        ("pcwszFilePath", ctypes.c_wchar_p),
        ("hFile", ctypes.c_void_p),
        ("pgKnownSubject", ctypes.POINTER(_Guid)),
    ]


class _WintrustData(ctypes.Structure):
    _fields_ = [
        ("cbStruct", ctypes.c_uint32),
        ("pPolicyCallbackData", ctypes.c_void_p),
        ("pSIPClientData", ctypes.c_void_p),
        ("dwUIChoice", ctypes.c_uint32),
        ("fdwRevocationChecks", ctypes.c_uint32),
        ("dwUnionChoice", ctypes.c_uint32),
        ("pFile", ctypes.POINTER(_WintrustFileInfo)),
        ("dwStateAction", ctypes.c_uint32),
        ("hWVTStateData", ctypes.c_void_p),
        ("pwszURLReference", ctypes.c_wchar_p),
        ("dwProvFlags", ctypes.c_uint32),
        ("dwUIContext", ctypes.c_uint32),
        ("pSignatureSettings", ctypes.c_void_p),
    ]


def _guid(value: UUID) -> _Guid:
    return _Guid(
        Data1=value.time_low,
        Data2=value.time_mid,
        Data3=value.time_hi_version,
        Data4=(ctypes.c_ubyte * 8)(*value.bytes[8:]),
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_label(path: Path) -> str:
    """Return a path label relative to the Windows Kits component."""
    parts = path.parts
    for index, part in enumerate(parts):
        if part.lower() == "windows kits":
            return "/".join(parts[index:])
    return path.name


def _sanitize_payload(payload: dict[str, Any], path: Path) -> dict[str, Any]:
    label = _file_label(path)
    absolute = str(path)
    sanitized: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, str):
            sanitized[key] = value.replace(absolute, label)
        else:
            sanitized[key] = value
    return sanitized


def _winverifytrust(path: Path) -> dict[str, Any]:
    wintrust = ctypes.windll.wintrust  # type: ignore[attr-defined]
    wintrust.WinVerifyTrust.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(_Guid),
        ctypes.c_void_p,
    ]
    wintrust.WinVerifyTrust.restype = ctypes.c_long

    file_info = _WintrustFileInfo()
    file_info.cbStruct = ctypes.sizeof(_WintrustFileInfo)
    file_info.pcwszFilePath = str(path)

    data = _WintrustData()
    data.cbStruct = ctypes.sizeof(_WintrustData)
    data.dwUIChoice = _WTD_UI_NONE
    data.fdwRevocationChecks = _WTD_REVOKE_NONE
    data.dwUnionChoice = _WTD_CHOICE_FILE
    data.pFile = ctypes.pointer(file_info)
    data.dwStateAction = _WTD_STATEACTION_VERIFY
    data.dwProvFlags = _WTD_CACHE_ONLY_URL_RETRIEVAL | _WTD_REVOCATION_CHECK_NONE
    action = _guid(_WINTRUST_ACTION_GENERIC_VERIFY_V2)
    result = 0
    try:
        result = int(wintrust.WinVerifyTrust(None, ctypes.byref(action), ctypes.byref(data)))
        return {"result": result, "trusted": result == 0}
    finally:
        data.dwStateAction = _WTD_STATEACTION_CLOSE
        wintrust.WinVerifyTrust(None, ctypes.byref(action), ctypes.byref(data))


def _powershell_script() -> str:
    return r"""
$path = $args[0]
$item = Get-Item -LiteralPath $path
$sig = Get-AuthenticodeSignature -LiteralPath $path
$cert = $sig.SignerCertificate
$ts = $sig.TimeStamperCertificate
$chainStatus = $null
$chainElements = $null
if ($cert) {
  $chain = New-Object System.Security.Cryptography.X509Certificates.X509Chain
  $revocation = [System.Security.Cryptography.X509Certificates.X509RevocationMode]::NoCheck
  $chain.ChainPolicy.RevocationMode = $revocation
  $null = $chain.Build($cert)
  $chainStatus = ($chain.ChainStatus | ForEach-Object { $_.Status.ToString() }) -join ';'
  $chainElements = ($chain.ChainElements | ForEach-Object { $_.Certificate.Subject }) -join ' <- '
}
[pscustomobject]@{
  FileVersion = $item.VersionInfo.FileVersion
  ProductVersion = $item.VersionInfo.ProductVersion
  ProductName = $item.VersionInfo.ProductName
  CompanyName = $item.VersionInfo.CompanyName
  OriginalFilename = $item.VersionInfo.OriginalFilename
  FileDescription = $item.VersionInfo.FileDescription
  SignatureStatus = $sig.Status.ToString()
  SignatureStatusMessage = $sig.StatusMessage
  SignatureType = $sig.SignatureType.ToString()
  SignerSubject = if ($cert) { $cert.Subject } else { $null }
  SignerIssuer = if ($cert) { $cert.Issuer } else { $null }
  SignerThumbprint = if ($cert) { $cert.Thumbprint } else { $null }
  SignerNotBefore = if ($cert) { $cert.NotBefore.ToUniversalTime().ToString('o') } else { $null }
  SignerNotAfter = if ($cert) { $cert.NotAfter.ToUniversalTime().ToString('o') } else { $null }
  TimestamperSubject = if ($ts) { $ts.Subject } else { $null }
  TimestamperThumbprint = if ($ts) { $ts.Thumbprint } else { $null }
  ChainStatus = $chainStatus
  ChainElements = $chainElements
} | ConvertTo-Json -Compress
"""


def _powershell_identity(path: Path) -> dict[str, Any]:
    for shell in ("powershell.exe", "pwsh.exe"):
        try:
            completed = subprocess.run(
                [
                    shell,
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    _powershell_script(),
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            last_error = f"{shell}: {exc}"
            continue
        if completed.returncode != 0:
            last_error = f"{shell}: {completed.stderr.strip()}"
            continue
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            last_error = f"{shell}: invalid JSON: {exc}"
            continue
        if isinstance(payload, dict):
            return _sanitize_payload(payload, path)
        last_error = f"{shell}: unexpected JSON payload"
    return {"error": last_error}


def _find_signtool() -> list[Path]:
    from release_doctor.platform.known_folders import known_folder_paths

    candidates: list[Path] = []
    for base in known_folder_paths().values():
        for parts in _SDK_SHAPES:
            bin_root = base.joinpath(*parts)
            if not bin_root.is_dir():
                continue
            for version in sorted(bin_root.iterdir(), reverse=True):
                if not version.is_dir():
                    continue
                for arch in _ARCH_ORDER:
                    candidate = version / arch / _SIGNTOOL_NAME
                    if candidate.is_file():
                        candidates.append(candidate)
    return candidates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signtool", type=Path, help="explicit signtool.exe path")
    parser.add_argument("--output", type=Path, help="write JSON to this path")
    args = parser.parse_args(argv)

    if os.name != "nt":
        print("error: this evidence collector requires a Windows host", file=sys.stderr)
        return 2

    candidates = [args.signtool] if args.signtool else _find_signtool()
    candidates = [path for path in candidates if path.is_file()]
    if not candidates:
        print(
            "error: no genuine signtool.exe found; install the Windows SDK or pass --signtool",
            file=sys.stderr,
        )
        return 1

    evidence: list[dict[str, Any]] = []
    for path in candidates:
        evidence.append(
            {
                "file": _file_label(path),
                "sha256": _sha256(path),
                "winverifytrust": _winverifytrust(path),
                "powershell": _powershell_identity(path),
            }
        )

    document = {"tool": "release-doctor-signtool-evidence", "candidates": evidence}
    text = json.dumps(document, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
