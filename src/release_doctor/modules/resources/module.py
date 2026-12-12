"""Resource and path inspection.

Phase 3 inspects Python source and PyInstaller spec files statically. It never
imports, executes, or extracts anything from the inspected project.
"""

from __future__ import annotations

import fnmatch
import posixpath
from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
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
from release_doctor.io.paths import relative_error_text, relative_posix_path
from release_doctor.io.safe_fs import SOURCE_EXCLUDED_DIRS, scan_files
from release_doctor.modules.support import make_check, make_finding
from release_doctor.parsing.pyinstaller_spec import (
    SpecDataEntry,
    SpecInfo,
    find_spec_files,
    inspect_spec,
)
from release_doctor.parsing.resource_paths import (
    ResourceParseError,
    ResourceReference,
    analyze_file_resources,
)
from release_doctor.rules.catalog import RuleCatalog

_CONSUMER_APIS = {
    "Image.open",
    "PIL.Image.open",
    "QFile",
    "QFontDatabase.addApplicationFont",
    "QIcon",
    "QMovie",
    "QPixmap",
    "QSound",
    "codecs.open",
    "io.open",
    "loadUi",
    "open",
    "pygame.image.load",
    "pygame.mixer.Sound",
    "pygame.mixer.music.load",
    "sqlite3.connect",
}
_FILE_CONSUMER_APIS = _CONSUMER_APIS - {"sqlite3.connect"}
_RESOURCE_FIELDS = frozenset({"binaries", "datas", "entry_scripts", "runtime_hooks"})


@dataclass(frozen=True, slots=True)
class _Scan:
    references: tuple[ResourceReference, ...]
    parse_errors: tuple[str, ...]
    warnings: tuple[str, ...]


class ResourcesModule:
    module_id = "resources"
    module_name = "Resource & Path Inspector"
    requires: Collection[str] = ("fingerprint",)
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def __init__(self, catalog: RuleCatalog) -> None:
        self._catalog = catalog

    def run(self, context: DiagnosticContext) -> ModuleResult:
        scan = _scan_sources(context)
        specs = tuple(
            inspect_spec(path, root=context.project_root)
            for path in find_spec_files(context.project_root)
        )
        pyinstaller = bool(specs) or context.profile.packager == "PyInstaller"

        findings: list[Finding] = []
        missing = _missing_findings(self._catalog, scan.references, context)
        findings.extend(missing)
        cwd = _cwd_findings(self._catalog, scan.references)
        findings.extend(cwd)
        data = _pyinstaller_data_findings(
            self._catalog,
            scan.references,
            specs,
            context,
            pyinstaller=pyinstaller,
        )
        findings.extend(data)
        onefile = _onefile_write_findings(
            self._catalog,
            scan.references,
            specs,
            context,
            pyinstaller=pyinstaller,
        )
        findings.extend(onefile)
        external = _external_config_findings(self._catalog, scan.references)
        findings.extend(external)
        absolute = list(_absolute_findings(self._catalog, scan.references))
        absolute.extend(_absolute_spec_findings(self._catalog, specs))
        absolute = list(_dedupe_findings(absolute))
        findings.extend(absolute)
        dynamic = list(_dynamic_findings(self._catalog, scan.references))
        dynamic.extend(_spec_declaration_findings(self._catalog, specs, context))
        dynamic = list(_dedupe_findings(dynamic))
        findings.extend(dynamic)

        checks: list[CheckResult] = [
            _check_for_findings(
                self._catalog,
                "RES-001",
                findings=missing,
                passed_detail="No missing statically resolvable resources were found.",
            ),
            _check_for_findings(
                self._catalog,
                "RES-002",
                findings=cwd,
                passed_detail="No working-directory-dependent resource paths were found.",
            ),
            _data_check(
                self._catalog,
                findings=data,
                specs=specs,
                pyinstaller=pyinstaller,
            ),
            _onefile_check(
                self._catalog,
                findings=onefile,
                specs=specs,
                context=context,
                pyinstaller=pyinstaller,
            ),
            _check_for_findings(
                self._catalog,
                "RES-005",
                findings=external,
                passed_detail="No external configuration paths escape the project root.",
            ),
            _check_for_findings(
                self._catalog,
                "RES-006",
                findings=absolute,
                passed_detail="No absolute development paths were found.",
            ),
            _check_for_findings(
                self._catalog,
                "RES-007",
                findings=dynamic,
                passed_detail="No dynamically constructed resource paths were found.",
            ),
        ]

        errors: tuple[ModuleError, ...] = ()
        notes = list(scan.warnings)
        if scan.parse_errors:
            errors = (
                ModuleError(
                    code="SYS-003",
                    message=(
                        f"{len(scan.parse_errors)} Python file(s) could not be parsed for "
                        "resource references."
                    ),
                    module_id=self.module_id,
                ),
            )
            error_finding = _input_error_finding(self._catalog, scan.parse_errors)
            findings.append(error_finding)
            checks.append(
                _check_for_findings(
                    self._catalog,
                    "SYS-003",
                    findings=(error_finding,),
                    passed_detail="All inspected inputs were parsed.",
                )
            )
        elif scan.warnings:
            warning_finding = _scan_warning_finding(self._catalog, scan.warnings)
            findings.append(warning_finding)
            checks.append(
                _check_for_findings(
                    self._catalog,
                    "SYS-003",
                    findings=(warning_finding,),
                    passed_detail="The source scan completed within its bounds.",
                )
            )

        spec_errors = [spec.path for spec in specs if spec.parse_error is not None]
        if spec_errors:
            notes.append("PyInstaller spec file(s) could not be parsed: " + ", ".join(spec_errors))

        status = CheckStatus.ERROR if scan.parse_errors else CheckStatus.PASSED
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=status,
            checks=tuple(checks),
            findings=tuple(findings),
            errors=errors,
            notes=tuple(sorted(set(notes))),
        )


def _scan_sources(context: DiagnosticContext) -> _Scan:
    excluded = SOURCE_EXCLUDED_DIRS | frozenset(context.options.exclude_dirs)
    scan = scan_files(
        context.project_root,
        max_files=context.limits.max_files,
        max_depth=context.limits.max_depth,
        excluded_dirs=excluded,
    )
    references: list[ResourceReference] = []
    parse_errors: list[str] = []
    for path in scan.files:
        if path.suffix != ".py" or path.name in {"setup.py", "conftest.py"}:
            continue
        relative = relative_posix_path(path, context.project_root)
        try:
            references.extend(
                analyze_file_resources(
                    path,
                    file=relative,
                    max_bytes=context.limits.max_file_size_bytes,
                )
            )
        except (OSError, ResourceParseError) as exc:
            parse_errors.append(f"{relative}: {relative_error_text(exc, context.project_root)}")
    warnings = list(scan.warnings)
    if not scan.complete and not warnings:
        warnings.append("source scan did not complete within its configured bounds")
    return _Scan(
        references=tuple(references),
        parse_errors=tuple(sorted(set(parse_errors))),
        warnings=tuple(sorted(set(warnings))),
    )


def _missing_findings(
    catalog: RuleCatalog,
    references: tuple[ResourceReference, ...],
    context: DiagnosticContext,
) -> tuple[Finding, ...]:
    grouped: dict[str, list[ResourceReference]] = defaultdict(list)
    for reference in references:
        if reference.dynamic or reference.intent == "write":
            continue
        if reference.base not in {"cwd", "relative", "source_dir"}:
            continue
        if reference.path is None or reference.escapes_root:
            continue
        exists, is_file, is_dir = _probe(context.project_root, reference.path)
        if exists and is_file:
            continue
        if exists and is_dir and reference.api not in _FILE_CONSUMER_APIS:
            continue
        grouped[reference.path].append(reference)

    findings: list[Finding] = []
    for path in sorted(grouped):
        occurrences = sorted(grouped[path], key=lambda item: (item.file, item.line, item.column))
        first = occurrences[0]
        exists, _, is_dir = _probe(context.project_root, path)
        description = f"Referenced resource {path!r} does not exist in the project."
        if exists and is_dir:
            description = f"Referenced resource {path!r} resolves to a directory, not a file."
        findings.append(
            make_finding(
                catalog,
                "RES-001",
                module_id="resources",
                status=FindingStatus.FAILED,
                evidence=tuple(
                    _reference_evidence(reference, label="RESOURCE_REFERENCE")
                    for reference in occurrences[:10]
                ),
                file=first.file,
                location=_location(first),
                description=description,
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
            )
        )
    return tuple(findings)


def _cwd_findings(
    catalog: RuleCatalog,
    references: tuple[ResourceReference, ...],
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for reference in references:
        if reference.dynamic or reference.intent == "write":
            continue
        if reference.base not in {"cwd", "relative"}:
            continue
        findings.append(
            make_finding(
                catalog,
                "RES-002",
                module_id="resources",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="SOURCE_PATTERN",
                        summary=f"{reference.expression} uses a relative path",
                        excerpt=reference.expression,
                    ),
                ),
                file=reference.file,
                location=_location(reference),
                description=(
                    "The path resolves against the process working directory rather than "
                    "the executable or bundle location."
                ),
                severity=Severity.MEDIUM,
                confidence=Confidence.MEDIUM,
            )
        )
    return tuple(findings)


def _pyinstaller_data_findings(
    catalog: RuleCatalog,
    references: tuple[ResourceReference, ...],
    specs: tuple[SpecInfo, ...],
    context: DiagnosticContext,
    *,
    pyinstaller: bool,
) -> tuple[Finding, ...]:
    if not pyinstaller:
        return ()
    parsed_specs = tuple(spec for spec in specs if spec.parse_error is None)
    if not parsed_specs:
        return ()
    grouped: dict[str, list[ResourceReference]] = defaultdict(list)
    for reference in references:
        if reference.dynamic or reference.intent == "write":
            continue
        if reference.base not in {"cwd", "meipass", "relative", "source_dir"}:
            continue
        path = reference.path
        if path is None or reference.escapes_root:
            continue
        exists, is_file, _ = _probe(context.project_root, path)
        if reference.base != "meipass" and not (exists and is_file):
            continue
        grouped[path].append(reference)

    findings: list[Finding] = []
    for path in sorted(grouped):
        covered, uncertain = _data_coverage(path, parsed_specs, context.project_root)
        if covered:
            continue
        occurrences = sorted(grouped[path], key=lambda item: (item.file, item.line, item.column))
        first = occurrences[0]
        confidence = Confidence.LOW if uncertain else Confidence.MEDIUM
        evidence = [
            _reference_evidence(reference, label="RESOURCE_REFERENCE")
            for reference in occurrences[:8]
        ]
        evidence.extend(
            Evidence(
                kind="PYINSTALLER_SPEC",
                summary=f"{spec.path} has no datas entry covering {path!r}.",
            )
            for spec in parsed_specs
        )
        findings.append(
            make_finding(
                catalog,
                "RES-003",
                module_id="resources",
                status=FindingStatus.WARNING,
                evidence=tuple(evidence[:10]),
                file=first.file,
                location=_location(first),
                description=(
                    f"Resource {path!r} is referenced by source but is not covered by a "
                    "statically inspectable PyInstaller datas declaration. The audit does "
                    "not interpret --add-data arguments, build scripts, or environment-driven "
                    "build commands, so the resource can still be present in the final build."
                    + (
                        " The spec contains unresolved or collection expressions, so "
                        "coverage is uncertain."
                        if uncertain
                        else ""
                    )
                ),
                severity=Severity.HIGH,
                confidence=confidence,
            )
        )
    return tuple(findings)


def _onefile_write_findings(
    catalog: RuleCatalog,
    references: tuple[ResourceReference, ...],
    specs: tuple[SpecInfo, ...],
    context: DiagnosticContext,
    *,
    pyinstaller: bool,
) -> tuple[Finding, ...]:
    if not pyinstaller or _effective_mode(context, specs) is not PackagerMode.ONEFILE:
        return ()
    findings: list[Finding] = []
    for reference in references:
        if reference.dynamic or reference.intent != "write":
            continue
        if reference.base != "meipass":
            continue
        findings.append(
            make_finding(
                catalog,
                "RES-004",
                module_id="resources",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="ONEFILE_WRITE",
                        summary=(
                            f"{reference.expression} writes to a sys._MEIPASS path in a "
                            "one-file build."
                        ),
                        excerpt=reference.expression,
                    ),
                ),
                file=reference.file,
                location=_location(reference),
                description=(
                    "A one-file PyInstaller build extracts sys._MEIPASS to a temporary "
                    "directory that is removed when the process exits."
                ),
                severity=Severity.MEDIUM,
                confidence=Confidence.MEDIUM,
            )
        )
    return tuple(findings)


def _external_config_findings(
    catalog: RuleCatalog,
    references: tuple[ResourceReference, ...],
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for reference in references:
        if reference.dynamic or not reference.is_config or not reference.escapes_root:
            continue
        findings.append(
            make_finding(
                catalog,
                "RES-005",
                module_id="resources",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="EXTERNAL_CONFIG",
                        summary=(
                            f"{reference.expression} resolves outside the project root "
                            f"to {reference.path!r}."
                        ),
                        excerpt=reference.expression,
                    ),
                ),
                file=reference.file,
                location=_location(reference),
                description=(
                    "The configuration path depends on files outside the project tree, "
                    "which may not exist after installation."
                ),
                severity=Severity.MEDIUM,
                confidence=Confidence.MEDIUM,
            )
        )
    return tuple(findings)


def _absolute_findings(
    catalog: RuleCatalog,
    references: tuple[ResourceReference, ...],
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for reference in references:
        if reference.dynamic or reference.base != "absolute" or not reference.resource_like:
            continue
        findings.append(
            make_finding(
                catalog,
                "RES-006",
                module_id="resources",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="ABSOLUTE_PATH",
                        summary=f"{reference.expression} uses an absolute path.",
                        excerpt=reference.expression,
                    ),
                ),
                file=reference.file,
                location=_location(reference),
                description=(
                    f"Absolute path {reference.raw!r} is tied to a development machine "
                    "and is unlikely to exist after distribution."
                ),
                severity=Severity.MEDIUM,
                confidence=Confidence.HIGH,
            )
        )
    return tuple(findings)


def _absolute_spec_findings(
    catalog: RuleCatalog,
    specs: tuple[SpecInfo, ...],
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for spec in specs:
        if spec.parse_error is not None:
            continue
        for value in spec.pathex:
            if _is_absolute(value):
                findings.append(_spec_absolute_finding(catalog, spec, value, "pathex", 0))
        for entry in (*spec.data_entries, *spec.binary_entries):
            if _is_absolute(entry.source):
                findings.append(
                    _spec_absolute_finding(catalog, spec, entry.source, "datas", entry.line)
                )
        for value in (*spec.entry_scripts, *spec.runtime_hooks):
            if _is_absolute(value):
                findings.append(
                    _spec_absolute_finding(
                        catalog, spec, value, "entry path", spec.entry_script_line
                    )
                )
    return tuple(findings)


def _spec_absolute_finding(
    catalog: RuleCatalog,
    spec: SpecInfo,
    value: str,
    field: str,
    line: int,
) -> Finding:
    return make_finding(
        catalog,
        "RES-006",
        module_id="resources",
        status=FindingStatus.WARNING,
        evidence=(
            Evidence(
                kind="ABSOLUTE_PATH",
                summary=f"{spec.path} {field} references absolute path {value!r}.",
                excerpt=value,
            ),
        ),
        file=spec.path,
        location=_line_location(line),
        description=(
            f"PyInstaller spec {spec.path!r} contains absolute path {value!r}, which "
            "is tied to a development machine."
        ),
        severity=Severity.MEDIUM,
        confidence=Confidence.HIGH,
    )


def _dynamic_findings(
    catalog: RuleCatalog,
    references: tuple[ResourceReference, ...],
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for reference in references:
        if not reference.dynamic:
            continue
        findings.append(
            make_finding(
                catalog,
                "RES-007",
                module_id="resources",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="DYNAMIC_RESOURCE",
                        summary=(
                            f"{reference.api} receives a path that cannot be resolved "
                            f"statically: {reference.expression}"
                        ),
                        excerpt=reference.expression,
                    ),
                ),
                file=reference.file,
                location=_location(reference),
                description=(
                    "The resource path is constructed dynamically. No missing-file "
                    "conclusion was reached."
                ),
                severity=Severity.LOW,
                confidence=Confidence.LOW,
            )
        )
    return tuple(findings)


def _spec_declaration_findings(
    catalog: RuleCatalog,
    specs: tuple[SpecInfo, ...],
    context: DiagnosticContext,
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for spec in specs:
        if spec.parse_error is not None:
            continue
        for entry, field in (
            *((entry, "datas") for entry in spec.data_entries),
            *((entry, "binaries") for entry in spec.binary_entries),
        ):
            findings.extend(_spec_entry_findings(catalog, spec, entry, field, context))
        for script in spec.entry_scripts:
            findings.extend(
                _spec_path_findings(
                    catalog,
                    spec,
                    script,
                    field="entry script",
                    line=spec.entry_script_line,
                    context=context,
                )
            )
        for hook in spec.runtime_hooks:
            findings.extend(
                _spec_path_findings(
                    catalog,
                    spec,
                    hook,
                    field="runtime hook",
                    line=0,
                    context=context,
                )
            )
        for unresolved in spec.unresolved:
            if unresolved.field not in _RESOURCE_FIELDS:
                continue
            findings.append(
                make_finding(
                    catalog,
                    "RES-007",
                    module_id="resources",
                    status=FindingStatus.WARNING,
                    evidence=(
                        Evidence(
                            kind="UNRESOLVED_SPEC_EXPRESSION",
                            summary=(
                                f"{spec.path} {unresolved.field} expression could not be "
                                f"resolved statically: {unresolved.expression}"
                            ),
                            excerpt=unresolved.expression,
                        ),
                    ),
                    file=spec.path,
                    location=_line_location(unresolved.line),
                    description=(
                        f"The PyInstaller spec {unresolved.field!r} field is computed and "
                        "was not executed."
                    ),
                    severity=Severity.LOW,
                    confidence=Confidence.LOW,
                )
            )
    return tuple(findings)


def _spec_entry_findings(
    catalog: RuleCatalog,
    spec: SpecInfo,
    entry: SpecDataEntry,
    field: str,
    context: DiagnosticContext,
) -> tuple[Finding, ...]:
    source = entry.source
    if _has_glob(source):
        return (
            make_finding(
                catalog,
                "RES-007",
                module_id="resources",
                status=FindingStatus.WARNING,
                evidence=(
                    Evidence(
                        kind="UNRESOLVED_SPEC_EXPRESSION",
                        summary=(
                            f"{spec.path} {field} uses glob pattern {source!r}, which "
                            "cannot be resolved statically."
                        ),
                        excerpt=source,
                    ),
                ),
                file=spec.path,
                location=_line_location(entry.line),
                description=(
                    "A glob pattern in PyInstaller data configuration is resolved by the "
                    "build, not by static analysis."
                ),
                severity=Severity.LOW,
                confidence=Confidence.LOW,
            ),
        )
    if _is_absolute(source):
        return ()
    resolved = _resolve_spec_source(spec.path, source)
    exists, _, _ = _probe(context.project_root, resolved)
    if exists:
        return ()
    return (
        make_finding(
            catalog,
            "RES-001",
            module_id="resources",
            status=FindingStatus.FAILED,
            evidence=(
                Evidence(
                    kind="SPEC_DECLARATION",
                    summary=(
                        f"{spec.path} declares {field} source {source!r}, but "
                        f"{resolved!r} does not exist."
                    ),
                    excerpt=source,
                ),
            ),
            file=spec.path,
            location=_line_location(entry.line),
            description=(f"PyInstaller {field} source {source!r} does not exist in the project."),
            severity=Severity.HIGH,
            confidence=Confidence.HIGH,
        ),
    )


def _spec_path_findings(
    catalog: RuleCatalog,
    spec: SpecInfo,
    value: str,
    *,
    field: str,
    line: int,
    context: DiagnosticContext,
) -> tuple[Finding, ...]:
    if _is_absolute(value) or _has_glob(value):
        return ()
    resolved = _resolve_spec_source(spec.path, value)
    exists, _, _ = _probe(context.project_root, resolved)
    if exists:
        return ()
    return (
        make_finding(
            catalog,
            "RES-001",
            module_id="resources",
            status=FindingStatus.FAILED,
            evidence=(
                Evidence(
                    kind="SPEC_DECLARATION",
                    summary=(
                        f"{spec.path} declares {field} {value!r}, but {resolved!r} does not exist."
                    ),
                    excerpt=value,
                ),
            ),
            file=spec.path,
            location=_line_location(line),
            description=f"PyInstaller {field} {value!r} does not exist in the project.",
            severity=Severity.HIGH,
            confidence=Confidence.HIGH,
        ),
    )


def _data_check(
    catalog: RuleCatalog,
    *,
    findings: tuple[Finding, ...],
    specs: tuple[SpecInfo, ...],
    pyinstaller: bool,
) -> CheckResult:
    if not pyinstaller:
        return make_check(
            catalog,
            "RES-003",
            module_id="resources",
            status=CheckStatus.NOT_APPLICABLE,
            detail="The project does not use PyInstaller.",
        )
    if not specs:
        return make_check(
            catalog,
            "RES-003",
            module_id="resources",
            status=CheckStatus.SKIPPED,
            skip_reason=SkipReason.INPUT_NOT_PROVIDED,
            detail="No PyInstaller spec file was found, so datas cannot be compared.",
        )
    parsed = tuple(spec for spec in specs if spec.parse_error is None)
    if not parsed:
        return make_check(
            catalog,
            "RES-003",
            module_id="resources",
            status=CheckStatus.SKIPPED,
            skip_reason=SkipReason.INPUT_NOT_PROVIDED,
            detail="No PyInstaller spec file could be parsed.",
        )
    if len(parsed) != len(specs):
        return make_check(
            catalog,
            "RES-003",
            module_id="resources",
            status=CheckStatus.SKIPPED,
            skip_reason=SkipReason.INPUT_NOT_PROVIDED,
            detail="One or more PyInstaller spec files could not be parsed.",
        )
    return _check_for_findings(
        catalog,
        "RES-003",
        findings=findings,
        passed_detail="No existing referenced resource is missing from PyInstaller datas.",
    )


def _onefile_check(
    catalog: RuleCatalog,
    *,
    findings: tuple[Finding, ...],
    specs: tuple[SpecInfo, ...],
    context: DiagnosticContext,
    pyinstaller: bool,
) -> CheckResult:
    if not pyinstaller:
        return make_check(
            catalog,
            "RES-004",
            module_id="resources",
            status=CheckStatus.NOT_APPLICABLE,
            detail="The project does not use PyInstaller.",
        )
    mode = _effective_mode(context, specs)
    if mode is PackagerMode.ONEDIR:
        return make_check(
            catalog,
            "RES-004",
            module_id="resources",
            status=CheckStatus.NOT_APPLICABLE,
            detail="The PyInstaller build is one-folder, not one-file.",
        )
    if mode is not PackagerMode.ONEFILE:
        return make_check(
            catalog,
            "RES-004",
            module_id="resources",
            status=CheckStatus.SKIPPED,
            skip_reason=SkipReason.PROFILE_AMBIGUOUS,
            detail="The PyInstaller one-file/one-folder mode could not be determined.",
        )
    return _check_for_findings(
        catalog,
        "RES-004",
        findings=findings,
        passed_detail="No writes to sys._MEIPASS paths were found in a one-file build.",
    )


def _effective_mode(context: DiagnosticContext, specs: tuple[SpecInfo, ...]) -> PackagerMode:
    modes = {spec.mode for spec in specs if spec.parse_error is None}
    if PackagerMode.ONEFILE in modes:
        return PackagerMode.ONEFILE
    if PackagerMode.ONEDIR in modes:
        return PackagerMode.ONEDIR
    return context.profile.packager_mode or PackagerMode.UNKNOWN


def _data_coverage(
    project_path: str,
    specs: tuple[SpecInfo, ...],
    root: Path,
) -> tuple[bool, bool]:
    covered = False
    uncertain = False
    for spec in specs:
        if spec.has_unresolved_resources or spec.collect_calls:
            uncertain = True
        for entry in spec.data_entries:
            source = entry.source.replace("\\", "/")
            if _has_glob(source):
                pattern = _normalize_spec_source(spec.path, source)
                if fnmatch.fnmatch(project_path, pattern):
                    covered = True
                else:
                    uncertain = True
                continue
            if _is_absolute(source):
                relative = _absolute_inside_root(source, root)
                if relative is None:
                    uncertain = True
                elif _covers(relative, project_path):
                    covered = True
                continue
            if _covers(_normalize_spec_source(spec.path, source), project_path):
                covered = True
    return covered, uncertain


def _covers(source: str, project_path: str) -> bool:
    if source in {"", "."}:
        return True
    return project_path == source or project_path.startswith(source.rstrip("/") + "/")


def _absolute_inside_root(value: str, root: Path) -> str | None:
    path = Path(value)
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    return relative_posix_path(path, root, resolve=True)


def _resolve_spec_source(spec_path: str, source: str) -> str:
    source = source.replace("\\", "/")
    spec_dir = str(PurePosixPath(spec_path).parent)
    return posixpath.normpath(posixpath.join(spec_dir, source))


def _normalize_spec_source(spec_path: str, source: str) -> str:
    return _resolve_spec_source(spec_path, source)


def _probe(root: Path, relative: str) -> tuple[bool, bool, bool]:
    if relative in {"", "."}:
        return True, False, True
    target = root / relative
    try:
        return target.exists(), target.is_file(), target.is_dir()
    except OSError:
        return False, False, False


def _reference_evidence(reference: ResourceReference, *, label: str) -> Evidence:
    return Evidence(
        kind=label,
        summary=f"{reference.file}:{reference.line} references {reference.raw}",
        excerpt=reference.expression,
    )


def _input_error_finding(catalog: RuleCatalog, errors: tuple[str, ...]) -> Finding:
    return make_finding(
        catalog,
        "SYS-003",
        module_id="resources",
        status=FindingStatus.ERROR,
        evidence=tuple(Evidence(kind="PARSE_ERROR", summary=error) for error in errors[:10]),
        file=errors[0].split(":", 1)[0] if errors else None,
        description=(f"{len(errors)} Python file(s) could not be parsed for resource references."),
        severity=Severity.MEDIUM,
        confidence=Confidence.HIGH,
    )


def _scan_warning_finding(catalog: RuleCatalog, warnings: tuple[str, ...]) -> Finding:
    return make_finding(
        catalog,
        "SYS-003",
        module_id="resources",
        status=FindingStatus.WARNING,
        evidence=tuple(Evidence(kind="SCAN_LIMIT", summary=item) for item in warnings[:10]),
        description=(
            "The resource source scan did not complete within its configured bounds; "
            "resource coverage is incomplete."
        ),
        severity=Severity.MEDIUM,
        confidence=Confidence.HIGH,
    )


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
            module_id="resources",
            status=CheckStatus.PASSED,
            detail=passed_detail,
        )
    if any(finding.status is FindingStatus.ERROR for finding in values):
        status = CheckStatus.ERROR
    elif any(finding.status is FindingStatus.FAILED for finding in values):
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
        module_id="resources",
        status=status,
        severity=severity,
        confidence=confidence,
        detail=f"{len(values)} finding(s).",
    )


def _dedupe_findings(findings: Iterable[Finding]) -> tuple[Finding, ...]:
    ordered = sorted(
        findings,
        key=lambda item: (
            item.rule_id,
            item.file or "",
            0 if item.location is None or item.location.line is None else item.location.line,
            item.fingerprint,
        ),
    )
    seen: set[str] = set()
    unique: list[Finding] = []
    for finding in ordered:
        if finding.fingerprint in seen:
            continue
        seen.add(finding.fingerprint)
        unique.append(finding)
    return tuple(unique)


def _location(reference: ResourceReference) -> Location | None:
    if reference.line <= 0:
        return None
    return Location(
        line=reference.line,
        column=reference.column if reference.column > 0 else None,
    )


def _line_location(line: int) -> Location | None:
    return None if line <= 0 else Location(line=line)


def _has_glob(value: str) -> bool:
    return any(char in value for char in "*?[")


def _is_absolute(value: str) -> bool:
    normalized = value.replace("\\", "/")
    return PurePosixPath(normalized).is_absolute() or PureWindowsPath(value).is_absolute()
