"""Inspect declared dependencies, imports, and dynamic import patterns."""

from __future__ import annotations

import sys
from collections import defaultdict
from collections.abc import Collection, Iterable
from pathlib import Path

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
)
from release_doctor.domain.errors import DiagnosticModuleError
from release_doctor.domain.models import (
    CheckResult,
    Evidence,
    Finding,
    Location,
    ModuleResult,
)
from release_doctor.engine.context import DiagnosticContext
from release_doctor.io.paths import relative_error_text, relative_posix_path
from release_doctor.modules.support import make_check, make_finding
from release_doctor.parsing.project_metadata import (
    DeclaredDependency,
    ProjectMetadata,
    ProjectMetadataError,
    load_project_metadata,
)
from release_doctor.parsing.python_ast import (
    DynamicImportRecord,
    ImportRecord,
    PythonParseError,
    SourceAnalysis,
    analyze_file,
    iter_python_files,
)
from release_doctor.rules.catalog import RuleCatalog

_STDLIB = frozenset(name.lower() for name in sys.stdlib_module_names) | {"__future__"}
_IMPORT_OVERRIDES: dict[str, tuple[str, ...]] = {
    "attrs": ("attr", "attrs"),
    "beautifulsoup4": ("bs4",),
    "google_protobuf": ("google",),
    "grpcio": ("grpc",),
    "mysqlclient": ("mysqldb",),
    "opencv_python": ("cv2",),
    "pillow": ("pil",),
    "protobuf": ("google",),
    "psycopg2_binary": ("psycopg2",),
    "pyobjc": ("objc", "appkit", "foundation"),
    "pyside6": ("pyside6",),
    "pyside6_essentials": ("pyside6",),
    "pyqt6": ("pyqt6",),
    "pywin32": (
        "win32",
        "win32api",
        "win32com",
        "win32con",
        "win32event",
        "win32gui",
        "win32process",
        "win32service",
        "winerror",
        "pythoncom",
        "pywintypes",
    ),
    "pyyaml": ("yaml",),
    "python_dateutil": ("dateutil",),
    "python_dotenv": ("dotenv",),
    "ruamel_yaml": ("ruamel",),
    "scikit_image": ("skimage",),
    "scikit_learn": ("sklearn",),
    "setuptools": ("setuptools", "pkg_resources"),
}
# Support-family distributions ship runtime libraries or bindings for a base package.
# Only entries also present in _IMPORT_OVERRIDES provide the base import and can
# satisfy DEP-001. The family map is used by DEP-002: a support distribution is
# treated as used only when the base import is actually used by first-party source.
_SUPPORT_DISTRIBUTIONS: dict[str, str] = {
    "pyside6_addons": "pyside6",
    "pyside6_essentials": "pyside6",
    "pyqt6_qt6": "pyqt6",
    "pyqt6_sip": "pyqt6",
}
_NATIVE_PACKAGES = {
    "cryptography",
    "lxml",
    "mysqlclient",
    "numpy",
    "opencv_python",
    "pandas",
    "pillow",
    "psycopg2",
    "psycopg2_binary",
    "pygame",
    "pyqt6",
    "pyside6",
    "pyzmq",
    "scipy",
    "tensorflow",
    "torch",
    "wxpython",
}
_PACKAGING_TOOLS = {
    "build",
    "briefcase",
    "cx_freeze",
    "flit_core",
    "hatchling",
    "nuitka",
    "pdm",
    "poetry",
    "pyinstaller",
    "setuptools",
    "twine",
    "uv",
    "wheel",
}
# Small, maintained catalog of packages that are normally development-only. The
# catalog is not a blanket defect list: a finding still requires a production
# declaration plus a first-party import or hidden import (DEP-006).
_DEV_TOOL_IMPORTS: dict[str, tuple[str, ...]] = {
    "black": ("black",),
    "coverage": ("coverage",),
    "flake8": ("flake8",),
    "hypothesis": ("hypothesis",),
    "isort": ("isort",),
    "mypy": ("mypy",),
    "nox": ("nox",),
    "pytest": ("pytest", "_pytest"),
    "pytest_cov": ("pytest_cov", "pytestcov"),
    "ruff": ("ruff",),
    "tox": ("tox",),
}
_PLATFORM_MARKERS = ("sys_platform", "platform_system", "os_name", "platform_machine")


class DependencyModule:
    module_id = "dependencies"
    module_name = "Dependency Inspector"
    requires: Collection[str] = ("fingerprint",)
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

        try:
            analyses = _analyze_sources(context)
        except (PythonParseError, OSError) as exc:
            raise DiagnosticModuleError(
                relative_error_text(exc, context.project_root),
                code="SYS-003",
                module_id=self.module_id,
            ) from exc

        checks: list[CheckResult] = []
        findings: list[Finding] = []
        imports = tuple(record for analysis in analyses.values() for record in analysis.imports)
        dynamic = tuple(
            record for analysis in analyses.values() for record in analysis.dynamic_imports
        )
        local_modules = _local_modules(context.project_root, analyses)
        declared = _declared_index(metadata)
        allowed = _allowed_import_roots(declared)
        missing = _missing_dependencies(
            catalog=self._catalog,
            analyses=analyses,
            allowed=allowed,
            local_modules=local_modules,
        )
        findings.extend(missing)
        checks.append(
            _check_for_findings(
                self._catalog,
                "DEP-001",
                findings=missing,
                passed_detail="All first-party imports are declared, local, or standard library.",
            )
        )

        unused = _unused_dependencies(
            catalog=self._catalog,
            metadata=metadata,
            imports=imports,
            dynamic=dynamic,
        )
        findings.extend(unused)
        checks.append(
            _check_for_findings(
                self._catalog,
                "DEP-002",
                findings=unused,
                passed_detail="All production dependencies are imported by first-party source.",
            )
        )

        dynamic_findings, hidden_findings, dynamic_status = _dynamic_results(
            catalog=self._catalog,
            metadata=metadata,
            analyses=analyses,
            allowed=allowed,
            local_modules=local_modules,
        )
        findings.extend(dynamic_findings)
        findings.extend(hidden_findings)
        checks.append(
            _check_for_findings(
                self._catalog,
                "DEP-003",
                findings=dynamic_findings,
                passed_detail="No dynamic imports were detected.",
            )
        )
        if dynamic_status is None:
            checks.append(
                make_check(
                    self._catalog,
                    "DEP-004",
                    module_id=self.module_id,
                    status=CheckStatus.NOT_APPLICABLE,
                    detail="No PyInstaller project or literal dynamic imports to assess.",
                )
            )
        else:
            checks.append(
                _check_for_findings(
                    self._catalog,
                    "DEP-004",
                    findings=hidden_findings,
                    passed_detail="Literal dynamic imports are declared or already hidden.",
                )
            )

        platform_findings = _platform_findings(
            catalog=self._catalog,
            declared=declared,
            analyses=analyses,
        )
        findings.extend(platform_findings)
        checks.append(
            _check_for_findings(
                self._catalog,
                "DEP-005",
                findings=platform_findings,
                passed_detail=(
                    "Platform-conditional imports have matching markers or were not found."
                ),
            )
        )

        dev_findings = _dev_contamination(
            catalog=self._catalog,
            metadata=metadata,
            analyses=analyses,
            local_modules=local_modules,
        )
        findings.extend(dev_findings)
        checks.append(
            _check_for_findings(
                self._catalog,
                "DEP-006",
                findings=dev_findings,
                passed_detail=(
                    "No development-only dependencies leak into production source or packaging."
                ),
            )
        )

        unpinned = _unpinned_dependencies(self._catalog, metadata)
        findings.extend(unpinned)
        checks.append(
            _check_for_findings(
                self._catalog,
                "DEP-007",
                findings=unpinned,
                passed_detail="Production dependencies have version constraints.",
            )
        )

        inconsistencies = _metadata_inconsistencies(self._catalog, metadata)
        findings.extend(inconsistencies)
        checks.append(
            _check_for_findings(
                self._catalog,
                "DEP-008",
                findings=inconsistencies,
                passed_detail="Dependency metadata files agree.",
            )
        )

        native = _native_dependencies(self._catalog, metadata)
        findings.extend(native)
        checks.append(
            _check_for_findings(
                self._catalog,
                "DEP-009",
                findings=native,
                passed_detail="No known native-extension dependencies were declared.",
            )
        )

        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.PASSED,
            checks=tuple(checks),
            findings=tuple(findings),
        )


def _analyze_sources(context: DiagnosticContext) -> dict[str, SourceAnalysis]:
    analyses: dict[str, SourceAnalysis] = {}
    for path in iter_python_files(context.project_root):
        relative = relative_posix_path(path, context.project_root)
        analyses[relative] = analyze_file(
            path,
            max_bytes=context.limits.max_file_size_bytes,
            filename=relative,
        )
    return analyses


def _declared_index(
    metadata: ProjectMetadata,
) -> dict[str, tuple[DeclaredDependency, ...]]:
    index: dict[str, list[DeclaredDependency]] = defaultdict(list)
    for dependency in metadata.dependencies:
        index[dependency.normalized_name].append(dependency)
    return {name: tuple(values) for name, values in index.items()}


def _allowed_import_roots(
    declared: dict[str, tuple[DeclaredDependency, ...]],
) -> frozenset[str]:
    roots: set[str] = set(declared)
    for name in declared:
        roots.update(_IMPORT_OVERRIDES.get(name, ()))
    return frozenset(root.lower() for root in roots)


def _local_modules(root: Path, analyses: dict[str, SourceAnalysis]) -> frozenset[str]:
    modules: set[str] = set()
    for relative in analyses:
        path = Path(relative)
        modules.add(path.stem.lower())
        for parent in path.parents:
            if parent != Path("."):
                modules.add(parent.name.lower())
        if path.name == "__init__.py":
            modules.add(path.parent.name.lower())
    if (root / "src").is_dir():
        modules.add("src")
    return frozenset(modules)


def _missing_dependencies(
    *,
    catalog: RuleCatalog,
    analyses: dict[str, SourceAnalysis],
    allowed: frozenset[str],
    local_modules: frozenset[str],
) -> tuple[Finding, ...]:
    grouped: dict[str, list[tuple[str, ImportRecord]]] = defaultdict(list)
    for relative, analysis in analyses.items():
        for record in analysis.imports:
            if record.type_checking:
                continue
            root = record.root.lower()
            if (
                root in _STDLIB
                or root in local_modules
                or root in allowed
                or record.module.startswith(".")
            ):
                continue
            grouped[root].append((relative, record))

    findings: list[Finding] = []
    for root in sorted(grouped):
        occurrences = sorted(
            grouped[root],
            key=lambda item: (item[0], item[1].line, item[1].column),
        )
        guarded = all(record.guarded for _, record in occurrences)
        first_file, first_record = occurrences[0]
        evidence = tuple(
            Evidence(
                kind="IMPORT",
                summary=f"{relative}:{record.line} imports {record.module}",
            )
            for relative, record in occurrences[:10]
        )
        findings.append(
            make_finding(
                catalog,
                "DEP-001",
                module_id="dependencies",
                status=FindingStatus.WARNING if guarded else FindingStatus.FAILED,
                evidence=evidence,
                file=first_file,
                location=_location(first_record),
                description=(
                    f"Module {root!r} is imported but not declared as a dependency."
                    + (" The import is guarded by try/except." if guarded else "")
                ),
                confidence=Confidence.MEDIUM,
            )
        )
    return tuple(findings)


def _unused_dependencies(
    *,
    catalog: RuleCatalog,
    metadata: ProjectMetadata,
    imports: tuple[ImportRecord, ...],
    dynamic: tuple[DynamicImportRecord, ...],
) -> tuple[Finding, ...]:
    used_roots = {record.root.lower() for record in imports}
    used_roots.update(record.module.split(".", 1)[0].lower() for record in dynamic if record.module)
    findings: list[Finding] = []
    seen: set[str] = set()
    for dependency in metadata.production_dependencies:
        if dependency.normalized_name in seen:
            continue
        seen.add(dependency.normalized_name)
        if dependency.normalized_name in _PACKAGING_TOOLS:
            continue
        roots = {dependency.normalized_name}
        roots.update(_IMPORT_OVERRIDES.get(dependency.normalized_name, ()))
        if roots & used_roots:
            continue
        support_base = _SUPPORT_DISTRIBUTIONS.get(dependency.normalized_name)
        if support_base is not None and support_base in used_roots:
            continue
        findings.append(
            make_finding(
                catalog,
                "DEP-002",
                module_id="dependencies",
                status=FindingStatus.INFO,
                evidence=(
                    Evidence(
                        kind="UNUSED_DECLARATION",
                        summary=(
                            f"{dependency.name} is declared in {dependency.source} "
                            "but no first-party import was found."
                        ),
                    ),
                ),
                file=dependency.source,
                location=_line_location(dependency.line),
                title=f"Declared dependency {dependency.name!r} is never imported",
                description=(
                    f"Declared production dependency {dependency.name!r} was not "
                    "found in first-party imports."
                ),
            )
        )
    return tuple(findings)


def _dynamic_results(
    *,
    catalog: RuleCatalog,
    metadata: ProjectMetadata,
    analyses: dict[str, SourceAnalysis],
    allowed: frozenset[str],
    local_modules: frozenset[str],
) -> tuple[tuple[Finding, ...], tuple[Finding, ...], CheckStatus | None]:
    dynamic_findings: list[Finding] = []
    hidden_findings: list[Finding] = []
    hiddenimports = {item.lower() for spec in metadata.specs for item in spec.hiddenimports}
    has_pyinstaller = "PyInstaller" in metadata.packagers
    for relative, analysis in analyses.items():
        for record in analysis.dynamic_imports:
            if record.type_checking:
                continue
            module_label = record.module or "a dynamically computed module"
            dynamic_findings.append(
                make_finding(
                    catalog,
                    "DEP-003",
                    module_id="dependencies",
                    status=FindingStatus.WARNING,
                    evidence=(
                        Evidence(
                            kind="DYNAMIC_IMPORT",
                            summary=f"Dynamic import of {module_label}.",
                        ),
                    ),
                    file=relative,
                    location=_line_location(record.line),
                    description=(
                        f"Dynamic import of {module_label} cannot be fully resolved by "
                        "static packaging analysis."
                    ),
                )
            )
            if not has_pyinstaller or not record.module:
                continue
            root = record.module.split(".", 1)[0].lower()
            if root in _STDLIB or root in local_modules or root in allowed:
                continue
            if record.module.lower() in hiddenimports or root in hiddenimports:
                continue
            hidden_findings.append(
                make_finding(
                    catalog,
                    "DEP-004",
                    module_id="dependencies",
                    status=FindingStatus.WARNING,
                    evidence=(
                        Evidence(
                            kind="HIDDEN_IMPORT_CANDIDATE",
                            summary=(
                                f"{record.module} is dynamically imported but not listed "
                                "in PyInstaller hiddenimports."
                            ),
                        ),
                    ),
                    file=relative,
                    location=_line_location(record.line),
                    description=(
                        f"Literal dynamic import {record.module!r} may need an explicit "
                        "PyInstaller hidden import."
                    ),
                )
            )
    status = CheckStatus.PASSED
    if dynamic_findings:
        status = CheckStatus.WARNING
    if not has_pyinstaller:
        return tuple(dynamic_findings), (), None
    return tuple(dynamic_findings), tuple(hidden_findings), status


def _platform_findings(
    *,
    catalog: RuleCatalog,
    declared: dict[str, tuple[DeclaredDependency, ...]],
    analyses: dict[str, SourceAnalysis],
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for relative, analysis in analyses.items():
        for record in analysis.imports:
            if record.platform_condition is None:
                continue
            dependencies = _dependencies_for_root(record.root.lower(), declared)
            if not dependencies:
                continue
            if any(
                any(marker in dependency.marker for marker in _PLATFORM_MARKERS)
                for dependency in dependencies
            ):
                continue
            findings.append(
                make_finding(
                    catalog,
                    "DEP-005",
                    module_id="dependencies",
                    status=FindingStatus.WARNING,
                    evidence=(
                        Evidence(
                            kind="PLATFORM_IMPORT",
                            summary=(
                                f"{relative}:{record.line} imports {record.module} under "
                                f"{record.platform_condition}."
                            ),
                        ),
                    ),
                    file=relative,
                    location=_location(record),
                    description=(
                        f"Import of {record.module} is platform-conditional, but its "
                        "dependency declaration has no environment marker."
                    ),
                )
            )
    return tuple(findings)


def _dev_contamination(
    *,
    catalog: RuleCatalog,
    metadata: ProjectMetadata,
    analyses: dict[str, SourceAnalysis],
    local_modules: frozenset[str],
) -> tuple[Finding, ...]:
    dev_names = {dependency.normalized_name for dependency in metadata.dev_dependencies}
    production_names = {
        dependency.normalized_name for dependency in metadata.production_dependencies
    }
    dev_roots: dict[str, str] = {}
    for name in sorted(dev_names):
        for root in (*_IMPORT_OVERRIDES.get(name, ()), name):
            dev_roots.setdefault(root.lower(), name)
    production_tool_roots: dict[str, str] = {}
    for name in sorted(production_names):
        for root in _DEV_TOOL_IMPORTS.get(name, ()):
            production_tool_roots.setdefault(root.lower(), name)
    if not dev_roots and not production_tool_roots:
        return ()

    findings: list[Finding] = []
    reported: set[tuple[str, int | None, str]] = set()
    for relative, analysis in analyses.items():
        for record in analysis.imports:
            if record.type_checking:
                continue
            root = record.root.lower()
            if root in local_modules:
                continue
            key = (relative, record.line, root)
            if key in reported:
                continue
            dev_package = dev_roots.get(root)
            production_tool = production_tool_roots.get(root)
            if dev_package is not None and dev_package not in production_names:
                reported.add(key)
                findings.append(
                    make_finding(
                        catalog,
                        "DEP-006",
                        module_id="dependencies",
                        status=FindingStatus.FAILED,
                        evidence=(
                            Evidence(
                                kind="DEV_IMPORT",
                                summary=(
                                    f"{relative}:{record.line} imports dev-only module "
                                    f"{record.module}."
                                ),
                            ),
                        ),
                        file=relative,
                        location=_location(record),
                        description=(
                            f"{record.module} is declared only as a development dependency "
                            "but is imported by first-party source."
                        ),
                        confidence=Confidence.MEDIUM,
                    )
                )
            elif production_tool is not None:
                reported.add(key)
                findings.append(
                    make_finding(
                        catalog,
                        "DEP-006",
                        module_id="dependencies",
                        status=FindingStatus.FAILED,
                        evidence=(
                            Evidence(
                                kind="DEV_TOOL_IMPORT",
                                summary=(
                                    f"{relative}:{record.line} imports {record.module}; "
                                    f"{production_tool} is declared as a production dependency."
                                ),
                            ),
                        ),
                        file=relative,
                        location=_location(record),
                        description=(
                            f"{record.module} is imported by first-party source and "
                            f"{production_tool} is declared as a production dependency, "
                            "but it is normally a development-only tool. If the application "
                            "genuinely uses it at runtime, document and test that use; "
                            "otherwise move it to a development dependency."
                        ),
                        confidence=Confidence.MEDIUM,
                    )
                )
    reported_specs: set[tuple[str, str]] = set()
    for spec in metadata.specs:
        for hidden in spec.hiddenimports:
            root = hidden.lower().split(".", 1)[0]
            if root in local_modules:
                continue
            spec_key = (spec.path, root)
            if spec_key in reported_specs:
                continue
            dev_package = dev_roots.get(root)
            production_tool = production_tool_roots.get(root)
            if dev_package is not None and dev_package not in production_names:
                reported_specs.add(spec_key)
                findings.append(
                    make_finding(
                        catalog,
                        "DEP-006",
                        module_id="dependencies",
                        status=FindingStatus.FAILED,
                        evidence=(
                            Evidence(
                                kind="DEV_HIDDEN_IMPORT",
                                summary=(f"{spec.path} lists dev-only hidden import {hidden}."),
                            ),
                        ),
                        file=spec.path,
                        confidence=Confidence.MEDIUM,
                    )
                )
            elif production_tool is not None:
                reported_specs.add(spec_key)
                findings.append(
                    make_finding(
                        catalog,
                        "DEP-006",
                        module_id="dependencies",
                        status=FindingStatus.FAILED,
                        evidence=(
                            Evidence(
                                kind="DEV_TOOL_HIDDEN_IMPORT",
                                summary=(
                                    f"{spec.path} lists hidden import {hidden}; "
                                    f"{production_tool} is declared as a production dependency."
                                ),
                            ),
                        ),
                        file=spec.path,
                        confidence=Confidence.MEDIUM,
                    )
                )
    return tuple(findings)


def _unpinned_dependencies(
    catalog: RuleCatalog,
    metadata: ProjectMetadata,
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    seen: set[str] = set()
    for dependency in metadata.production_dependencies:
        if dependency.normalized_name in seen:
            continue
        seen.add(dependency.normalized_name)
        if dependency.specifier.strip() not in {"", "*"}:
            continue
        findings.append(
            make_finding(
                catalog,
                "DEP-007",
                module_id="dependencies",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="UNPINNED",
                        summary=(
                            f"{dependency.name} has no version constraint in {dependency.source}."
                        ),
                    ),
                ),
                file=dependency.source,
                location=_line_location(dependency.line),
            )
        )
    return tuple(findings)


def _metadata_inconsistencies(
    catalog: RuleCatalog,
    metadata: ProjectMetadata,
) -> tuple[Finding, ...]:
    grouped: dict[str, list[DeclaredDependency]] = defaultdict(list)
    for dependency in metadata.dependencies:
        if dependency.specifier.strip():
            grouped[dependency.normalized_name].append(dependency)
    findings: list[Finding] = []
    for name in sorted(grouped):
        dependencies = grouped[name]
        specifiers = {dependency.specifier.strip() for dependency in dependencies}
        if len(specifiers) <= 1:
            continue
        evidence = tuple(
            Evidence(
                kind="VERSION_SPECIFIER",
                summary=(f"{dependency.source}: {dependency.name}{dependency.specifier}"),
            )
            for dependency in dependencies[:10]
        )
        findings.append(
            make_finding(
                catalog,
                "DEP-008",
                module_id="dependencies",
                status=FindingStatus.WARNING,
                evidence=evidence,
                file=dependencies[0].source,
                location=_line_location(dependencies[0].line),
                description=(
                    f"Dependency {name!r} has different version specifiers across metadata files."
                ),
            )
        )
    return tuple(findings)


def _native_dependencies(
    catalog: RuleCatalog,
    metadata: ProjectMetadata,
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    seen: set[str] = set()
    for dependency in metadata.production_dependencies:
        if dependency.normalized_name in seen:
            continue
        seen.add(dependency.normalized_name)
        if dependency.normalized_name not in _NATIVE_PACKAGES:
            continue
        findings.append(
            make_finding(
                catalog,
                "DEP-009",
                module_id="dependencies",
                status=FindingStatus.INFO,
                evidence=(
                    Evidence(
                        kind="NATIVE_EXTENSION",
                        summary=(f"{dependency.name} is known to ship native extensions."),
                    ),
                ),
                file=dependency.source,
                location=_line_location(dependency.line),
            )
        )
    return tuple(findings)


def _dependencies_for_root(
    root: str,
    declared: dict[str, tuple[DeclaredDependency, ...]],
) -> tuple[DeclaredDependency, ...]:
    direct = declared.get(root)
    if direct:
        return direct
    for name, dependencies in declared.items():
        if root in {item.lower() for item in _IMPORT_OVERRIDES.get(name, ())}:
            return dependencies
    return ()


def _check_for_findings(
    catalog: RuleCatalog,
    rule_id: str,
    *,
    findings: Iterable[Finding],
    passed_detail: str,
) -> CheckResult:
    values = tuple(findings)
    if not values:
        return make_check(
            catalog,
            rule_id,
            module_id="dependencies",
            status=CheckStatus.PASSED,
            detail=passed_detail,
        )
    if any(finding.status is FindingStatus.FAILED for finding in values):
        status = CheckStatus.FAILED
    elif any(finding.status is FindingStatus.WARNING for finding in values):
        status = CheckStatus.WARNING
    else:
        status = CheckStatus.PASSED
    severity = min((finding.severity for finding in values), key=lambda item: item.rank)
    confidence = min(
        (finding.confidence for finding in values),
        key=lambda item: item.rank,
    )
    return make_check(
        catalog,
        rule_id,
        module_id="dependencies",
        status=status,
        severity=severity,
        confidence=confidence,
        detail=f"{len(values)} finding(s).",
    )


def _location(record: ImportRecord) -> Location | None:
    if record.line <= 0:
        return None
    return Location(
        line=record.line,
        column=record.column if record.column > 0 else None,
    )


def _line_location(line: int | None) -> Location | None:
    return None if line is None or line <= 0 else Location(line=line)
