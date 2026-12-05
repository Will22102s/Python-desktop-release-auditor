"""Release-artifact inspection.

Phase 4 traverses the release directory, parses PE headers, and checks the
expected executable, runtime files, development artifacts, and layout. It never
launches the executable, imports packaged modules, or extracts archives.
"""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path, PurePosixPath

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    HostOS,
    PackagerMode,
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
from release_doctor.modules.support import (
    check_for_findings,
    expected_executable_name,
    make_check,
    make_finding,
    select_main_executable,
)
from release_doctor.parsing.artifact import (
    ArtifactFile,
    ArtifactInventory,
    empty_directories,
    scan_artifact,
)
from release_doctor.parsing.pe import PeInfo, parse_pe
from release_doctor.parsing.pyinstaller_spec import (
    SpecInfo,
    find_spec_files,
    inspect_spec,
)
from release_doctor.rules.catalog import RuleCatalog

_MODULE_ID = "artifacts"
_ART_RULES = (
    "ART-001",
    "ART-002",
    "ART-003",
    "ART-004",
    "ART-005",
    "ART-006",
    "ART-007",
    "ART-008",
)
_SUPPORTED_PACKAGERS = frozenset({"PyInstaller", "Flet"})
_DEVELOPMENT_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".mypy_cache",
        ".nox",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".venv",
        "__pycache__",
        "env",
        "node_modules",
        "test",
        "tests",
        "venv",
    }
)
_DEVELOPMENT_SUFFIXES = frozenset(
    {".exp", ".ilk", ".log", ".pdb", ".py", ".pyc", ".pyo", ".spec", ".tmp"}
)
_DEVELOPMENT_FILES = frozenset(
    {
        ".env",
        ".gitattributes",
        ".gitignore",
        "Pipfile",
        "poetry.lock",
        "pyproject.toml",
        "setup.cfg",
        "setup.py",
        "uv.lock",
    }
)
_LARGE_FILE_BYTES = 200 * 1024 * 1024
_MAX_PER_RULE = 20


class ArtifactsModule:
    module_id = _MODULE_ID
    module_name = "Release Artifact Inspector"
    requires: Collection[str] = ("fingerprint",)
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def __init__(self, catalog: RuleCatalog) -> None:
        self._catalog = catalog

    def run(self, context: DiagnosticContext) -> ModuleResult:
        if context.artifact_root is None:
            return _skipped_module(self._catalog, "No release artifact was provided.")

        inventory = scan_artifact(
            context.artifact_root,
            max_files=context.limits.max_files,
            max_depth=context.limits.max_depth,
            max_total_bytes=context.limits.max_total_bytes,
        )
        if inventory.error is not None or not inventory.complete:
            return _artifact_error_module(self._catalog, inventory)

        specs = tuple(
            inspect_spec(path, root=context.project_root)
            for path in find_spec_files(context.project_root)
        )
        expected = expected_executable_name(context.profile, specs)
        main = select_main_executable(inventory, expected, context.target.os)
        pe_info = _parse_main_pe(main, inventory.root)

        findings: list[Finding] = []
        checks: list[CheckResult] = []
        errors: list[ModuleError] = []

        def add(rule_id: str, values: list[Finding], passed: str) -> None:
            findings.extend(values)
            checks.append(
                check_for_findings(
                    self._catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    findings=tuple(values),
                    passed_detail=passed,
                )
            )

        # ART-001: expected executable.
        art_001: list[Finding] = []
        if expected is not None and main is None:
            art_001.append(
                _finding(
                    self._catalog,
                    "ART-001",
                    status=FindingStatus.FAILED,
                    severity=Severity.CRITICAL,
                    confidence=Confidence.HIGH,
                    evidence=(
                        Evidence(
                            kind="EXPECTED_EXECUTABLE",
                            summary=(
                                f"Expected executable {expected!r} was not found in the "
                                "release directory."
                            ),
                        ),
                    ),
                    description=(
                        f"The release directory does not contain the expected executable "
                        f"{expected!r}."
                    ),
                )
            )
        elif expected is None and not inventory.executables():
            art_001.append(
                _finding(
                    self._catalog,
                    "ART-001",
                    status=FindingStatus.FAILED,
                    severity=Severity.CRITICAL,
                    confidence=Confidence.HIGH,
                    evidence=(
                        Evidence(
                            kind="EXPECTED_EXECUTABLE",
                            summary="No executable file was found in the release directory.",
                        ),
                    ),
                    description="The release directory contains no executable file.",
                )
            )
        if expected is None and len(inventory.executables()) > 1:
            checks.append(
                make_check(
                    self._catalog,
                    "ART-001",
                    module_id=_MODULE_ID,
                    status=CheckStatus.SKIPPED,
                    skip_reason=SkipReason.PROFILE_AMBIGUOUS,
                    detail=(
                        "No executable name could be determined and the artifact contains "
                        "multiple executables."
                    ),
                )
            )
        else:
            add(
                "ART-001",
                art_001,
                "The expected executable is present in the release directory.",
            )

        # ART-002: architecture.
        art_002: list[Finding] = []
        if main is None:
            checks.append(
                _not_applicable(
                    self._catalog,
                    "ART-002",
                    "No main executable is available for architecture inspection.",
                )
            )
        elif context.target.os is not HostOS.WINDOWS:
            checks.append(
                _not_applicable(
                    self._catalog,
                    "ART-002",
                    "V1 executable architecture checks are Windows-first.",
                )
            )
        elif context.target.arch == "unknown":
            checks.append(
                make_check(
                    self._catalog,
                    "ART-002",
                    module_id=_MODULE_ID,
                    status=CheckStatus.SKIPPED,
                    skip_reason=SkipReason.TARGET_MISMATCH,
                    detail="The target architecture is unknown.",
                )
            )
        elif pe_info is None or not pe_info.is_pe:
            art_002.append(
                _finding(
                    self._catalog,
                    "ART-002",
                    status=FindingStatus.FAILED,
                    severity=Severity.HIGH,
                    confidence=Confidence.HIGH,
                    evidence=(
                        Evidence(
                            kind="PE_HEADER",
                            summary=(f"{main.path} is not a Windows PE executable."),
                        ),
                    ),
                    file=main.path,
                    description=(
                        "The main executable is not a Windows PE file, so it cannot match "
                        "the selected Windows target."
                    ),
                )
            )
            add("ART-002", art_002, "The executable architecture matches the target.")
        elif pe_info.error is not None:
            errors.append(
                ModuleError(
                    code="SYS-003",
                    message=f"PE header could not be parsed: {pe_info.error}",
                    module_id=_MODULE_ID,
                )
            )
            checks.append(
                make_check(
                    self._catalog,
                    "ART-002",
                    module_id=_MODULE_ID,
                    status=CheckStatus.ERROR,
                    detail=f"PE header could not be parsed: {pe_info.error}",
                )
            )
        elif pe_info.machine_name == context.target.arch:
            add(
                "ART-002",
                art_002,
                f"Executable architecture {pe_info.machine_name} matches the target.",
            )
        else:
            art_002.append(
                _finding(
                    self._catalog,
                    "ART-002",
                    status=FindingStatus.FAILED,
                    severity=Severity.HIGH,
                    confidence=Confidence.HIGH,
                    evidence=(
                        Evidence(
                            kind="PE_MACHINE",
                            summary=(
                                f"{main.path} has PE machine type "
                                f"{pe_info.machine_name or 'unknown'}; target is "
                                f"{context.target.arch}."
                            ),
                        ),
                    ),
                    file=main.path,
                    description=(
                        f"Executable architecture {pe_info.machine_name or 'unknown'} does "
                        f"not match target architecture {context.target.arch}."
                    ),
                )
            )
            add("ART-002", art_002, "The executable architecture matches the target.")

        # ART-003: runtime DLL for one-folder Windows builds.
        if main is None:
            checks.append(
                _not_applicable(
                    self._catalog,
                    "ART-003",
                    "No main executable is available for runtime-library inspection.",
                )
            )
        elif context.target.os is not HostOS.WINDOWS:
            checks.append(
                _not_applicable(
                    self._catalog,
                    "ART-003",
                    "V1 runtime-library checks are Windows-first.",
                )
            )
        elif context.profile.packager not in _SUPPORTED_PACKAGERS:
            checks.append(
                make_check(
                    self._catalog,
                    "ART-003",
                    module_id=_MODULE_ID,
                    status=CheckStatus.NOT_APPLICABLE,
                    detail="The detected packager is not PyInstaller or Flet.",
                )
            )
        else:
            mode = _effective_mode(context, specs)
            if mode is PackagerMode.ONEFILE:
                checks.append(
                    _not_applicable(
                        self._catalog,
                        "ART-003",
                        "A one-file build embeds the Python runtime in the executable.",
                    )
                )
            elif mode is PackagerMode.UNKNOWN:
                checks.append(
                    make_check(
                        self._catalog,
                        "ART-003",
                        module_id=_MODULE_ID,
                        status=CheckStatus.SKIPPED,
                        skip_reason=SkipReason.PROFILE_AMBIGUOUS,
                        detail=(
                            "The PyInstaller one-file/one-folder mode could not be determined."
                        ),
                    )
                )
            else:
                art_003: list[Finding] = []
                if not _has_python_runtime_dll(inventory):
                    art_003.append(
                        _finding(
                            self._catalog,
                            "ART-003",
                            status=FindingStatus.WARNING,
                            severity=Severity.HIGH,
                            confidence=Confidence.MEDIUM,
                            evidence=(
                                Evidence(
                                    kind="RUNTIME_DLL",
                                    summary=(
                                        "No python3*.dll or python*.dll was found in the "
                                        "one-folder artifact."
                                    ),
                                ),
                            ),
                            description=(
                                "A one-folder PyInstaller artifact normally contains the "
                                "Python runtime DLL."
                            ),
                        )
                    )
                add("ART-003", art_003, "A Python runtime DLL is present in the artifact.")

        # ART-004: development artifacts.
        development = _development_artifacts(inventory)
        art_004 = [
            _finding(
                self._catalog,
                "ART-004",
                status=FindingStatus.FAILED,
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
                evidence=(
                    Evidence(
                        kind="DEVELOPMENT_ARTIFACT",
                        summary=f"{path} is a development artifact ({reason}).",
                    ),
                ),
                file=path,
                description=f"Development artifact {path!r} is present in the release directory.",
            )
            for path, reason in development[:_MAX_PER_RULE]
        ]
        add("ART-004", art_004, "No development artifacts were found in the release directory.")

        # ART-005: empty directories.
        empty = empty_directories(inventory)
        art_005 = [
            _finding(
                self._catalog,
                "ART-005",
                status=FindingStatus.INFO,
                severity=Severity.INFO,
                confidence=Confidence.HIGH,
                evidence=(
                    Evidence(
                        kind="EMPTY_DIRECTORY",
                        summary=f"{directory} contains no files.",
                    ),
                ),
                file=directory,
                description=f"Empty directory {directory!r} is present in the release directory.",
            )
            for directory in empty[:_MAX_PER_RULE]
        ]
        add("ART-005", art_005, "No empty directories were found in the release directory.")

        # ART-006: unexpectedly large files.
        large = [item for item in inventory.files if item.size > _LARGE_FILE_BYTES]
        art_006 = [
            _finding(
                self._catalog,
                "ART-006",
                status=FindingStatus.WARNING,
                severity=Severity.LOW,
                confidence=Confidence.MEDIUM,
                evidence=(
                    Evidence(
                        kind="LARGE_FILE",
                        summary=f"{item.path} is {item.size} bytes.",
                    ),
                ),
                file=item.path,
                description=(
                    f"{item.path!r} is larger than the {_LARGE_FILE_BYTES} byte review threshold."
                ),
            )
            for item in large[:_MAX_PER_RULE]
        ]
        add("ART-006", art_006, "No unexpectedly large files were found.")

        # ART-007: Windows executable version metadata.
        if main is None:
            checks.append(
                _not_applicable(
                    self._catalog,
                    "ART-007",
                    "No main executable is available for version-metadata inspection.",
                )
            )
        elif context.target.os is not HostOS.WINDOWS:
            checks.append(
                _not_applicable(
                    self._catalog,
                    "ART-007",
                    "V1 version-metadata checks are Windows-first.",
                )
            )
        elif not context.host.capabilities.get("HOST_WINDOWS", False):
            checks.append(
                make_check(
                    self._catalog,
                    "ART-007",
                    module_id=_MODULE_ID,
                    status=CheckStatus.SKIPPED,
                    skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
                    detail=(
                        "Executable version-resource inspection is a Windows-host capability in V1."
                    ),
                )
            )
        elif pe_info is None or not pe_info.is_pe:
            checks.append(
                _not_applicable(
                    self._catalog,
                    "ART-007",
                    "The main executable is not a PE file.",
                )
            )
        elif pe_info.error is not None:
            _add_pe_error(errors, pe_info.error)
            checks.append(
                make_check(
                    self._catalog,
                    "ART-007",
                    module_id=_MODULE_ID,
                    status=CheckStatus.ERROR,
                    detail=f"PE resource data could not be parsed: {pe_info.error}",
                )
            )
        elif pe_info.version_error is not None:
            _add_pe_error(errors, pe_info.version_error)
            checks.append(
                make_check(
                    self._catalog,
                    "ART-007",
                    module_id=_MODULE_ID,
                    status=CheckStatus.ERROR,
                    detail=f"PE resource data could not be parsed: {pe_info.version_error}",
                )
            )
        else:
            art_007: list[Finding] = []
            if not pe_info.has_version_info:
                art_007.append(
                    _finding(
                        self._catalog,
                        "ART-007",
                        status=FindingStatus.WARNING,
                        severity=Severity.LOW,
                        confidence=Confidence.HIGH,
                        evidence=(
                            Evidence(
                                kind="PE_VERSION_INFO",
                                summary=f"{main.path} has no RT_VERSION resource.",
                            ),
                        ),
                        file=main.path,
                        description=(
                            "The main executable has no PE version resource, so Windows "
                            "cannot display product version metadata."
                        ),
                    )
                )
            add("ART-007", art_007, "Executable version metadata is present.")

        # ART-008: top-level layout.
        if main is None:
            checks.append(
                _not_applicable(
                    self._catalog,
                    "ART-008",
                    "No main executable is available for layout inspection.",
                )
            )
        elif context.profile.packager not in _SUPPORTED_PACKAGERS:
            checks.append(
                make_check(
                    self._catalog,
                    "ART-008",
                    module_id=_MODULE_ID,
                    status=CheckStatus.NOT_APPLICABLE,
                    detail="The detected packager is not PyInstaller or Flet.",
                )
            )
        else:
            art_008: list[Finding] = []
            if "/" in main.path:
                art_008.append(
                    _finding(
                        self._catalog,
                        "ART-008",
                        status=FindingStatus.WARNING,
                        severity=Severity.MEDIUM,
                        confidence=Confidence.MEDIUM,
                        evidence=(
                            Evidence(
                                kind="NESTED_EXECUTABLE",
                                summary=f"The executable is nested at {main.path}.",
                            ),
                        ),
                        file=main.path,
                        description=(
                            "The release executable is nested below the artifact root; the "
                            "packager output directory may be wrapped in an extra directory."
                        ),
                    )
                )
            elif _has_nested_release_dirs(inventory):
                art_008.append(
                    _finding(
                        self._catalog,
                        "ART-008",
                        status=FindingStatus.WARNING,
                        severity=Severity.MEDIUM,
                        confidence=Confidence.MEDIUM,
                        evidence=(
                            Evidence(
                                kind="NESTED_RELEASE_DIR",
                                summary=(
                                    "The release directory contains a nested dist/ or "
                                    "build/ directory."
                                ),
                            ),
                        ),
                        description=(
                            "The release directory contains a nested build or distribution "
                            "directory."
                        ),
                    )
                )
            add("ART-008", art_008, "The release directory layout is expected.")

        notes = set(inventory.warnings)
        if (
            expected
            and main
            and main.name.lower() not in {expected.lower(), f"{expected}.exe".lower()}
        ):
            notes.add(
                f"expected executable name {expected!r} was not found; using the only "
                f"executable {main.path!r}"
            )
        if inventory.skipped_dirs:
            notes.add(
                "artifact inventory skipped development directories: "
                + ", ".join(inventory.skipped_dirs)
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


def _parse_main_pe(main: ArtifactFile | None, root: Path) -> PeInfo | None:
    if main is None:
        return None
    return parse_pe(root / main.path)


def _add_pe_error(errors: list[ModuleError], message: str) -> None:
    if any(error.code == "SYS-003" for error in errors):
        return
    errors.append(
        ModuleError(
            code="SYS-003",
            message=f"PE data could not be parsed: {message}",
            module_id=_MODULE_ID,
        )
    )


def _effective_mode(context: DiagnosticContext, specs: tuple[SpecInfo, ...]) -> PackagerMode:
    modes = {spec.mode for spec in specs if spec.parse_error is None}
    if PackagerMode.ONEFILE in modes:
        return PackagerMode.ONEFILE
    if PackagerMode.ONEDIR in modes:
        return PackagerMode.ONEDIR
    return context.profile.packager_mode or PackagerMode.UNKNOWN


def _has_python_runtime_dll(inventory: ArtifactInventory) -> bool:
    return any(
        item.suffix == ".dll"
        and item.name.lower().startswith("python")
        and item.name.lower().endswith(".dll")
        for item in inventory.files
    )


def _development_artifacts(inventory: ArtifactInventory) -> list[tuple[str, str]]:
    values: list[tuple[str, str]] = []
    for directory in inventory.dirs:
        parts = PurePosixPath(directory).parts
        for part in parts:
            if part in _DEVELOPMENT_DIRS:
                values.append((directory, f"development directory {part}"))
                break
    for item in inventory.files:
        name = item.name
        suffix = item.suffix
        if name in _DEVELOPMENT_FILES:
            values.append((item.path, "development metadata file"))
        elif name.startswith("requirements") and suffix == ".txt":
            values.append((item.path, "requirements file"))
        elif suffix in _DEVELOPMENT_SUFFIXES:
            values.append((item.path, f"development file suffix {suffix}"))
    return sorted(set(values))


def _has_nested_release_dirs(inventory: ArtifactInventory) -> bool:
    for directory in inventory.dirs:
        parts = PurePosixPath(directory).parts
        if parts and parts[0] in {"build", "dist"}:
            return True
    return False


def _finding(
    catalog: RuleCatalog,
    rule_id: str,
    *,
    status: FindingStatus,
    severity: Severity,
    confidence: Confidence,
    evidence: tuple[Evidence, ...],
    file: str | None = None,
    location: Location | None = None,
    description: str | None = None,
) -> Finding:
    return make_finding(
        catalog,
        rule_id,
        module_id=_MODULE_ID,
        status=status,
        evidence=evidence,
        file=file,
        location=location,
        description=description,
        severity=severity,
        confidence=confidence,
    )


def _not_applicable(catalog: RuleCatalog, rule_id: str, detail: str) -> CheckResult:
    return make_check(
        catalog,
        rule_id,
        module_id=_MODULE_ID,
        status=CheckStatus.NOT_APPLICABLE,
        detail=detail,
    )


def _skipped_module(catalog: RuleCatalog, detail: str) -> ModuleResult:
    return ModuleResult(
        module_id=_MODULE_ID,
        module_name="Release Artifact Inspector",
        status=CheckStatus.SKIPPED,
        skip_reason=SkipReason.INPUT_NOT_PROVIDED,
        checks=tuple(
            make_check(
                catalog,
                rule_id,
                module_id=_MODULE_ID,
                status=CheckStatus.SKIPPED,
                skip_reason=SkipReason.INPUT_NOT_PROVIDED,
                detail=detail,
            )
            for rule_id in _ART_RULES
        ),
        notes=(detail,),
    )


def _artifact_error_module(
    catalog: RuleCatalog,
    inventory: ArtifactInventory,
) -> ModuleResult:
    message = inventory.error or "artifact scan did not complete within its configured bounds"
    finding = _finding(
        catalog,
        "SYS-003",
        status=FindingStatus.ERROR,
        severity=Severity.MEDIUM,
        confidence=Confidence.HIGH,
        evidence=(
            Evidence(
                kind="ARTIFACT_SCAN",
                summary=message,
            ),
        ),
        description=(
            "The release artifact could not be inspected completely, so artifact coverage "
            "is incomplete."
        ),
    )
    check = make_check(
        catalog,
        "SYS-003",
        module_id=_MODULE_ID,
        status=CheckStatus.ERROR,
        detail=message,
    )
    return ModuleResult(
        module_id=_MODULE_ID,
        module_name="Release Artifact Inspector",
        status=CheckStatus.ERROR,
        checks=(
            check,
            *(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.SKIPPED,
                    skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
                    detail=message,
                )
                for rule_id in _ART_RULES
            ),
        ),
        findings=(finding,),
        errors=(ModuleError(code="SYS-003", message=message, module_id=_MODULE_ID),),
        notes=inventory.warnings,
    )
