"""Framework-specific deployment inspection.

Phase 4 inspects Qt, Tkinter, and Flet usage statically. Artifact-dependent
checks run only when a release directory is supplied; they never execute the
application or its packaged libraries.
"""

from __future__ import annotations

import posixpath
from collections.abc import Collection
from pathlib import Path, PurePosixPath

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    HostOS,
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
    ProjectProfile,
)
from release_doctor.engine.context import DiagnosticContext
from release_doctor.modules.support import check_for_findings, make_check, make_finding
from release_doctor.parsing.artifact import ArtifactInventory, scan_artifact
from release_doctor.parsing.framework_usage import (
    FrameworkReference,
    FrameworkScan,
    is_builtin_tk_theme,
    scan_framework_usage,
)
from release_doctor.rules.catalog import RuleCatalog

_MODULE_ID = "framework"
_QT_RULES = ("QT-001", "QT-002", "QT-003", "QT-004", "QT-005", "QT-006")
_TK_RULES = ("TK-001", "TK-002", "TK-003")
_FLET_RULES = ("FLET-001", "FLET-002", "FLET-003")
_QT_CORE_LIBRARIES = frozenset({"qt5core.dll", "qt5cored.dll", "qt6core.dll", "qt6cored.dll"})
_QT_PLATFORM_PLUGINS = frozenset({"qwindows.dll", "qwindowsd.dll"})
_QT_IMAGE_PLUGINS = frozenset(
    {
        "qgif.dll",
        "qico.dll",
        "qjpeg.dll",
        "qsvg.dll",
        "qtiff.dll",
        "qwebp.dll",
    }
)
_TCL_TK_MARKERS = ("tcl8", "tcl9", "tk8", "tk9", "_tcl_data", "_tk_data")
_TCL_TK_LIBRARIES = (
    "tcl86t.dll",
    "tk86t.dll",
    "tcl90t.dll",
    "tk90t.dll",
    "libtcl",
    "libtk",
)


class FrameworkModule:
    module_id = _MODULE_ID
    module_name = "Framework Deployment Inspector"
    requires: Collection[str] = ("fingerprint",)
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def __init__(self, catalog: RuleCatalog) -> None:
        self._catalog = catalog

    def run(self, context: DiagnosticContext) -> ModuleResult:
        scan = scan_framework_usage(
            context.project_root,
            max_files=context.limits.max_files,
            max_depth=context.limits.max_depth,
            max_file_size=context.limits.max_file_size_bytes,
        )
        frameworks = _applicable_frameworks(context.profile)
        artifact = (
            scan_artifact(
                context.artifact_root,
                max_files=context.limits.max_files,
                max_depth=context.limits.max_depth,
                max_total_bytes=context.limits.max_total_bytes,
            )
            if context.artifact_root is not None
            else None
        )

        findings: list[Finding] = []
        checks: list[CheckResult] = []

        qt_findings, qt_checks = _qt_checks(self._catalog, context, scan, artifact, frameworks)
        findings.extend(qt_findings)
        checks.extend(qt_checks)

        tk_findings, tk_checks = _tk_checks(self._catalog, context, scan, artifact, frameworks)
        findings.extend(tk_findings)
        checks.extend(tk_checks)

        flet_findings, flet_checks = _flet_checks(self._catalog, context, scan, frameworks)
        findings.extend(flet_findings)
        checks.extend(flet_checks)

        errors: tuple[ModuleError, ...] = ()
        notes = list(scan.warnings)
        if scan.parse_errors:
            errors = (
                ModuleError(
                    code="SYS-003",
                    message=(
                        f"{len(scan.parse_errors)} Python file(s) could not be parsed for "
                        "framework usage."
                    ),
                    module_id=self.module_id,
                ),
            )
            notes.append("framework source parsing was incomplete")
        if "Flet" in frameworks:
            notes.append(
                "Flet support is partial; Flutter and flet build internals are not inspected."
            )

        status, skip_reason = _module_status(checks, errors)
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=status,
            checks=tuple(checks),
            findings=tuple(findings),
            errors=errors,
            notes=tuple(sorted(set(notes))),
            skip_reason=skip_reason,
        )


def _module_status(
    checks: list[CheckResult],
    errors: tuple[ModuleError, ...],
) -> tuple[CheckStatus, SkipReason | None]:
    if errors:
        return CheckStatus.ERROR, None
    executed = [
        check
        for check in checks
        if check.status
        in {CheckStatus.PASSED, CheckStatus.FAILED, CheckStatus.WARNING, CheckStatus.ERROR}
    ]
    if not executed and any(check.status is CheckStatus.SKIPPED for check in checks):
        reason = next(
            (check.skip_reason for check in checks if check.status is CheckStatus.SKIPPED),
            SkipReason.DISABLED_BY_CONFIG,
        )
        return CheckStatus.SKIPPED, reason
    if checks and all(check.status is CheckStatus.NOT_APPLICABLE for check in checks):
        return CheckStatus.NOT_APPLICABLE, None
    return CheckStatus.PASSED, None


def _applicable_frameworks(profile: ProjectProfile) -> dict[str, Confidence]:
    if profile.framework is not None:
        confidence = profile.framework_confidence or Confidence.MEDIUM
        return {profile.framework: confidence}
    return {candidate: Confidence.MEDIUM for candidate in profile.frameworks}


def _qt_checks(
    catalog: RuleCatalog,
    context: DiagnosticContext,
    scan: FrameworkScan,
    artifact: ArtifactInventory | None,
    frameworks: dict[str, Confidence],
) -> tuple[list[Finding], list[CheckResult]]:
    qt = [framework for framework in frameworks if framework in {"PySide6", "PyQt6"}]
    if not qt:
        return [], [
            _not_applicable(catalog, rule_id, "No Qt framework detected.") for rule_id in _QT_RULES
        ]
    base_confidence = Confidence.MEDIUM if len(qt) > 1 else frameworks[qt[0]]
    if not any(root in {"PySide6", "PyQt6"} for root in scan.imports):
        return [], [
            _skipped(
                catalog,
                rule_id,
                SkipReason.PROFILE_AMBIGUOUS,
                "Qt was detected from project metadata, but no first-party Qt import "
                "was found; the artifact's Qt requirements cannot be proven.",
            )
            for rule_id in _QT_RULES
        ]
    references = [item for item in scan.references if item.framework == "Qt"]
    image_refs = [item for item in references if item.kind == "qt_image"]
    qml_refs = [item for item in references if item.kind == "qt_qml"]
    translation_refs = [
        item for item in references if item.kind in {"qt_translation", "qt_translation_locale"}
    ]
    plugin_path_refs = [item for item in references if item.kind == "qt_plugin_path"]

    findings: list[Finding] = []
    checks: list[CheckResult] = []

    missing = _artifact_unavailable(artifact)
    if missing is not None:
        checks.extend(_skipped(catalog, rule_id, missing[0], missing[1]) for rule_id in _QT_RULES)
        return [], checks
    assert artifact is not None

    if context.target.os is not HostOS.WINDOWS:
        checks.extend(
            _not_applicable(
                catalog,
                rule_id,
                "V1 deep Qt artifact checks are Windows-first; the selected target is not Windows.",
            )
            for rule_id in _QT_RULES
        )
        return [], checks

    # QT-001: platform plugin.
    plugin_findings: list[Finding] = []
    if not _has_any_name(artifact, _QT_PLATFORM_PLUGINS):
        plugin_findings.append(
            _finding(
                catalog,
                "QT-001",
                status=FindingStatus.FAILED,
                severity=Severity.HIGH,
                confidence=_lower(Confidence.HIGH, base_confidence),
                evidence=(
                    Evidence(
                        kind="QT_PLATFORM_PLUGIN",
                        summary=(
                            "No qwindows.dll or qwindowsd.dll was found in the inspected artifact."
                        ),
                    ),
                ),
                description=(
                    "The Qt platform plugin required for a Windows GUI application is "
                    "absent from the release artifact."
                ),
            )
        )
    findings.extend(plugin_findings)
    checks.append(
        check_for_findings(
            catalog,
            "QT-001",
            module_id=_MODULE_ID,
            findings=tuple(plugin_findings),
            passed_detail="The Windows Qt platform plugin is present in the artifact.",
        )
    )

    # QT-002: core library.
    core_findings: list[Finding] = []
    if not _has_any_name(artifact, _QT_CORE_LIBRARIES):
        core_findings.append(
            _finding(
                catalog,
                "QT-002",
                status=FindingStatus.FAILED,
                severity=Severity.HIGH,
                confidence=_lower(Confidence.HIGH, base_confidence),
                evidence=(
                    Evidence(
                        kind="QT_CORE_LIBRARY",
                        summary="No Qt5Core.dll or Qt6Core.dll was found in the artifact.",
                    ),
                ),
                description=(
                    "The Qt core shared library required to start a PySide6 or PyQt6 "
                    "application is absent from the release artifact."
                ),
            )
        )
    findings.extend(core_findings)
    checks.append(
        check_for_findings(
            catalog,
            "QT-002",
            module_id=_MODULE_ID,
            findings=tuple(core_findings),
            passed_detail="A Qt core library is present in the artifact.",
        )
    )

    # QT-003: image-format plugins.
    if not image_refs:
        checks.append(
            _not_applicable(
                catalog,
                "QT-003",
                "No Qt image-loading API was found in first-party source.",
            )
        )
    else:
        image_findings: list[Finding] = []
        if not _has_image_plugin(artifact):
            image_findings.append(
                _finding(
                    catalog,
                    "QT-003",
                    status=FindingStatus.WARNING,
                    severity=Severity.MEDIUM,
                    confidence=_lower(Confidence.MEDIUM, base_confidence),
                    evidence=tuple(
                        _reference_evidence(item, "QT_IMAGE_REFERENCE") for item in image_refs[:8]
                    ),
                    file=image_refs[0].file,
                    location=_location(image_refs[0]),
                    description=(
                        "Qt image-loading APIs are used, but the artifact has no "
                        "imageformats plugin directory or common image plugin."
                    ),
                )
            )
        findings.extend(image_findings)
        checks.append(
            check_for_findings(
                catalog,
                "QT-003",
                module_id=_MODULE_ID,
                findings=tuple(image_findings),
                passed_detail="A Qt image-format plugin is present in the artifact.",
            )
        )

    # QT-004: explicit plugin paths.
    if not plugin_path_refs:
        checks.append(
            _not_applicable(
                catalog,
                "QT-004",
                "No explicit Qt library path was found in first-party source.",
            )
        )
    else:
        path_findings = [
            _finding(
                catalog,
                "QT-004",
                status=FindingStatus.WARNING,
                severity=Severity.MEDIUM,
                confidence=_lower(Confidence.MEDIUM, base_confidence),
                evidence=(_reference_evidence(reference, "QT_PLUGIN_PATH"),),
                file=reference.file,
                location=_location(reference),
                description=(
                    f"Explicit Qt library path {reference.path!r} is not present in the "
                    "inspected artifact."
                ),
            )
            for reference in plugin_path_refs
            if reference.path and not _artifact_contains(artifact, reference.path)
        ]
        findings.extend(path_findings)
        checks.append(
            check_for_findings(
                catalog,
                "QT-004",
                module_id=_MODULE_ID,
                findings=tuple(path_findings),
                passed_detail="Explicit Qt library paths are present in the artifact.",
            )
        )

    # QT-005: QML resources.
    if not qml_refs:
        checks.append(
            _not_applicable(catalog, "QT-005", "No literal QML load was found in source.")
        )
    else:
        qml_findings = [
            _finding(
                catalog,
                "QT-005",
                status=FindingStatus.WARNING,
                severity=Severity.MEDIUM,
                confidence=_lower(Confidence.MEDIUM, base_confidence),
                evidence=(_reference_evidence(reference, "QML_REFERENCE"),),
                file=reference.file,
                location=_location(reference),
                description=(
                    f"QML file {reference.path!r} is loaded by source but is absent from "
                    "the inspected artifact."
                ),
            )
            for reference in qml_refs
            if reference.path and not _artifact_contains(artifact, reference.path)
        ]
        findings.extend(qml_findings)
        checks.append(
            check_for_findings(
                catalog,
                "QT-005",
                module_id=_MODULE_ID,
                findings=tuple(qml_findings),
                passed_detail="Referenced QML files are present in the artifact.",
            )
        )

    # QT-006: translations.
    if not translation_refs:
        checks.append(
            _not_applicable(
                catalog,
                "QT-006",
                "No Qt translation file or locale reference was found in source.",
            )
        )
    else:
        translation_findings = _translation_findings(
            catalog, artifact, translation_refs, base_confidence
        )
        findings.extend(translation_findings)
        checks.append(
            check_for_findings(
                catalog,
                "QT-006",
                module_id=_MODULE_ID,
                findings=tuple(translation_findings),
                passed_detail="Referenced Qt translation files are present in the artifact.",
            )
        )

    return findings, checks


def _tk_checks(
    catalog: RuleCatalog,
    context: DiagnosticContext,
    scan: FrameworkScan,
    artifact: ArtifactInventory | None,
    frameworks: dict[str, Confidence],
) -> tuple[list[Finding], list[CheckResult]]:
    if "Tkinter" not in frameworks:
        return [], [
            _not_applicable(catalog, rule_id, "No Tkinter framework detected.")
            for rule_id in _TK_RULES
        ]
    base_confidence = frameworks["Tkinter"]
    references = [item for item in scan.references if item.framework == "Tkinter"]
    icon_refs = [item for item in references if item.kind == "tk_icon"]
    theme_refs = [item for item in references if item.kind == "tk_theme"]

    findings: list[Finding] = []
    checks: list[CheckResult] = []

    missing = _artifact_unavailable(artifact)
    if missing is not None:
        checks.extend(_skipped(catalog, rule_id, missing[0], missing[1]) for rule_id in _TK_RULES)
        return [], checks
    assert artifact is not None

    # TK-001: Tcl/Tk runtime data.
    tk_findings: list[Finding] = []
    if not _has_tcl_tk_data(artifact):
        tk_findings.append(
            _finding(
                catalog,
                "TK-001",
                status=FindingStatus.FAILED,
                severity=Severity.HIGH,
                confidence=_lower(Confidence.HIGH, base_confidence),
                evidence=(
                    Evidence(
                        kind="TCL_TK_DATA",
                        summary=(
                            "No Tcl/Tk data directory or Tcl/Tk shared library was found "
                            "in the inspected artifact."
                        ),
                    ),
                ),
                description=(
                    "A Tkinter application cannot start without the Tcl/Tk runtime data "
                    "and libraries in the release artifact."
                ),
            )
        )
    findings.extend(tk_findings)
    checks.append(
        check_for_findings(
            catalog,
            "TK-001",
            module_id=_MODULE_ID,
            findings=tuple(tk_findings),
            passed_detail="Tcl/Tk runtime data is present in the artifact.",
        )
    )

    # TK-002: icon and image resources.
    if not icon_refs:
        checks.append(
            _not_applicable(
                catalog,
                "TK-002",
                "No literal Tkinter icon or image reference was found in source.",
            )
        )
    else:
        icon_findings = [
            _finding(
                catalog,
                "TK-002",
                status=FindingStatus.FAILED,
                severity=Severity.MEDIUM,
                confidence=_lower(Confidence.HIGH, base_confidence),
                evidence=(_reference_evidence(reference, "TK_ICON_REFERENCE"),),
                file=reference.file,
                location=_location(reference),
                description=(
                    f"Tkinter icon or image {reference.path!r} is referenced by source but "
                    "is absent from the inspected artifact."
                ),
            )
            for reference in icon_refs
            if reference.path and not _artifact_contains(artifact, reference.path)
        ]
        findings.extend(icon_findings)
        checks.append(
            check_for_findings(
                catalog,
                "TK-002",
                module_id=_MODULE_ID,
                findings=tuple(icon_findings),
                passed_detail="Referenced Tkinter icons and images are present in the artifact.",
            )
        )

    # TK-003: custom themes.
    custom_themes = [
        reference
        for reference in theme_refs
        if reference.path and not is_builtin_tk_theme(reference.path)
    ]
    if not theme_refs:
        checks.append(
            _not_applicable(catalog, "TK-003", "No Tk theme selection was found in source.")
        )
    elif not custom_themes:
        checks.append(
            make_check(
                catalog,
                "TK-003",
                module_id=_MODULE_ID,
                status=CheckStatus.PASSED,
                detail="Only built-in Tk themes are selected.",
            )
        )
    else:
        theme_findings = [
            _finding(
                catalog,
                "TK-003",
                status=FindingStatus.WARNING,
                severity=Severity.LOW,
                confidence=_lower(Confidence.MEDIUM, base_confidence),
                evidence=(_reference_evidence(reference, "TK_THEME_REFERENCE"),),
                file=reference.file,
                location=_location(reference),
                description=(
                    f"Custom Tk theme {reference.path!r} is selected but no matching theme "
                    "data was found in the artifact."
                ),
            )
            for reference in custom_themes
            if reference.path and not _artifact_contains(artifact, reference.path)
        ]
        findings.extend(theme_findings)
        checks.append(
            check_for_findings(
                catalog,
                "TK-003",
                module_id=_MODULE_ID,
                findings=tuple(theme_findings),
                passed_detail="Referenced custom Tk themes are present in the artifact.",
            )
        )

    return findings, checks


def _flet_checks(
    catalog: RuleCatalog,
    context: DiagnosticContext,
    scan: FrameworkScan,
    frameworks: dict[str, Confidence],
) -> tuple[list[Finding], list[CheckResult]]:
    if "Flet" not in frameworks:
        return [], [
            _not_applicable(catalog, rule_id, "No Flet framework detected.")
            for rule_id in _FLET_RULES
        ]
    base_confidence = frameworks["Flet"]
    findings: list[Finding] = []
    checks: list[CheckResult] = []

    # FLET-001: flet build detection.
    if scan.flet_build:
        finding = _finding(
            catalog,
            "FLET-001",
            status=FindingStatus.INFO,
            severity=Severity.INFO,
            confidence=Confidence.HIGH,
            evidence=(
                Evidence(
                    kind="FLET_BUILD",
                    summary=("pyproject.toml [tool.flet] contains flet build configuration keys."),
                ),
            ),
            description=(
                "The project uses the flet build toolchain. V1 does not inspect Flutter "
                "or native flet build internals."
            ),
        )
        findings.append(finding)
        checks.append(
            make_check(
                catalog,
                "FLET-001",
                module_id=_MODULE_ID,
                status=CheckStatus.SKIPPED,
                skip_reason=SkipReason.UNSUPPORTED_PACKAGER,
                detail="flet build detected; deep diagnostics are not implemented in V1.",
            )
        )
    else:
        checks.append(
            _not_applicable(
                catalog,
                "FLET-001",
                "No flet build configuration was detected.",
            )
        )

    # FLET-002: extension compatibility with flet pack.
    if scan.flet_build:
        checks.append(
            _not_applicable(
                catalog,
                "FLET-002",
                "flet build is not inspected for flet pack extension compatibility.",
            )
        )
    elif not scan.extension_packages:
        checks.append(
            make_check(
                catalog,
                "FLET-002",
                module_id=_MODULE_ID,
                status=CheckStatus.PASSED,
                detail="No Flet extension packages were detected.",
            )
        )
    elif scan.flet_pack_evidence:
        finding = _finding(
            catalog,
            "FLET-002",
            status=FindingStatus.WARNING,
            severity=Severity.MEDIUM,
            confidence=_lower(Confidence.MEDIUM, base_confidence),
            evidence=tuple(
                Evidence(
                    kind="FLET_EXTENSION",
                    summary=f"Flet extension package {package!r} is used.",
                )
                for package in scan.extension_packages[:10]
            ),
            description=(
                "Flet extension packages are used in a flet pack project. Verify that "
                "PyInstaller collected the extension's assets and native libraries."
            ),
        )
        findings.append(finding)
        checks.append(
            check_for_findings(
                catalog,
                "FLET-002",
                module_id=_MODULE_ID,
                findings=(finding,),
                passed_detail="No Flet extension compatibility concern was found.",
            )
        )
    else:
        checks.append(
            _skipped(
                catalog,
                "FLET-002",
                SkipReason.PROFILE_AMBIGUOUS,
                "Flet extension packages were detected, but the packaging method "
                "(flet pack) could not be determined.",
            )
        )

    # FLET-003: declared assets.
    asset_refs = [item for item in scan.references if item.kind == "flet_asset"]
    declared_assets = list(scan.flet_assets)
    declared_assets.extend(
        item.path for item in scan.references if item.kind == "flet_asset_declaration" and item.path
    )
    if not asset_refs:
        checks.append(
            _not_applicable(
                catalog,
                "FLET-003",
                "No literal Flet asset reference was found in source.",
            )
        )
    else:
        undeclared = [
            reference
            for reference in asset_refs
            if reference.path
            and _project_file_exists(context.project_root, reference.path)
            and not _covered_by_assets(reference.path, declared_assets)
        ]
        if undeclared:
            finding = _finding(
                catalog,
                "FLET-003",
                status=FindingStatus.WARNING,
                severity=Severity.MEDIUM,
                confidence=_lower(Confidence.MEDIUM, base_confidence),
                evidence=tuple(
                    _reference_evidence(reference, "FLET_ASSET_REFERENCE")
                    for reference in undeclared[:10]
                ),
                file=undeclared[0].file,
                location=_location(undeclared[0]),
                description=(
                    "Flet source references assets that are not covered by a declared "
                    "assets directory or Flet asset configuration."
                ),
            )
            findings.append(finding)
            checks.append(
                check_for_findings(
                    catalog,
                    "FLET-003",
                    module_id=_MODULE_ID,
                    findings=(finding,),
                    passed_detail="Referenced Flet assets are covered by a declaration.",
                )
            )
        else:
            checks.append(
                make_check(
                    catalog,
                    "FLET-003",
                    module_id=_MODULE_ID,
                    status=CheckStatus.PASSED,
                    detail="Referenced Flet assets are covered by a declaration.",
                )
            )

    return findings, checks


def _artifact_unavailable(
    artifact: ArtifactInventory | None,
) -> tuple[SkipReason, str] | None:
    if artifact is None:
        return SkipReason.INPUT_NOT_PROVIDED, "No release artifact was provided."
    if artifact.error is not None:
        return (
            SkipReason.CAPABILITY_UNAVAILABLE,
            f"Artifact could not be inspected: {artifact.error}",
        )
    if not artifact.complete:
        return (
            SkipReason.CAPABILITY_UNAVAILABLE,
            "Artifact scan did not complete within its configured bounds.",
        )
    return None


def _has_any_name(artifact: ArtifactInventory, names: frozenset[str]) -> bool:
    return any(item.name.lower() in names for item in artifact.files)


def _has_image_plugin(artifact: ArtifactInventory) -> bool:
    if any(item.name.lower() in _QT_IMAGE_PLUGINS for item in artifact.files):
        return True
    return any("/imageformats/" in item.path.lower() for item in artifact.files)


def _has_tcl_tk_data(artifact: ArtifactInventory) -> bool:
    for directory in artifact.dirs:
        lowered = directory.lower()
        if any(marker in lowered for marker in _TCL_TK_MARKERS):
            return True
    for item in artifact.files:
        lowered = item.path.lower()
        if any(marker in lowered for marker in _TCL_TK_MARKERS):
            return True
        if any(item.name.lower().startswith(prefix) for prefix in _TCL_TK_LIBRARIES):
            return True
    return False


def _artifact_contains(artifact: ArtifactInventory, reference: str) -> bool:
    normalized = reference.replace("\\", "/")
    if artifact.contains_path(normalized):
        return True
    name = PurePosixPath(normalized).name
    if artifact.contains_name(name):
        return True
    if PurePosixPath(normalized).is_absolute() or _has_drive_prefix(normalized):
        parts = PurePosixPath(normalized).parts
        tail = "/".join(parts[-2:]) if len(parts) >= 2 else name
        return any(item.path.endswith("/" + tail) for item in artifact.files)
    return False


def _translation_findings(
    catalog: RuleCatalog,
    artifact: ArtifactInventory,
    references: list[FrameworkReference],
    base_confidence: Confidence,
) -> list[Finding]:
    qm_files = [item for item in artifact.files if item.suffix == ".qm"]
    findings: list[Finding] = []
    for reference in references:
        if reference.path is None:
            continue
        if reference.kind == "qt_translation":
            if artifact.contains_name(PurePosixPath(reference.path).name):
                continue
            findings.append(
                _finding(
                    catalog,
                    "QT-006",
                    status=FindingStatus.WARNING,
                    severity=Severity.LOW,
                    confidence=_lower(Confidence.MEDIUM, base_confidence),
                    evidence=(_reference_evidence(reference, "QT_TRANSLATION"),),
                    file=reference.file,
                    location=_location(reference),
                    description=(
                        f"Translation file {reference.path!r} is referenced by source but "
                        "is absent from the inspected artifact."
                    ),
                )
            )
        elif reference.kind == "qt_translation_locale" and not qm_files:
            findings.append(
                _finding(
                    catalog,
                    "QT-006",
                    status=FindingStatus.WARNING,
                    severity=Severity.LOW,
                    confidence=_lower(Confidence.MEDIUM, base_confidence),
                    evidence=(_reference_evidence(reference, "QT_TRANSLATION_LOCALE"),),
                    file=reference.file,
                    location=_location(reference),
                    description=(
                        f"Locale {reference.path!r} is referenced but the artifact contains "
                        "no compiled .qm translation file."
                    ),
                )
            )
    return findings


def _covered_by_assets(path: str, declared: list[str]) -> bool:
    normalized = path.replace("\\", "/").lstrip("./")
    for asset in declared:
        raw = asset.replace("\\", "/").strip()
        if raw in {"", ".", "./"}:
            return True
        candidate = raw.lstrip("./").rstrip("/")
        if not candidate:
            continue
        if normalized == candidate or normalized.startswith(candidate + "/"):
            return True
    return False


def _project_file_exists(root: Path, relative: str) -> bool:
    normalized = relative.replace("\\", "/")
    if PurePosixPath(normalized).is_absolute() or _has_drive_prefix(normalized):
        return False
    candidate = (root / posixpath.normpath(normalized)).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return False
    return candidate.is_file()


def _has_drive_prefix(value: str) -> bool:
    parts = PurePosixPath(value).parts
    return bool(parts) and len(parts[0]) == 2 and parts[0][1] == ":"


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


def _reference_evidence(reference: FrameworkReference, kind: str) -> Evidence:
    return Evidence(
        kind=kind,
        summary=f"{reference.file}:{reference.line} references {reference.expression}",
        excerpt=reference.expression,
    )


def _location(reference: FrameworkReference) -> Location | None:
    if reference.line <= 0:
        return None
    return Location(
        line=reference.line,
        column=reference.column if reference.column > 0 else None,
    )


def _not_applicable(catalog: RuleCatalog, rule_id: str, detail: str) -> CheckResult:
    return make_check(
        catalog,
        rule_id,
        module_id=_MODULE_ID,
        status=CheckStatus.NOT_APPLICABLE,
        detail=detail,
    )


def _skipped(
    catalog: RuleCatalog,
    rule_id: str,
    reason: SkipReason,
    detail: str,
) -> CheckResult:
    return make_check(
        catalog,
        rule_id,
        module_id=_MODULE_ID,
        status=CheckStatus.SKIPPED,
        skip_reason=reason,
        detail=detail,
    )


def _lower(default: Confidence, framework: Confidence) -> Confidence:
    return max(default, framework, key=lambda item: item.rank)
