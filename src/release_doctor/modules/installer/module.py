"""Installer and upgrade inspection.

Phase 5 statically parses Inno Setup scripts. It never compiles, executes, or
runs an installer, and it never evaluates Inno Setup constants. NSIS, WiX, and
MSI inputs are detected only; deep inspection is reported as unsupported rather
than passed.
"""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path, PurePosixPath

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    Severity,
    SkipReason,
)
from release_doctor.domain.models import (
    CheckResult,
    Evidence,
    Finding,
    Location,
    ModuleError,
    ModuleResult,
)
from release_doctor.engine.context import DiagnosticContext
from release_doctor.io.paths import relative_posix_path
from release_doctor.io.safe_fs import DEFAULT_EXCLUDED_DIRS, scan_files
from release_doctor.modules.support import (
    check_for_findings,
    make_check,
    make_finding,
)
from release_doctor.parsing.iss import IssEntry, IssInfo, IssParseError, first_parameter, parse_iss
from release_doctor.rules.catalog import RuleCatalog

_MODULE_ID = "installer"
_INST_RULES = tuple(f"INST-{index:03d}" for index in range(1, 9))
_MAX_PER_RULE = 20

_SUPPORTED_SUFFIXES = frozenset({".msi", ".nsi", ".wxs"})
_SUPPORTED_LABELS = {
    ".msi": "MSI package",
    ".nsi": "NSIS script",
    ".wxs": "WiX source",
}

_PROTECTED_TOKENS = (
    "{pf}",
    "{pf32}",
    "{pf64}",
    "{commonpf}",
    "{commonpf32}",
    "{commonpf64}",
    "{commonappdata}",
    "{commonprograms}",
    "{commonstartmenu}",
    "{commonstartup}",
    "{commondesktop}",
    "{commonfonts}",
    "{win}",
    "{sys}",
    "c:\\program files",
)
_MACHINE_DEFAULT_TOKENS = (
    "{pf}",
    "{pf32}",
    "{pf64}",
    "{commonpf}",
    "{commonpf32}",
    "{commonpf64}",
)
_USER_DEFAULT_TOKENS = (
    "{userpf}",
    "{localappdata}",
    "{userappdata}",
    "{userprograms}",
)
_USER_DATA_SEGMENTS = frozenset(
    {
        "appdata",
        "cache",
        "config",
        "configs",
        "data",
        "database",
        "db",
        "logs",
        "save",
        "savedata",
        "save_data",
        "saves",
        "settings",
        "user",
        "user-data",
        "user_data",
        "userdata",
        "users",
    }
)
_USER_DATA_SUFFIXES = frozenset(
    {".cfg", ".db", ".ini", ".json", ".log", ".sqlite", ".sqlite3", ".toml", ".yaml", ".yml"}
)
_PRESERVE_FLAGS = ("onlyifdoesntexist", "uninsneveruninstall")


class InstallerModule:
    module_id = _MODULE_ID
    module_name = "Installer and Upgrade Inspector"
    requires: Collection[str] = ("fingerprint",)
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def __init__(self, catalog: RuleCatalog) -> None:
        self._catalog = catalog

    def run(self, context: DiagnosticContext) -> ModuleResult:
        iss_paths, unsupported = _discover_installers(context)
        if not iss_paths and not unsupported:
            return _not_applicable_module(self._catalog)

        findings: list[Finding] = []
        checks: list[CheckResult] = []
        errors: list[ModuleError] = []
        notes: set[str] = set()

        parsed: list[IssInfo] = []
        for path in iss_paths:
            try:
                parsed.append(parse_iss(path, root=context.project_root))
            except IssParseError as exc:
                message = str(exc)
                errors.append(ModuleError(code="SYS-003", message=message, module_id=_MODULE_ID))
                notes.add(message)

        if parsed:
            _add_iss_checks(self._catalog, parsed, findings, checks)
        else:
            for rule_id in _INST_RULES[:7]:
                checks.append(
                    make_check(
                        self._catalog,
                        rule_id,
                        module_id=_MODULE_ID,
                        status=CheckStatus.SKIPPED,
                        skip_reason=SkipReason.UNSUPPORTED_PACKAGER,
                        detail="No statically parseable Inno Setup script was available.",
                    )
                )

        if unsupported:
            labels = sorted({label for _, label in unsupported})
            evidence = tuple(
                Evidence(
                    kind="UNSUPPORTED_INSTALLER",
                    summary=f"{path} is a {label}.",
                )
                for path, label in unsupported[:_MAX_PER_RULE]
            )
            findings.append(
                make_finding(
                    self._catalog,
                    "INST-008",
                    module_id=_MODULE_ID,
                    status=FindingStatus.INFO,
                    severity=Severity.INFO,
                    confidence=Confidence.HIGH,
                    evidence=evidence,
                    file=unsupported[0][0],
                    description=(
                        "The project uses "
                        + ", ".join(labels)
                        + ". Phase 5 inspects Inno Setup only, so installer behavior was "
                        "not verified."
                    ),
                )
            )
            checks.append(
                make_check(
                    self._catalog,
                    "INST-008",
                    module_id=_MODULE_ID,
                    status=CheckStatus.SKIPPED,
                    skip_reason=SkipReason.UNSUPPORTED_PACKAGER,
                    detail=(
                        "NSIS/MSI/WiX detection only; deep installer inspection is "
                        "unsupported in Phase 5."
                    ),
                )
            )
        else:
            checks.append(
                make_check(
                    self._catalog,
                    "INST-008",
                    module_id=_MODULE_ID,
                    status=CheckStatus.NOT_APPLICABLE,
                    detail="No NSIS, WiX, or MSI installer input was detected.",
                )
            )

        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.ERROR if errors else CheckStatus.PASSED,
            checks=tuple(checks),
            findings=tuple(findings),
            errors=tuple(errors),
            notes=tuple(sorted(notes)),
        )


def _discover_installers(
    context: DiagnosticContext,
) -> tuple[tuple[Path, ...], tuple[tuple[str, str], ...]]:
    iss_paths: list[Path] = []
    unsupported: list[tuple[str, str]] = []

    if context.installer_path is not None:
        suffix = context.installer_path.suffix.lower()
        if suffix == ".iss":
            iss_paths.append(context.installer_path)
        else:
            label = _SUPPORTED_LABELS.get(suffix, "installer file")
            unsupported.append((context.installer_path.name, label))

    scan = scan_files(
        context.project_root,
        max_files=context.limits.max_files,
        max_depth=context.limits.max_depth,
        excluded_dirs=DEFAULT_EXCLUDED_DIRS,
    )
    for path in scan.files:
        suffix = path.suffix.lower()
        relative = _relative(path, context.project_root)
        if suffix == ".iss":
            if path not in iss_paths:
                iss_paths.append(path)
        elif suffix in _SUPPORTED_SUFFIXES:
            unsupported.append((relative, _SUPPORTED_LABELS[suffix]))

    return (
        tuple(
            sorted(
                set(iss_paths),
                key=lambda item: _relative(item, context.project_root),
            )
        ),
        tuple(sorted(set(unsupported))),
    )


def _add_iss_checks(
    catalog: RuleCatalog,
    parsed: list[IssInfo],
    findings: list[Finding],
    checks: list[CheckResult],
) -> None:
    def add(rule_id: str, values: list[Finding], passed: str) -> None:
        findings.extend(values)
        checks.append(
            check_for_findings(
                catalog,
                rule_id,
                module_id=_MODULE_ID,
                findings=tuple(values),
                passed_detail=passed,
            )
        )

    add(
        "INST-001",
        _inst_001(catalog, parsed),
        "No lowest-privilege write to a protected location was found.",
    )
    add(
        "INST-002",
        _inst_002(catalog, parsed),
        "No user-data directory is placed under the installation directory.",
    )
    add(
        "INST-003",
        _inst_003(catalog, parsed),
        "No upgrade-visible configuration file overwrite was found.",
    )
    add(
        "INST-004",
        _inst_004(catalog, parsed),
        "The uninstaller does not delete apparent user data.",
    )
    add(
        "INST-005",
        _inst_005(catalog, parsed),
        "The uninstaller is enabled.",
    )
    add(
        "INST-006",
        _inst_006(catalog, parsed),
        "Application version metadata is declared.",
    )
    add(
        "INST-007",
        _inst_007(catalog, parsed),
        "Per-user and per-machine install settings are consistent.",
    )


def _inst_001(catalog: RuleCatalog, parsed: list[IssInfo]) -> list[Finding]:
    values: list[Finding] = []
    for info in parsed:
        privileges = (info.setup_directive("PrivilegesRequired") or "").strip().lower()
        if privileges not in {"lowest", "none"}:
            continue
        for entry in (*info.section("Files"), *info.section("Dirs")):
            destination = _destination(entry)
            if not _is_protected(destination):
                continue
            values.append(
                _finding(
                    catalog,
                    "INST-001",
                    status=FindingStatus.FAILED,
                    severity=Severity.HIGH,
                    confidence=Confidence.HIGH,
                    file=info.path,
                    line=entry.line,
                    summary=(
                        f"PrivilegesRequired={privileges} writes to protected location "
                        f"{destination!r}."
                    ),
                    description=(
                        "The installer requests the lowest privilege level but writes to a "
                        "machine-wide location that normally requires elevation."
                    ),
                )
            )
            if len(values) >= _MAX_PER_RULE:
                return values
    return values


def _inst_002(catalog: RuleCatalog, parsed: list[IssInfo]) -> list[Finding]:
    values: list[Finding] = []
    for info in parsed:
        seen: set[str] = set()
        for section in ("Dirs", "Files"):
            for entry in info.section(section):
                destination = _destination(entry)
                normalized = _normalize_path(destination)
                if not destination or normalized in seen:
                    continue
                if not _under_app(destination) or not _has_user_data_hint(destination):
                    continue
                seen.add(normalized)
                values.append(
                    _finding(
                        catalog,
                        "INST-002",
                        status=FindingStatus.WARNING,
                        severity=Severity.HIGH,
                        confidence=Confidence.MEDIUM,
                        file=info.path,
                        line=entry.line,
                        summary=(f"User-data path {destination!r} is created under the app."),
                        description=(
                            "The installer creates a directory or copies files into a path "
                            "that appears to hold user data under the application "
                            "installation directory."
                        ),
                    )
                )
                if len(values) >= _MAX_PER_RULE:
                    return values
    return values


def _inst_003(catalog: RuleCatalog, parsed: list[IssInfo]) -> list[Finding]:
    values: list[Finding] = []
    for info in parsed:
        for entry in info.section("Files"):
            destination = _destination(entry)
            if not _under_app(destination):
                continue
            candidate = _destination_with_name(entry)
            if not _has_user_data_hint(candidate):
                continue
            flags = (first_parameter(entry, "flags") or "").lower()
            if any(flag in flags for flag in _PRESERVE_FLAGS):
                continue
            values.append(
                _finding(
                    catalog,
                    "INST-003",
                    status=FindingStatus.FAILED,
                    severity=Severity.CRITICAL,
                    confidence=Confidence.MEDIUM,
                    file=info.path,
                    line=entry.line,
                    summary=(
                        f"{candidate!r} is copied to {destination!r} without an "
                        "onlyifdoesntexist flag."
                    ),
                    description=(
                        "An upgrade may overwrite a configuration or data file that the "
                        "user has changed."
                    ),
                )
            )
            if len(values) >= _MAX_PER_RULE:
                return values
    return values


def _inst_004(catalog: RuleCatalog, parsed: list[IssInfo]) -> list[Finding]:
    values: list[Finding] = []
    for info in parsed:
        user_data_paths = _user_data_paths(info)
        for entry in info.section("UninstallDelete"):
            name = first_parameter(entry, "name") or ""
            if not name:
                continue
            if _is_whole_app_path(name):
                if not user_data_paths:
                    continue
                listed = ", ".join(repr(path) for path in user_data_paths[:3])
                if len(user_data_paths) > 3:
                    listed += f", and {len(user_data_paths) - 3} more"
                values.append(
                    _finding(
                        catalog,
                        "INST-004",
                        status=FindingStatus.WARNING,
                        severity=Severity.HIGH,
                        confidence=Confidence.MEDIUM,
                        file=info.path,
                        line=entry.line,
                        summary=(
                            f"The uninstaller deletes the entire installation directory "
                            f"{name!r}; apparent user-data paths: {listed}."
                        ),
                        description=(
                            "The uninstaller removes the whole {app} directory, and the "
                            "installer also creates paths that appear to hold user data "
                            "inside it. Uninstalling may therefore delete data the user "
                            "expects to keep. This is a conservative heuristic: the paths "
                            "may be defaults or read-only assets rather than data the user "
                            "can change."
                        ),
                    )
                )
                if len(values) >= _MAX_PER_RULE:
                    return values
                continue
            if not _has_user_data_hint(name):
                continue
            values.append(
                _finding(
                    catalog,
                    "INST-004",
                    status=FindingStatus.WARNING,
                    severity=Severity.HIGH,
                    confidence=Confidence.MEDIUM,
                    file=info.path,
                    line=entry.line,
                    summary=f"The uninstaller deletes {name!r}.",
                    description=(
                        "The uninstaller deletes a path that appears to contain user data "
                        "or configuration."
                    ),
                )
            )
            if len(values) >= _MAX_PER_RULE:
                return values
    return values


def _inst_005(catalog: RuleCatalog, parsed: list[IssInfo]) -> list[Finding]:
    values: list[Finding] = []
    for info in parsed:
        uninstallable = (info.setup_directive("Uninstallable") or "").strip().lower()
        if uninstallable != "no":
            continue
        values.append(
            _finding(
                catalog,
                "INST-005",
                status=FindingStatus.FAILED,
                severity=Severity.MEDIUM,
                confidence=Confidence.HIGH,
                file=info.path,
                summary="Uninstallable=no disables the uninstaller.",
                description=(
                    "The installer disables the uninstaller, so users cannot remove the "
                    "application through the normal Windows mechanism."
                ),
            )
        )
    return values


def _inst_006(catalog: RuleCatalog, parsed: list[IssInfo]) -> list[Finding]:
    values: list[Finding] = []
    for info in parsed:
        version = (info.setup_directive("AppVersion") or "").strip()
        if version:
            continue
        values.append(
            _finding(
                catalog,
                "INST-006",
                status=FindingStatus.WARNING,
                severity=Severity.LOW,
                confidence=Confidence.HIGH,
                file=info.path,
                summary="The [Setup] section has no AppVersion directive.",
                description=(
                    "The installer script does not declare AppVersion, so Add/Remove "
                    "Programs cannot show a meaningful version."
                ),
            )
        )
    return values


def _inst_007(catalog: RuleCatalog, parsed: list[IssInfo]) -> list[Finding]:
    values: list[Finding] = []
    for info in parsed:
        privileges = (info.setup_directive("PrivilegesRequired") or "").strip().lower()
        default_dir = (info.setup_directive("DefaultDirName") or "").lower()
        if not default_dir:
            continue
        if privileges in {"lowest", "none"} and any(
            token in default_dir for token in _MACHINE_DEFAULT_TOKENS
        ):
            values.append(
                _finding(
                    catalog,
                    "INST-007",
                    status=FindingStatus.WARNING,
                    severity=Severity.MEDIUM,
                    confidence=Confidence.MEDIUM,
                    file=info.path,
                    summary=(
                        f"PrivilegesRequired={privileges} uses a machine-wide default directory."
                    ),
                    description=(
                        "The installer mixes a per-user privilege level with a machine-wide "
                        "default directory."
                    ),
                )
            )
        elif privileges in {"admin", "poweruser"} and any(
            token in default_dir for token in _USER_DEFAULT_TOKENS
        ):
            values.append(
                _finding(
                    catalog,
                    "INST-007",
                    status=FindingStatus.WARNING,
                    severity=Severity.MEDIUM,
                    confidence=Confidence.MEDIUM,
                    file=info.path,
                    summary=(f"PrivilegesRequired={privileges} uses a per-user default directory."),
                    description=(
                        "The installer mixes an elevated privilege level with a per-user "
                        "default directory."
                    ),
                )
            )
    return values


def _destination(entry: IssEntry) -> str:
    return first_parameter(entry, "destdir") or first_parameter(entry, "name") or ""


def _destination_with_name(entry: IssEntry) -> str:
    destination = _destination(entry)
    dest_name = first_parameter(entry, "destname")
    if dest_name:
        return f"{destination}\\{dest_name}"
    source = first_parameter(entry, "source") or ""
    return f"{destination}\\{PurePosixPath(source.replace(chr(92), '/')).name}"


def _user_data_paths(info: IssInfo) -> tuple[str, ...]:
    """Return apparent user-data destinations created inside ``{app}``.

    ``[Files]`` destinations are combined with ``DestName`` (or the source file
    name) so a configuration file copied directly into ``{app}`` is still
    visible. Source directories are never used on their own.
    """
    paths: dict[str, str] = {}
    for section in ("Dirs", "Files"):
        for entry in info.section(section):
            destination = (
                _destination_with_name(entry) if section == "Files" else _destination(entry)
            )
            if not destination or not _under_app(destination):
                continue
            if not _has_user_data_hint(destination):
                continue
            paths.setdefault(_normalize_path(destination), destination)
    return tuple(paths[key] for key in sorted(paths))


def _normalize_path(path: str) -> str:
    normalized = path.strip().strip('"').replace("/", "\\").lower()
    while "\\\\" in normalized:
        normalized = normalized.replace("\\\\", "\\")
    return normalized.rstrip("\\")


def _is_protected(path: str) -> bool:
    lowered = path.lower()
    return any(token in lowered for token in _PROTECTED_TOKENS)


def _under_app(path: str) -> bool:
    lowered = _normalize_path(path)
    return lowered == "{app}" or lowered.startswith("{app}\\")


def _is_whole_app_path(path: str) -> bool:
    normalized = _normalize_path(path)
    for suffix in ("\\*", "\\*.*"):
        if normalized.endswith(suffix):
            return normalized[: -len(suffix)] == "{app}"
    return normalized == "{app}"


def _has_user_data_hint(path: str) -> bool:
    lowered = _normalize_path(path)
    segments = [segment for segment in lowered.split("\\") if segment]
    if any(segment in _USER_DATA_SEGMENTS for segment in segments):
        return True
    suffix = PurePosixPath(lowered).suffix
    return suffix in _USER_DATA_SUFFIXES


def _finding(
    catalog: RuleCatalog,
    rule_id: str,
    *,
    status: FindingStatus,
    severity: Severity,
    confidence: Confidence,
    file: str,
    summary: str,
    description: str,
    line: int | None = None,
) -> Finding:
    return make_finding(
        catalog,
        rule_id,
        module_id=_MODULE_ID,
        status=status,
        severity=severity,
        confidence=confidence,
        evidence=(Evidence(kind="INNO_SETUP", summary=summary),),
        file=file,
        location=None if line is None else Location(line=line),
        description=description,
    )


def _relative(path: Path, root: Path) -> str:
    return relative_posix_path(path, root)


def _not_applicable_module(catalog: RuleCatalog) -> ModuleResult:
    return ModuleResult(
        module_id=_MODULE_ID,
        module_name="Installer and Upgrade Inspector",
        status=CheckStatus.NOT_APPLICABLE,
        checks=tuple(
            make_check(
                catalog,
                rule_id,
                module_id=_MODULE_ID,
                status=CheckStatus.NOT_APPLICABLE,
                detail="No installer configuration was detected.",
            )
            for rule_id in _INST_RULES
        ),
        notes=("no Inno Setup, NSIS, WiX, or MSI installer input was detected",),
    )
