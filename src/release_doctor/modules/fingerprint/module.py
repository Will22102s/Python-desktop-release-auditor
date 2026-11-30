"""Detect project metadata, framework, packager, and entry points."""

from __future__ import annotations

import re
from collections.abc import Collection
from pathlib import Path

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    Severity,
    SkipReason,
    TargetSource,
)
from release_doctor.domain.errors import DiagnosticModuleError
from release_doctor.domain.models import (
    Ambiguity,
    CheckResult,
    Evidence,
    Finding,
    Location,
    ModuleResult,
    ProjectProfile,
)
from release_doctor.engine.context import DiagnosticContext
from release_doctor.modules.support import make_check, make_finding
from release_doctor.parsing.project_metadata import (
    ProjectMetadata,
    ProjectMetadataError,
    load_project_metadata,
)
from release_doctor.parsing.python_ast import (
    PythonParseError,
    SourceAnalysis,
    analyze_file,
    iter_python_files,
)
from release_doctor.rules.catalog import RuleCatalog

_FRAMEWORK_IMPORTS = {
    "tkinter": "Tkinter",
    "PySide6": "PySide6",
    "PyQt6": "PyQt6",
    "flet": "Flet",
}
_DECLARED_FRAMEWORKS = {
    "pyside6": "PySide6",
    "pyqt6": "PyQt6",
    "flet": "Flet",
}
_KNOWN_BACKENDS = {
    "Setuptools",
    "Setuptools (legacy)",
    "Hatchling",
    "Flit",
    "Poetry Core",
    "PDM",
    "uv",
}
_MIN_PYTHON_RE = re.compile(r">=\s*(\d+)\.(\d+)")


class FingerprintModule:
    module_id = "fingerprint"
    module_name = "Project Fingerprinting"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def __init__(self, catalog: RuleCatalog) -> None:
        self._catalog = catalog

    def run(self, context: DiagnosticContext) -> ModuleResult:
        try:
            metadata = load_project_metadata(
                context.project_root,
                max_file_size=context.limits.max_file_size_bytes,
            )
        except (ProjectMetadataError, OSError) as exc:
            raise DiagnosticModuleError(
                _relative_error(exc, context.project_root),
                code="SYS-003",
                module_id=self.module_id,
            ) from exc

        try:
            analyses = _analyze_sources(context)
        except (PythonParseError, OSError) as exc:
            raise DiagnosticModuleError(
                _relative_error(exc, context.project_root),
                code="SYS-003",
                module_id=self.module_id,
            ) from exc

        framework, framework_confidence, framework_ambiguity = _detect_framework(
            metadata,
            analyses,
        )
        entry_points = _detect_entry_points(context.project_root, metadata, analyses)
        ambiguities: list[Ambiguity] = []
        if framework_ambiguity is not None:
            ambiguities.append(framework_ambiguity)
        if context.target.source is TargetSource.UNKNOWN:
            ambiguities.append(
                Ambiguity(
                    field="target",
                    candidates=(),
                    detail="No explicit target was supplied and none could be inferred.",
                )
            )

        profile = ProjectProfile(
            project_root=".",
            name=metadata.name or context.project_root.name,
            framework=framework,
            framework_confidence=framework_confidence,
            packager=metadata.packagers[0] if metadata.packagers else None,
            packager_mode=metadata.packager_mode,
            dependency_manager=metadata.dependency_managers[0]
            if metadata.dependency_managers
            else None,
            build_backend=metadata.build_backend,
            python_requires=metadata.python_requires,
            entry_points=entry_points,
            ambiguities=tuple(ambiguities),
        )

        checks, findings = _build_results(
            catalog=self._catalog,
            metadata=metadata,
            context=context,
            profile=profile,
            framework_ambiguity=framework_ambiguity,
        )
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.PASSED,
            checks=checks,
            findings=findings,
            project_profile=profile,
        )


def _analyze_sources(context: DiagnosticContext) -> dict[str, SourceAnalysis]:
    analyses: dict[str, SourceAnalysis] = {}
    for path in iter_python_files(context.project_root):
        relative = str(path.relative_to(context.project_root))
        analyses[relative] = analyze_file(
            path,
            max_bytes=context.limits.max_file_size_bytes,
        )
    return analyses


def _detect_framework(
    metadata: ProjectMetadata,
    analyses: dict[str, SourceAnalysis],
) -> tuple[str | None, Confidence | None, Ambiguity | None]:
    imported: dict[str, set[str]] = {}
    for relative, analysis in analyses.items():
        for record in analysis.imports:
            if record.type_checking:
                continue
            framework = _FRAMEWORK_IMPORTS.get(record.root)
            if framework is not None:
                imported.setdefault(framework, set()).add(relative)

    declared: set[str] = set()
    for dependency in metadata.dependencies:
        framework = _DECLARED_FRAMEWORKS.get(dependency.normalized_name)
        if framework is not None:
            declared.add(framework)

    candidates = sorted(set(imported) | declared)
    if not candidates:
        return None, None, None
    if len(candidates) > 1:
        detail_parts = [
            f"{candidate} ({len(imported.get(candidate, set()))} importing file(s))"
            for candidate in candidates
        ]
        return (
            None,
            None,
            Ambiguity(
                field="framework",
                candidates=tuple(candidates),
                detail="Multiple frameworks detected: " + ", ".join(detail_parts),
            ),
        )

    framework = candidates[0]
    has_imports = bool(imported.get(framework))
    has_declaration = framework in declared
    if framework == "Tkinter":
        confidence = Confidence.HIGH if has_imports else Confidence.MEDIUM
    elif has_imports and has_declaration:
        confidence = Confidence.HIGH
    elif has_imports or has_declaration:
        confidence = Confidence.MEDIUM
    else:
        confidence = Confidence.LOW
    return framework, confidence, None


def _detect_entry_points(
    root: Path,
    metadata: ProjectMetadata,
    analyses: dict[str, SourceAnalysis],
) -> tuple[str, ...]:
    candidates: set[str] = {
        relative
        for relative in analyses
        if Path(relative).name in {"main.py", "app.py", "__main__.py"}
    }
    for target in metadata.script_targets:
        module = target.split(":", 1)[0].strip()
        if not module:
            continue
        module_path = module.replace(".", "/")
        for candidate in (
            f"{module_path}.py",
            f"src/{module_path}.py",
            f"{module_path}/__main__.py",
            f"src/{module_path}/__main__.py",
        ):
            if (root / candidate).is_file():
                candidates.add(candidate)
    return tuple(sorted(candidates))


def _build_results(
    *,
    catalog: RuleCatalog,
    metadata: ProjectMetadata,
    context: DiagnosticContext,
    profile: ProjectProfile,
    framework_ambiguity: Ambiguity | None,
) -> tuple[tuple[CheckResult, ...], tuple[Finding, ...]]:
    checks: list[CheckResult] = []
    findings: list[Finding] = []

    def add(
        rule_id: str,
        *,
        finding: Finding | None = None,
        status: CheckStatus = CheckStatus.PASSED,
        detail: str | None = None,
        skip_reason: SkipReason | None = None,
    ) -> None:
        if finding is not None:
            findings.append(finding)
            if finding.status is FindingStatus.FAILED:
                check_status = CheckStatus.FAILED
            elif finding.status is FindingStatus.WARNING:
                check_status = CheckStatus.WARNING
            else:
                check_status = CheckStatus.PASSED
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id="fingerprint",
                    status=check_status,
                    severity=finding.severity,
                    confidence=finding.confidence,
                    detail=detail,
                )
            )
            return
        checks.append(
            make_check(
                catalog,
                rule_id,
                module_id="fingerprint",
                status=status,
                detail=detail,
                skip_reason=skip_reason,
            )
        )

    if metadata.has_project_metadata:
        add("PROJ-001", detail="Recognized project metadata was found.")
    else:
        add(
            "PROJ-001",
            finding=_finding(
                catalog,
                "PROJ-001",
                status=FindingStatus.FAILED,
                evidence=(
                    Evidence(
                        kind="METADATA_ABSENT",
                        summary="No pyproject, setup, requirements, or Pipfile metadata was found.",
                    ),
                ),
            ),
        )

    if metadata.conflicts:
        add(
            "PROJ-002",
            finding=_finding(
                catalog,
                "PROJ-002",
                status=FindingStatus.FAILED,
                evidence=tuple(
                    Evidence(kind="METADATA_CONFLICT", summary=conflict)
                    for conflict in metadata.conflicts
                ),
                file="pyproject.toml",
            ),
        )
    else:
        add("PROJ-002", detail="Project metadata is internally consistent.")

    if metadata.python_requires is None:
        add(
            "PROJ-003",
            finding=_finding(
                catalog,
                "PROJ-003",
                status=FindingStatus.FAILED,
                evidence=(
                    Evidence(
                        kind="FIELD_MISSING",
                        summary="No Python version requirement was declared.",
                    ),
                ),
            ),
        )
    else:
        add("PROJ-003", detail=f"requires-python = {metadata.python_requires}")

    minimum = _minimum_python(metadata.python_requires)
    host = _version_tuple(context.host.python_version)
    if minimum is None:
        add(
            "PROJ-004",
            status=CheckStatus.NOT_APPLICABLE,
            detail="Python requirement could not be parsed as a minimum version.",
        )
    elif host is not None and minimum > host[:2]:
        add(
            "PROJ-004",
            finding=_finding(
                catalog,
                "PROJ-004",
                status=FindingStatus.FAILED,
                evidence=(
                    Evidence(
                        kind="VERSION_MISMATCH",
                        summary=(
                            f"Declared minimum Python {minimum[0]}.{minimum[1]} is newer "
                            f"than audit host {context.host.python_version}."
                        ),
                    ),
                ),
            ),
        )
    else:
        add("PROJ-004", detail="Declared Python requirement is compatible with the audit host.")

    if len(metadata.dependency_managers) > 1:
        add(
            "PROJ-005",
            finding=_finding(
                catalog,
                "PROJ-005",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="MULTIPLE_MANAGERS",
                        summary="Detected: " + ", ".join(metadata.dependency_managers),
                    ),
                ),
            ),
        )
    else:
        add("PROJ-005", detail="One or zero dependency managers detected.")

    if framework_ambiguity is not None:
        add(
            "PROJ-006",
            finding=_finding(
                catalog,
                "PROJ-006",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="FRAMEWORK_AMBIGUITY",
                        summary=framework_ambiguity.detail,
                    ),
                ),
            ),
        )
    else:
        add("PROJ-006", detail="No competing desktop frameworks detected.")

    if profile.entry_points:
        add("PROJ-007", detail="Entry-point candidates: " + ", ".join(profile.entry_points))
    else:
        add(
            "PROJ-007",
            finding=_finding(
                catalog,
                "PROJ-007",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="ENTRY_POINT_MISSING",
                        summary="No conventional entry-point file was found.",
                    ),
                ),
            ),
        )

    if profile.packager is not None:
        add("PROJ-008", detail=f"Packager detected: {profile.packager}")
    else:
        add(
            "PROJ-008",
            finding=_finding(
                catalog,
                "PROJ-008",
                status=FindingStatus.FAILED,
                evidence=(
                    Evidence(
                        kind="PACKAGER_MISSING",
                        summary="No desktop packaging configuration was detected.",
                    ),
                ),
            ),
        )

    if context.target.source is TargetSource.UNKNOWN:
        add(
            "PROJ-009",
            finding=_finding(
                catalog,
                "PROJ-009",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="TARGET_UNKNOWN",
                        summary="No explicit target was supplied.",
                    ),
                ),
            ),
        )
    else:
        add("PROJ-009", detail=f"Target: {context.target.id}")

    if profile.build_backend is None:
        add(
            "PROJ-010",
            status=CheckStatus.NOT_APPLICABLE,
            detail="No build backend was declared.",
        )
    elif profile.build_backend in _KNOWN_BACKENDS:
        add("PROJ-010", detail=f"Known build backend: {profile.build_backend}")
    else:
        add(
            "PROJ-010",
            finding=_finding(
                catalog,
                "PROJ-010",
                status=FindingStatus.INFO,
                evidence=(
                    Evidence(
                        kind="CUSTOM_BACKEND",
                        summary=f"Custom build backend: {profile.build_backend}",
                    ),
                ),
            ),
        )

    venv_dirs = [
        name for name in (".venv", "venv", "env") if (context.project_root / name).is_dir()
    ]
    if venv_dirs:
        add(
            "PROJ-011",
            finding=_finding(
                catalog,
                "PROJ-011",
                status=FindingStatus.INFO,
                evidence=(
                    Evidence(
                        kind="VENV_PRESENT",
                        summary="Virtual environment directories: " + ", ".join(venv_dirs),
                    ),
                ),
            ),
        )
    else:
        add("PROJ-011", detail="No local virtual environment directory found.")

    if profile.packager is None:
        add(
            "SYS-005",
            status=CheckStatus.NOT_APPLICABLE,
            detail="No packager detected; unsupported-packager check does not apply.",
        )
    elif profile.packager in {"PyInstaller", "Flet"}:
        add("SYS-005", detail=f"{profile.packager} is supported for detection in Phase 2.")
    else:
        add(
            "SYS-005",
            status=CheckStatus.SKIPPED,
            skip_reason=SkipReason.UNSUPPORTED_PACKAGER,
            detail=f"{profile.packager} deep diagnostics are not implemented.",
        )

    return tuple(checks), tuple(findings)


def _finding(
    catalog: RuleCatalog,
    rule_id: str,
    *,
    status: FindingStatus,
    evidence: tuple[Evidence, ...],
    file: str | None = None,
    location: Location | None = None,
    severity: Severity | None = None,
    confidence: Confidence | None = None,
) -> Finding:
    return make_finding(
        catalog,
        rule_id,
        module_id="fingerprint",
        status=status,
        evidence=evidence,
        file=file,
        location=location,
        severity=severity,
        confidence=confidence,
    )


def _minimum_python(value: str | None) -> tuple[int, int] | None:
    if value is None:
        return None
    match = _MIN_PYTHON_RE.search(value)
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2))


def _version_tuple(value: str) -> tuple[int, ...] | None:
    parts = value.split(".")
    try:
        return tuple(int(part) for part in parts[:3])
    except ValueError:
        return None


def _relative_error(error: BaseException, root: Path) -> str:
    return str(error).replace(str(root), ".")
