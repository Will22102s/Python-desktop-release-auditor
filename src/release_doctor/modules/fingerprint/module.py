"""Detect project metadata, technologies, entry points, and environment facts."""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    HostOS,
    Severity,
    SkipReason,
    TargetSource,
)
from release_doctor.domain.errors import DiagnosticModuleError
from release_doctor.domain.models import (
    Ambiguity,
    CheckResult,
    Detection,
    DetectionEvidence,
    EntryPointCandidate,
    Evidence,
    Finding,
    Location,
    ModuleResult,
    ProjectProfile,
    ScanMetadata,
    TargetSpec,
)
from release_doctor.engine.context import DiagnosticContext
from release_doctor.io.paths import (
    normalize_relative_path,
    relative_error_text,
    relative_posix_path,
)
from release_doctor.io.safe_fs import SOURCE_EXCLUDED_DIRS, scan_files
from release_doctor.modules.support import make_check, make_finding
from release_doctor.parsing.project_metadata import (
    ProjectMetadata,
    ProjectMetadataError,
    ScriptEntry,
    load_project_metadata,
)
from release_doctor.parsing.project_structure import ProjectStructure, detect_project_structure
from release_doctor.parsing.python_ast import (
    PythonParseError,
    SourceAnalysis,
    analyze_file,
)
from release_doctor.platform.targets import target_is_outside_validated_coverage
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
_CONVENTIONAL_ENTRY_NAMES = {"main.py", "app.py", "application.py", "__main__.py"}
_MIN_PYTHON_RE = re.compile(r">=\s*(\d+)\.(\d+)")
_SOURCE_PRIORITY = {"declared": 0, "main-guard": 1, "convention": 2}


@dataclass(frozen=True, slots=True)
class _SourceScan:
    analyses: dict[str, SourceAnalysis]
    metadata: ScanMetadata


@dataclass(frozen=True, slots=True)
class _FrameworkResult:
    primary: str | None
    confidence: Confidence | None
    candidates: tuple[str, ...]
    detections: tuple[Detection, ...]
    ambiguity: Ambiguity | None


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
                relative_error_text(exc, context.project_root),
                code="SYS-003",
                module_id=self.module_id,
            ) from exc

        structure = detect_project_structure(
            context.project_root,
            excluded_dirs=frozenset(context.options.exclude_dirs),
        )
        source_scan = _analyze_sources(context)
        scan_metadata = _merge_scan_metadata(
            source_scan.metadata,
            structure,
            metadata.warnings,
            metadata.spec_errors,
        )
        frameworks = _detect_frameworks(metadata, source_scan.analyses)
        entry_points, entry_candidates = _detect_entry_points(
            context.project_root,
            metadata,
            source_scan.analyses,
        )
        target, target_ambiguity, target_detection = _infer_target(context, metadata)
        detections = _build_detections(
            metadata=metadata,
            frameworks=frameworks,
            entry_candidates=entry_candidates,
            target_detection=target_detection,
        )

        ambiguities: list[Ambiguity] = []
        if frameworks.ambiguity is not None:
            ambiguities.append(frameworks.ambiguity)
        if len(metadata.dependency_managers) > 1:
            ambiguities.append(
                Ambiguity(
                    field="dependency_manager",
                    candidates=metadata.dependency_managers,
                    detail=(
                        "Multiple dependency management signals detected: "
                        + ", ".join(metadata.dependency_managers)
                    ),
                )
            )
        if len(metadata.packagers) > 1:
            ambiguities.append(
                Ambiguity(
                    field="packager",
                    candidates=metadata.packagers,
                    detail=(
                        "Multiple desktop packaging technologies detected: "
                        + ", ".join(metadata.packagers)
                    ),
                )
            )
        if structure.is_monorepo_candidate:
            ambiguities.append(
                Ambiguity(
                    field="project_root",
                    candidates=structure.nested_projects,
                    detail=(
                        "Nested project metadata files were found; the supplied root may "
                        "contain more than one project."
                    ),
                )
            )
        if target_ambiguity is not None:
            ambiguities.append(target_ambiguity)
        effective_target = target or context.target
        if effective_target.source is TargetSource.UNKNOWN:
            ambiguities.append(
                Ambiguity(
                    field="target",
                    candidates=(),
                    detail="No explicit target was supplied and none could be inferred.",
                )
            )

        primary_packager = _primary_packager(metadata)
        primary_manager = _primary_manager(metadata)
        profile = ProjectProfile(
            project_root=".",
            name=metadata.name or context.project_root.name,
            version=metadata.version,
            framework=frameworks.primary,
            framework_confidence=frameworks.confidence,
            frameworks=frameworks.candidates,
            packager=primary_packager,
            packager_mode=metadata.packager_mode,
            packager_confidence=_primary_confidence(
                detections,
                kind="packager",
                value=primary_packager,
            ),
            dependency_manager=primary_manager,
            dependency_manager_confidence=_primary_confidence(
                detections,
                kind="dependency_manager",
                value=primary_manager,
            ),
            build_backend=metadata.build_backend,
            build_backend_confidence=_primary_confidence(
                detections,
                kind="build_backend",
                value=metadata.build_backend,
            ),
            python_requires=metadata.python_requires,
            python_version=metadata.python_version,
            entry_points=entry_points,
            entry_point_candidates=entry_candidates,
            detections=detections,
            conflicts=metadata.conflicts,
            scan=scan_metadata,
            ambiguities=tuple(ambiguities),
            target=target,
        )

        checks, findings = _build_results(
            catalog=self._catalog,
            metadata=metadata,
            context=context,
            profile=profile,
            framework_ambiguity=frameworks.ambiguity,
        )
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.PASSED,
            checks=checks,
            findings=findings,
            project_profile=profile,
        )


def _analyze_sources(context: DiagnosticContext) -> _SourceScan:
    excluded = SOURCE_EXCLUDED_DIRS | frozenset(context.options.exclude_dirs)
    scan = scan_files(
        context.project_root,
        max_files=context.limits.max_files,
        max_depth=context.limits.max_depth,
        excluded_dirs=excluded,
    )
    analyses: dict[str, SourceAnalysis] = {}
    parse_errors: list[str] = []
    skipped = len(scan.skipped)
    for path in scan.files:
        if path.suffix != ".py" or path.name in {"setup.py", "conftest.py"}:
            continue
        relative = relative_posix_path(path, context.project_root)
        try:
            analyses[relative] = analyze_file(
                path,
                max_bytes=context.limits.max_file_size_bytes,
                filename=relative,
            )
        except (OSError, PythonParseError) as exc:
            parse_errors.append(f"{relative}: {relative_error_text(exc, context.project_root)}")
            skipped += 1
    warnings = list(scan.warnings)
    if parse_errors:
        warnings.append(f"{len(parse_errors)} Python file(s) could not be analyzed")
    return _SourceScan(
        analyses=analyses,
        metadata=ScanMetadata(
            files_inspected=len(scan.files),
            files_skipped=skipped,
            complete=scan.complete and not parse_errors,
            warnings=tuple(sorted(set(warnings))),
            parse_errors=tuple(sorted(parse_errors)),
        ),
    )


def _merge_scan_metadata(
    scan: ScanMetadata,
    structure: ProjectStructure,
    metadata_warnings: tuple[str, ...],
    spec_errors: tuple[str, ...] = (),
) -> ScanMetadata:
    return ScanMetadata(
        files_inspected=scan.files_inspected,
        files_skipped=scan.files_skipped,
        complete=scan.complete and structure.complete and not spec_errors,
        warnings=tuple(
            sorted(set(scan.warnings) | set(structure.warnings) | set(metadata_warnings))
        ),
        parse_errors=tuple(sorted(set(scan.parse_errors) | set(spec_errors))),
    )


def _detect_frameworks(
    metadata: ProjectMetadata,
    analyses: dict[str, SourceAnalysis],
) -> _FrameworkResult:
    imported: dict[str, list[DetectionEvidence]] = {}
    for relative, analysis in sorted(analyses.items()):
        for record in analysis.imports:
            if record.type_checking:
                continue
            framework = _FRAMEWORK_IMPORTS.get(record.root)
            if framework is None:
                continue
            detail = f"static import of {record.module}"
            if record.guarded:
                detail += " (guarded)"
            imported.setdefault(framework, []).append(
                DetectionEvidence(source=relative, detail=detail, line=record.line)
            )

    declared: dict[str, list[DetectionEvidence]] = {}
    for dependency in metadata.dependencies:
        framework = _DECLARED_FRAMEWORKS.get(dependency.normalized_name)
        if framework is None:
            continue
        declared.setdefault(framework, []).append(
            DetectionEvidence(
                source=dependency.source,
                detail=f"declares dependency {dependency.name}",
                line=dependency.line,
            )
        )

    candidates = sorted(set(imported) | set(declared))
    if not candidates:
        return _FrameworkResult(None, None, (), (), None)

    detections: list[Detection] = []
    for candidate in candidates:
        evidence = tuple(
            sorted(
                (*imported.get(candidate, ()), *declared.get(candidate, ())),
                key=lambda item: (item.source, item.line or 0, item.detail),
            )
        )
        confidence = _framework_confidence(
            candidate,
            has_imports=bool(imported.get(candidate)),
            has_declaration=bool(declared.get(candidate)),
        )
        detections.append(
            Detection(
                kind="framework",
                value=candidate,
                confidence=confidence,
                evidence=evidence,
                alternatives=tuple(item for item in candidates if item != candidate),
            )
        )

    if len(candidates) > 1:
        detail_parts = [
            f"{candidate} ({len(imported.get(candidate, ()))} importing file(s))"
            for candidate in candidates
        ]
        return _FrameworkResult(
            primary=None,
            confidence=None,
            candidates=tuple(candidates),
            detections=tuple(detections),
            ambiguity=Ambiguity(
                field="framework",
                candidates=tuple(candidates),
                detail="Multiple frameworks detected: " + ", ".join(detail_parts),
            ),
        )

    candidate = candidates[0]
    return _FrameworkResult(
        primary=candidate,
        confidence=_framework_confidence(
            candidate,
            has_imports=bool(imported.get(candidate)),
            has_declaration=bool(declared.get(candidate)),
        ),
        candidates=(candidate,),
        detections=tuple(detections),
        ambiguity=None,
    )


def _framework_confidence(
    framework: str,
    *,
    has_imports: bool,
    has_declaration: bool,
) -> Confidence:
    if framework == "Tkinter":
        return Confidence.HIGH if has_imports else Confidence.MEDIUM
    if has_imports and has_declaration:
        return Confidence.HIGH
    if has_imports or has_declaration:
        return Confidence.MEDIUM
    return Confidence.LOW


def _detect_entry_points(
    root: Path,
    metadata: ProjectMetadata,
    analyses: dict[str, SourceAnalysis],
) -> tuple[tuple[str, ...], tuple[EntryPointCandidate, ...]]:
    candidates: dict[str, EntryPointCandidate] = {}

    for script in metadata.scripts:
        for candidate in _script_candidate_paths(script, root):
            _add_entry_candidate(
                candidates,
                EntryPointCandidate(
                    path=candidate,
                    source="declared",
                    confidence=Confidence.HIGH,
                    detail=f"{script.source}: {script.name} = {script.target}",
                ),
            )

    for relative, analysis in sorted(analyses.items()):
        relative = normalize_relative_path(relative)
        if PurePosixPath(relative).name not in _CONVENTIONAL_ENTRY_NAMES:
            continue
        if analysis.main_guard and analysis.main_calls:
            confidence = Confidence.MEDIUM
            detail = "main guard calls " + ", ".join(analysis.main_calls)
        elif analysis.main_guard:
            confidence = Confidence.LOW
            detail = "main guard without a detected application call"
        else:
            confidence = Confidence.LOW
            detail = "conventional entry-point filename"
        _add_entry_candidate(
            candidates,
            EntryPointCandidate(
                path=relative,
                source="main-guard" if analysis.main_guard else "convention",
                confidence=confidence,
                detail=detail,
            ),
        )

    ordered = tuple(sorted(candidates.values(), key=lambda item: (item.confidence.rank, item.path)))
    return tuple(item.path for item in ordered), ordered


def _script_candidate_paths(script: ScriptEntry, root: Path) -> tuple[str, ...]:
    module = script.target.split(":", 1)[0].strip()
    if not module:
        return ()
    module_path = module.replace(".", "/")
    candidates = (
        normalize_relative_path(f"{module_path}.py"),
        normalize_relative_path(f"src/{module_path}.py"),
        normalize_relative_path(f"{module_path}/__main__.py"),
        normalize_relative_path(f"src/{module_path}/__main__.py"),
    )
    return tuple(candidate for candidate in candidates if (root / candidate).is_file())


def _add_entry_candidate(
    candidates: dict[str, EntryPointCandidate],
    candidate: EntryPointCandidate,
) -> None:
    current = candidates.get(candidate.path)
    if current is None:
        candidates[candidate.path] = candidate
        return
    if _SOURCE_PRIORITY[candidate.source] < _SOURCE_PRIORITY[current.source]:
        candidates[candidate.path] = candidate
        return
    if (
        _SOURCE_PRIORITY[candidate.source] == _SOURCE_PRIORITY[current.source]
        and candidate.confidence.rank < current.confidence.rank
    ):
        candidates[candidate.path] = candidate


def _infer_target(
    context: DiagnosticContext,
    metadata: ProjectMetadata,
) -> tuple[TargetSpec | None, Ambiguity | None, Detection | None]:
    if context.target.source is not TargetSource.UNKNOWN:
        return None, None, None
    candidates = metadata.target_os_candidates
    if len(candidates) == 1:
        os_name = candidates[0]
        target = TargetSpec(
            id=f"{os_name}-unknown",
            os=HostOS(os_name),
            arch="unknown",
            source=TargetSource.INFERRED,
        )
        detection = Detection(
            kind="target",
            value=target.id,
            confidence=Confidence.MEDIUM,
            evidence=(
                DetectionEvidence(
                    source="project classifiers",
                    detail=f"declares operating system classifier {os_name}",
                ),
            ),
        )
        return target, None, detection
    if len(candidates) > 1:
        return (
            None,
            Ambiguity(
                field="target",
                candidates=candidates,
                detail="Multiple target operating systems are declared in classifiers.",
            ),
            None,
        )
    return None, None, None


def _build_detections(
    *,
    metadata: ProjectMetadata,
    frameworks: _FrameworkResult,
    entry_candidates: tuple[EntryPointCandidate, ...],
    target_detection: Detection | None,
) -> tuple[Detection, ...]:
    detections: list[Detection] = []
    metadata_source = _metadata_source(metadata)

    if metadata.name is not None:
        detections.append(
            Detection(
                kind="project_name",
                value=metadata.name,
                confidence=Confidence.HIGH,
                evidence=(
                    DetectionEvidence(
                        source=metadata_source,
                        detail="declares the project name",
                    ),
                ),
            )
        )
    if metadata.version is not None:
        evidence = tuple(
            DetectionEvidence(source=source, detail=f"version = {value}")
            for source, value in metadata.version_sources
        ) or (DetectionEvidence(source=metadata_source, detail="declares the project version"),)
        detections.append(
            Detection(
                kind="project_version",
                value=metadata.version,
                confidence=Confidence.HIGH,
                evidence=evidence,
            )
        )
    if metadata.python_requires is not None:
        detections.append(
            Detection(
                kind="python_requires",
                value=metadata.python_requires,
                confidence=Confidence.HIGH,
                evidence=(
                    DetectionEvidence(
                        source=metadata_source,
                        detail=f"requires-python = {metadata.python_requires}",
                    ),
                ),
            )
        )
    if metadata.python_version is not None:
        evidence = tuple(
            DetectionEvidence(source=source, detail=f"pins Python {value}")
            for source, value in metadata.python_version_sources
        ) or (
            DetectionEvidence(
                source=metadata_source,
                detail=f"pins Python {metadata.python_version}",
            ),
        )
        detections.append(
            Detection(
                kind="project_python_version",
                value=metadata.python_version,
                confidence=Confidence.MEDIUM,
                evidence=evidence,
            )
        )

    for manager in metadata.dependency_managers:
        sources = tuple(
            source
            for candidate, source in metadata.dependency_manager_sources
            if candidate == manager
        )
        detections.append(
            Detection(
                kind="dependency_manager",
                value=manager,
                confidence=_manager_confidence(manager, sources),
                evidence=tuple(
                    DetectionEvidence(
                        source=source,
                        detail=_manager_evidence_detail(source),
                    )
                    for source in sorted(set(sources))
                ),
                alternatives=tuple(
                    item for item in metadata.dependency_managers if item != manager
                ),
            )
        )

    if metadata.build_backend is not None:
        source = metadata.build_backend_source or metadata_source
        confidence = (
            Confidence.MEDIUM
            if metadata.build_backend_source is not None
            and metadata.build_backend_source.startswith("inferred")
            else Confidence.HIGH
        )
        detections.append(
            Detection(
                kind="build_backend",
                value=metadata.build_backend,
                confidence=confidence,
                evidence=(
                    DetectionEvidence(
                        source=source,
                        detail=f"build backend = {metadata.build_backend}",
                    ),
                ),
            )
        )

    for packager in metadata.packagers:
        sources = tuple(
            source for candidate, source in metadata.packager_sources if candidate == packager
        )
        detections.append(
            Detection(
                kind="packager",
                value=packager,
                confidence=_packager_confidence(sources),
                evidence=tuple(
                    DetectionEvidence(
                        source=source,
                        detail=_packager_evidence_detail(source),
                    )
                    for source in sorted(set(sources))
                ),
                alternatives=tuple(item for item in metadata.packagers if item != packager),
                detail=(
                    "Declared dependency or configuration; usage is not proven by dependency alone."
                ),
            )
        )

    detections.extend(frameworks.detections)

    for candidate in entry_candidates:
        detections.append(
            Detection(
                kind="entry_point",
                value=candidate.path,
                confidence=candidate.confidence,
                evidence=(
                    DetectionEvidence(
                        source=candidate.path,
                        detail=candidate.detail,
                    ),
                ),
            )
        )

    if target_detection is not None:
        detections.append(target_detection)

    return tuple(sorted(detections, key=lambda item: (item.kind, item.value)))


def _sources_for(
    sources: tuple[tuple[str, str], ...],
    value: str,
) -> tuple[str, ...]:
    return tuple(source for candidate, source in sources if candidate == value)


def _primary_manager(metadata: ProjectMetadata) -> str | None:
    managers = metadata.dependency_managers
    if not managers:
        return None
    high_confidence = [
        manager
        for manager in managers
        if _manager_confidence(
            manager,
            _sources_for(metadata.dependency_manager_sources, manager),
        )
        is Confidence.HIGH
    ]
    if len(high_confidence) == 1:
        return high_confidence[0]
    if len(high_confidence) > 1:
        return None
    return managers[0] if len(managers) == 1 else None


def _primary_packager(metadata: ProjectMetadata) -> str | None:
    packagers = metadata.packagers
    if not packagers:
        return None
    high_confidence = [
        packager
        for packager in packagers
        if _packager_confidence(_sources_for(metadata.packager_sources, packager))
        is Confidence.HIGH
    ]
    if len(high_confidence) == 1:
        return high_confidence[0]
    if len(high_confidence) > 1:
        return None
    return packagers[0] if len(packagers) == 1 else None


def _manager_evidence_detail(source: str) -> str:
    if source.endswith(".lock"):
        return "lockfile is present"
    if source == "Pipfile":
        return "Pipfile declares the dependency workflow"
    if source.startswith("pyproject.toml [tool."):
        return "tool configuration declares the dependency workflow"
    if source.startswith("requirements"):
        return "requirements file is present"
    if source == "pyproject.toml [project]":
        return "PEP 621 dependency declaration is present"
    return "dependency management evidence is present"


def _packager_evidence_detail(source: str) -> str:
    if source.endswith(".spec"):
        return "spec file is present"
    if source == "pysidedeploy.spec":
        return "pyside6-deploy configuration is present"
    if source.endswith(".nuitka-project"):
        return "Nuitka project configuration is present"
    if source.startswith("pyproject.toml [tool."):
        return "tool configuration is present"
    if source.startswith("dependency "):
        return "declared as a dependency; packaging usage is not confirmed"
    return "packaging configuration is present"


def _manager_confidence(manager: str, sources: tuple[str, ...]) -> Confidence:
    if any(source.endswith(".lock") for source in sources):
        return Confidence.HIGH
    if manager in {"Poetry", "uv", "PDM", "Pipenv"} and any(
        source.endswith("pyproject.toml [tool.poetry]")
        or source.endswith("pyproject.toml [tool.uv]")
        or source.endswith("pyproject.toml [tool.pdm]")
        or source == "Pipfile"
        for source in sources
    ):
        return Confidence.MEDIUM
    return Confidence.MEDIUM


def _packager_confidence(sources: tuple[str, ...]) -> Confidence:
    if any(
        source.endswith(".spec")
        or source == "pysidedeploy.spec"
        or source.startswith("pyproject.toml [tool.")
        or source.endswith(".nuitka-project")
        for source in sources
    ):
        return Confidence.HIGH
    return Confidence.MEDIUM


def _metadata_source(metadata: ProjectMetadata) -> str:
    for name in ("pyproject.toml", "setup.cfg", "setup.py", "Pipfile"):
        if name in metadata.files_present:
            return name
    return "project metadata"


def _primary_confidence(
    detections: tuple[Detection, ...],
    *,
    kind: str,
    value: str | None,
) -> Confidence | None:
    if value is None:
        return None
    for detection in detections:
        if detection.kind == kind and detection.value == value:
            return detection.confidence
    return None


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
    elif metadata.packagers:
        add(
            "PROJ-008",
            detail=(
                "Multiple packagers detected; no primary selected: " + ", ".join(metadata.packagers)
            ),
        )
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

    effective_target = profile.target or context.target
    if effective_target.source is TargetSource.UNKNOWN:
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
        add("PROJ-009", detail=f"Target: {effective_target.id} ({effective_target.source.value})")

    if target_is_outside_validated_coverage(effective_target):
        add(
            "PROJ-012",
            finding=_finding(
                catalog,
                "PROJ-012",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="TARGET_COVERAGE",
                        summary=(
                            f"Target {effective_target.id} is outside validated release coverage."
                        ),
                    ),
                ),
            ),
        )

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

    if not metadata.packagers:
        add(
            "SYS-005",
            status=CheckStatus.NOT_APPLICABLE,
            detail="No packager detected; unsupported-packager check does not apply.",
        )
    else:
        unsupported = [
            packager for packager in metadata.packagers if packager not in {"PyInstaller", "Flet"}
        ]
        if unsupported:
            add(
                "SYS-005",
                status=CheckStatus.SKIPPED,
                skip_reason=SkipReason.UNSUPPORTED_PACKAGER,
                detail=("Deep diagnostics are not implemented for: " + ", ".join(unsupported)),
            )
        else:
            add(
                "SYS-005",
                detail=("Supported packager detection: " + ", ".join(metadata.packagers)),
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
