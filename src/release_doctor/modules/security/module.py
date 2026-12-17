"""Security and distribution inspection.

Phase 5 statically scans the project and, when supplied, the release artifact for
secret material and development-only files. It also reports Authenticode facts
for the main Windows executable and gives SmartScreen guidance.

The module never imports or executes project code, never launches an executable
or installer, and never copies a secret value into a finding. Signature
verification is capability-gated; a missing verifier is a skipped check, not a
pass.
"""

from __future__ import annotations

import tomllib
from collections.abc import Collection
from pathlib import Path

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
)
from release_doctor.engine.context import DiagnosticContext
from release_doctor.io.paths import relative_posix_path
from release_doctor.io.redaction import redacted_length_summary
from release_doctor.io.safe_fs import DEFAULT_EXCLUDED_DIRS, read_text_bounded, scan_files
from release_doctor.modules.support import (
    check_for_findings,
    expected_executable_name,
    make_check,
    make_finding,
    select_main_executable,
)
from release_doctor.parsing.artifact import ArtifactInventory, scan_artifact
from release_doctor.parsing.authenticode import (
    STATE_ERROR,
    STATE_EXPIRED,
    STATE_INVALID,
    STATE_UNSIGNED,
    STATE_VALID,
    SignatureInfo,
    SignatureVerifier,
    SigntoolVerifier,
)
from release_doctor.parsing.pe import parse_pe
from release_doctor.parsing.pyinstaller_spec import find_spec_files, inspect_spec
from release_doctor.parsing.secrets import (
    SecretHit,
    is_scannable_text,
    scan_text,
    secret_file_kind,
)
from release_doctor.rules.catalog import RuleCatalog

_MODULE_ID = "security"
_SEC_RULES = tuple(f"SEC-{index:03d}" for index in range(1, 12))
_MAX_PER_RULE = 20

_DATABASE_SUFFIXES = frozenset({".accdb", ".db", ".mdb", ".sqlite", ".sqlite3"})
_DEBUG_SUFFIXES = frozenset({".core", ".dmp", ".log"})
_DEBUG_NAME_PREFIXES = ("hs_err_pid",)


class SecurityModule:
    module_id = _MODULE_ID
    module_name = "Security and Distribution Inspector"
    requires: Collection[str] = ("fingerprint",)
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def __init__(
        self,
        catalog: RuleCatalog,
        *,
        verifier: SignatureVerifier | None = None,
    ) -> None:
        self._catalog = catalog
        self._verifier = verifier

    def run(self, context: DiagnosticContext) -> ModuleResult:
        findings: list[Finding] = []
        checks: list[CheckResult] = []
        errors: list[ModuleError] = []
        notes: set[str] = set()

        project_scan = _scan_project(context)
        notes.update(project_scan.notes)

        artifact_scan = _scan_artifact(context)
        notes.update(artifact_scan.notes)

        hits = project_scan.hits + artifact_scan.hits
        credential_files = project_scan.credential_files + artifact_scan.credential_files
        scan_complete = project_scan.complete and (
            context.artifact_root is None or artifact_scan.complete
        )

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

        def add_or_skip(rule_id: str, values: list[Finding], passed: str) -> None:
            if values:
                add(rule_id, values, passed)
            elif not scan_complete:
                checks.append(
                    make_check(
                        self._catalog,
                        rule_id,
                        module_id=_MODULE_ID,
                        status=CheckStatus.SKIPPED,
                        skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
                        detail=_scan_incomplete_detail(project_scan, artifact_scan),
                    )
                )
            else:
                add(rule_id, values, passed)

        def add_artifact(rule_id: str, values: list[Finding], passed: str) -> None:
            """Report visible artifact evidence; skip absence on a partial inventory."""
            findings.extend(values)
            if values:
                checks.append(
                    check_for_findings(
                        self._catalog,
                        rule_id,
                        module_id=_MODULE_ID,
                        findings=tuple(values),
                        passed_detail=passed,
                    )
                )
            elif artifact_scan.complete:
                checks.append(
                    check_for_findings(
                        self._catalog,
                        rule_id,
                        module_id=_MODULE_ID,
                        findings=(),
                        passed_detail=passed,
                    )
                )
            else:
                checks.append(
                    _artifact_scan_incomplete(
                        self._catalog,
                        rule_id,
                        artifact_scan.inventory,
                    )
                )

        # SEC-001: private key material.
        add_or_skip(
            "SEC-001",
            _hits_to_findings(self._catalog, hits, "SEC-001", context.redactor),
            "No private-key blocks were found in the scanned files.",
        )

        # SEC-002: credential or environment file.
        add_or_skip(
            "SEC-002",
            _credential_findings(self._catalog, credential_files, context.redactor),
            "No credential or environment files were found.",
        )

        # SEC-003: provider token or credential-shaped assignment.
        add_or_skip(
            "SEC-003",
            _hits_to_findings(self._catalog, hits, "SEC-003", context.redactor),
            "No API-key or access-token patterns were found.",
        )

        # SEC-004: development database in the release.
        if context.artifact_root is None:
            checks.append(_input_not_provided(self._catalog, "SEC-004"))
        else:
            add_artifact(
                "SEC-004",
                _artifact_file_findings(
                    self._catalog,
                    artifact_scan.inventory,
                    rule_id="SEC-004",
                    suffixes=_DATABASE_SUFFIXES,
                    kind="DEVELOPMENT_DATABASE",
                    description="A development or test database is present in the release.",
                    severity=Severity.HIGH,
                    confidence=Confidence.HIGH,
                ),
                "No development database files were found in the release.",
            )

        # SEC-005: debug log or crash dump in the release.
        if context.artifact_root is None:
            checks.append(_input_not_provided(self._catalog, "SEC-005"))
        else:
            add_artifact(
                "SEC-005",
                _artifact_file_findings(
                    self._catalog,
                    artifact_scan.inventory,
                    rule_id="SEC-005",
                    suffixes=_DEBUG_SUFFIXES,
                    kind="DEBUG_ARTIFACT",
                    description="A debug log or crash dump is present in the release.",
                    severity=Severity.MEDIUM,
                    confidence=Confidence.HIGH,
                    name_prefixes=_DEBUG_NAME_PREFIXES,
                ),
                "No debug logs or crash dumps were found in the release.",
            )

        _add_signature_checks(
            self,
            context,
            checks,
            findings,
            errors,
            notes,
            inventory=artifact_scan.inventory,
            inventory_complete=artifact_scan.complete,
        )

        # SEC-011: SmartScreen guidance only.
        checks.append(
            make_check(
                self._catalog,
                "SEC-011",
                module_id=_MODULE_ID,
                status=CheckStatus.NOT_APPLICABLE,
                detail=(
                    "SmartScreen reputation depends on Microsoft telemetry and is not "
                    "determined by a local static audit. This is guidance only; it does "
                    "not report trust or distrust."
                ),
            )
        )

        # A fatal artifact root error is an engine error for this module too. The
        # artifact module reports the same message for the shared root; the engine
        # collapses identical (code, message) records so the report has one SYS-003.
        inventory = artifact_scan.inventory
        if inventory is not None and inventory.error is not None:
            errors.append(
                ModuleError(
                    code="SYS-003",
                    message=inventory.error,
                    module_id=_MODULE_ID,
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


class _ProjectScan:
    def __init__(
        self,
        *,
        hits: tuple[SecretHit, ...],
        credential_files: tuple[tuple[str, str], ...],
        complete: bool,
        notes: tuple[str, ...],
    ) -> None:
        self.hits = hits
        self.credential_files = credential_files
        self.complete = complete
        self.notes = notes


class _ArtifactScan:
    def __init__(
        self,
        *,
        hits: tuple[SecretHit, ...],
        credential_files: tuple[tuple[str, str], ...],
        complete: bool,
        notes: tuple[str, ...],
        inventory: ArtifactInventory | None,
    ) -> None:
        self.hits = hits
        self.credential_files = credential_files
        self.complete = complete
        self.notes = notes
        self.inventory = inventory


def _scan_project(context: DiagnosticContext) -> _ProjectScan:
    scan = scan_files(
        context.project_root,
        max_files=context.limits.max_files,
        max_depth=context.limits.max_depth,
        excluded_dirs=DEFAULT_EXCLUDED_DIRS,
    )
    hits: list[SecretHit] = []
    credentials: list[tuple[str, str]] = []
    notes = set(scan.warnings)
    for path in scan.files:
        relative = _relative(path, context.project_root)
        kind = secret_file_kind(path.name)
        if kind is not None:
            credentials.append((relative, kind))
        if not is_scannable_text(path.name):
            continue
        try:
            text = read_text_bounded(
                path,
                max_bytes=context.limits.max_file_size_bytes,
                label="project file",
            )
        except OSError:
            notes.add(f"secret scan skipped unreadable or oversized file {relative}")
            continue
        hits.extend(scan_text(text, path=relative))
    return _ProjectScan(
        hits=tuple(hits),
        credential_files=tuple(sorted(set(credentials))),
        complete=scan.complete,
        notes=tuple(sorted(notes)),
    )


def _scan_incomplete_detail(project_scan: _ProjectScan, artifact_scan: _ArtifactScan) -> str:
    """Explain why a clean secret-scan result cannot be claimed.

    A fatal artifact error is reported as such instead of being described as a
    configured bound, and a partial inventory keeps its specific reason.
    """
    if not project_scan.complete:
        return (
            "The project secret scan did not complete within the configured bounds, "
            "so a clean result cannot be claimed."
        )
    inventory = artifact_scan.inventory
    if inventory is not None and inventory.error is not None:
        return (
            f"The release artifact could not be inspected ({inventory.error}); "
            "a clean result cannot be claimed."
        )
    reason = inventory.incomplete_reason if inventory is not None else None
    if reason:
        return (
            f"The release artifact inventory is incomplete ({reason}); "
            "a clean result cannot be claimed."
        )
    return "The release artifact inventory is incomplete; a clean result cannot be claimed."


def _scan_artifact(context: DiagnosticContext) -> _ArtifactScan:
    if context.artifact_root is None:
        return _ArtifactScan(
            hits=(),
            credential_files=(),
            complete=True,
            notes=(),
            inventory=None,
        )
    inventory = scan_artifact(
        context.artifact_root,
        max_files=context.limits.max_files,
        max_depth=context.limits.max_depth,
        max_total_bytes=context.limits.max_total_bytes,
    )
    if inventory.error is not None:
        return _ArtifactScan(
            hits=(),
            credential_files=(),
            complete=False,
            notes=(inventory.error,),
            inventory=inventory,
        )
    hits: list[SecretHit] = []
    credentials: list[tuple[str, str]] = []
    notes = set(inventory.warnings)
    for item in inventory.files:
        kind = secret_file_kind(item.name)
        if kind is not None:
            credentials.append((item.path, kind))
        if not is_scannable_text(item.name):
            continue
        path = inventory.root / item.path
        try:
            text = read_text_bounded(
                path,
                max_bytes=context.limits.max_file_size_bytes,
                label="artifact file",
            )
        except OSError:
            notes.add(f"secret scan skipped unreadable or oversized file {item.path}")
            continue
        hits.extend(scan_text(text, path=item.path))
    return _ArtifactScan(
        hits=tuple(hits),
        credential_files=tuple(sorted(set(credentials))),
        complete=inventory.complete,
        notes=tuple(sorted(notes)),
        inventory=inventory,
    )


def _hits_to_findings(
    catalog: RuleCatalog,
    hits: tuple[SecretHit, ...],
    rule_id: str,
    redactor: object,
) -> list[Finding]:
    selected = [hit for hit in hits if hit.rule_id == rule_id]
    values: list[Finding] = []
    for hit in selected[:_MAX_PER_RULE]:
        summary = (
            f"{hit.path} line {hit.line}: "
            f"{redacted_length_summary(hit.pattern.lower(), hit.length)}"
        )
        values.append(
            make_finding(
                catalog,
                rule_id,
                module_id=_MODULE_ID,
                status=FindingStatus.FAILED,
                severity=Severity(hit.severity),
                confidence=Confidence(hit.confidence),
                evidence=(
                    Evidence(
                        kind="SECRET_PATTERN",
                        summary=_redact(redactor, summary),
                        redacted=True,
                    ),
                ),
                file=hit.path,
                location=Location(line=hit.line),
                description=(
                    f"A {hit.pattern.lower().replace('_', ' ')} was found in {hit.path!r}."
                ),
            )
        )
    return values


def _credential_findings(
    catalog: RuleCatalog,
    files: tuple[tuple[str, str], ...],
    redactor: object,
) -> list[Finding]:
    values: list[Finding] = []
    for path, kind in files[:_MAX_PER_RULE]:
        values.append(
            make_finding(
                catalog,
                "SEC-002",
                module_id=_MODULE_ID,
                status=FindingStatus.FAILED,
                severity=Severity.CRITICAL,
                confidence=Confidence.HIGH,
                evidence=(
                    Evidence(
                        kind="CREDENTIAL_FILE",
                        summary=_redact(redactor, f"{path} is a {kind}."),
                        redacted=True,
                    ),
                ),
                file=path,
                description=f"Credential-bearing file {path!r} is present ({kind}).",
            )
        )
    return values


def _artifact_file_findings(
    catalog: RuleCatalog,
    inventory: ArtifactInventory | None,
    *,
    rule_id: str,
    suffixes: frozenset[str],
    kind: str,
    description: str,
    severity: Severity,
    confidence: Confidence,
    name_prefixes: tuple[str, ...] = (),
) -> list[Finding]:
    if inventory is None:
        return []
    values: list[Finding] = []
    for item in inventory.files:
        lowered = item.name.lower()
        if item.suffix not in suffixes and not lowered.startswith(name_prefixes):
            continue
        values.append(
            make_finding(
                catalog,
                rule_id,
                module_id=_MODULE_ID,
                status=FindingStatus.FAILED,
                severity=severity,
                confidence=confidence,
                evidence=(
                    Evidence(
                        kind=kind,
                        summary=f"{item.path} is a {kind.lower().replace('_', ' ')}.",
                    ),
                ),
                file=item.path,
                description=description,
            )
        )
        if len(values) >= _MAX_PER_RULE:
            break
    return values


def _add_signature_checks(
    module: SecurityModule,
    context: DiagnosticContext,
    checks: list[CheckResult],
    findings: list[Finding],
    errors: list[ModuleError],
    notes: set[str],
    *,
    inventory: ArtifactInventory | None,
    inventory_complete: bool,
) -> None:
    catalog = module._catalog
    if context.artifact_root is None:
        for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(_input_not_provided(catalog, rule_id))
        return

    if context.target.os is not HostOS.WINDOWS:
        for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.NOT_APPLICABLE,
                    detail="Authenticode checks are Windows-first in V1.",
                )
            )
        return

    if inventory is None:
        for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(_artifact_scan_incomplete(catalog, rule_id))
        return

    specs = tuple(
        inspect_spec(path, root=context.project_root)
        for path in find_spec_files(context.project_root)
    )
    expected = expected_executable_name(context.profile, specs)
    # On a partial inventory, only a positively identified main executable is used.
    # The "only visible executable" fallback is too weak when an entry was skipped.
    main = select_main_executable(
        inventory,
        expected,
        context.target.os,
        strict=not inventory_complete,
    )
    if main is None:
        for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            if inventory_complete:
                checks.append(
                    make_check(
                        catalog,
                        rule_id,
                        module_id=_MODULE_ID,
                        status=CheckStatus.SKIPPED,
                        skip_reason=SkipReason.PROFILE_AMBIGUOUS,
                        detail="No unambiguous main Windows executable was found in the artifact.",
                    )
                )
            else:
                checks.append(_artifact_scan_incomplete(catalog, rule_id, inventory))
        return

    pe_info = parse_pe(inventory.root / main.path)
    if not pe_info.is_pe:
        for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.NOT_APPLICABLE,
                    detail="The main executable is not a Windows PE file.",
                )
            )
        return
    if pe_info.error is not None:
        message = f"PE signature table could not be parsed: {pe_info.error}"
        errors.append(ModuleError(code="SYS-003", message=message, module_id=_MODULE_ID))
        for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.ERROR,
                    detail=message,
                )
            )
        return

    has_signature = pe_info.has_signature
    if has_signature is False:
        findings.append(
            _signature_finding(
                catalog,
                "SEC-006",
                status=FindingStatus.FAILED,
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
                file=main.path,
                summary=(f"{main.path} has no embedded Authenticode certificate table."),
                description=(
                    "The main executable has no embedded Authenticode signature. Catalog "
                    "signing is not ruled out, but a distributed desktop application is "
                    "normally signed directly."
                ),
            )
        )
        checks.append(
            check_for_findings(
                catalog,
                "SEC-006",
                module_id=_MODULE_ID,
                findings=tuple(item for item in findings if item.rule_id == "SEC-006"),
                passed_detail="The executable has an embedded signature.",
            )
        )
        for rule_id in ("SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.NOT_APPLICABLE,
                    detail="There is no embedded signature to verify.",
                )
            )
        return

    verifier = module._verifier
    if verifier is None and context.host.capabilities.get("SIGNTOOL", False):
        verifier = SigntoolVerifier.from_host(
            context.host.os,
            host_arch=context.host.arch,
            excluded_roots=tuple(
                root for root in (context.project_root, context.artifact_root) if root is not None
            ),
        )
    if verifier is None:
        for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.SKIPPED,
                    skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
                    detail=(
                        "An embedded signature is present, but no publisher-verified "
                        "Authenticode verifier is available on this host. SignTool execution "
                        "requires both ADR-0027 trust increments."
                    ),
                )
            )
        return

    info = verifier.verify(inventory.root / main.path)
    notes.add(f"Authenticode verification result: {info.state}")
    _apply_signature_result(
        catalog,
        info,
        main.path,
        context,
        checks,
        findings,
        errors,
    )


def _apply_signature_result(
    catalog: RuleCatalog,
    info: SignatureInfo,
    path: str,
    context: DiagnosticContext,
    checks: list[CheckResult],
    findings: list[Finding],
    errors: list[ModuleError],
) -> None:
    if info.state == STATE_ERROR:
        message = info.detail or "signature verification failed"
        errors.append(ModuleError(code="SYS-003", message=message, module_id=_MODULE_ID))
        for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.ERROR,
                    detail=message,
                )
            )
        return

    if info.state == STATE_UNSIGNED:
        findings.append(
            _signature_finding(
                catalog,
                "SEC-006",
                status=FindingStatus.FAILED,
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
                file=path,
                summary=f"The verifier reported that {path} is not signed.",
                description="The main executable is not signed with Authenticode.",
            )
        )
        checks.append(
            check_for_findings(
                catalog,
                "SEC-006",
                module_id=_MODULE_ID,
                findings=tuple(item for item in findings if item.rule_id == "SEC-006"),
                passed_detail="The executable is signed.",
            )
        )
        for rule_id in ("SEC-007", "SEC-008", "SEC-009", "SEC-010"):
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.NOT_APPLICABLE,
                    detail="There is no signature to verify.",
                )
            )
        return

    # A signature blob exists and the verifier produced a result.
    checks.append(
        make_check(
            catalog,
            "SEC-006",
            module_id=_MODULE_ID,
            status=CheckStatus.PASSED,
            detail="The executable has an embedded Authenticode signature.",
        )
    )

    if info.state == STATE_INVALID:
        findings.append(
            _signature_finding(
                catalog,
                "SEC-007",
                status=FindingStatus.FAILED,
                severity=Severity.CRITICAL,
                confidence=Confidence.HIGH,
                file=path,
                summary=f"The verifier rejected the signature on {path}.",
                description=(
                    "The embedded Authenticode signature could not be validated. "
                    f"Verifier detail: {info.detail or 'not reported'}"
                ),
            )
        )
    elif info.state == STATE_EXPIRED:
        findings.append(
            _signature_finding(
                catalog,
                "SEC-008",
                status=FindingStatus.FAILED,
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
                file=path,
                summary=f"The signing certificate for {path} is outside its validity period.",
                description=(
                    "The signing certificate is expired or not yet valid. "
                    f"Verifier detail: {info.detail or 'not reported'}"
                ),
            )
        )

    if info.state in {STATE_VALID, STATE_INVALID, STATE_EXPIRED}:
        checks.append(
            check_for_findings(
                catalog,
                "SEC-007",
                module_id=_MODULE_ID,
                findings=tuple(item for item in findings if item.rule_id == "SEC-007"),
                passed_detail="The signature was accepted by the verifier.",
            )
        )
        checks.append(
            check_for_findings(
                catalog,
                "SEC-008",
                module_id=_MODULE_ID,
                findings=tuple(item for item in findings if item.rule_id == "SEC-008"),
                passed_detail="The signing certificate is within its validity period.",
            )
        )
    else:
        for rule_id in ("SEC-007", "SEC-008"):
            checks.append(
                make_check(
                    catalog,
                    rule_id,
                    module_id=_MODULE_ID,
                    status=CheckStatus.SKIPPED,
                    skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
                    detail="The signature state could not be determined.",
                )
            )

    # SEC-009: timestamp.
    if info.timestamped is False:
        findings.append(
            _signature_finding(
                catalog,
                "SEC-009",
                status=FindingStatus.WARNING,
                severity=Severity.MEDIUM,
                confidence=Confidence.HIGH,
                file=path,
                summary=f"The signature on {path} has no timestamp.",
                description=(
                    "The signature is not timestamped, so it will stop validating when the "
                    "signing certificate expires."
                ),
            )
        )
        checks.append(
            check_for_findings(
                catalog,
                "SEC-009",
                module_id=_MODULE_ID,
                findings=tuple(item for item in findings if item.rule_id == "SEC-009"),
                passed_detail="The signature is timestamped.",
            )
        )
    elif info.timestamped is True:
        checks.append(
            make_check(
                catalog,
                "SEC-009",
                module_id=_MODULE_ID,
                status=CheckStatus.PASSED,
                detail="The signature is timestamped.",
            )
        )
    else:
        checks.append(
            make_check(
                catalog,
                "SEC-009",
                module_id=_MODULE_ID,
                status=CheckStatus.SKIPPED,
                skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
                detail="Timestamp status was not reported by the verifier.",
            )
        )

    # SEC-010: signer identity versus declared publisher.
    declared = _declared_publisher(context.project_root)
    if declared is None:
        checks.append(
            make_check(
                catalog,
                "SEC-010",
                module_id=_MODULE_ID,
                status=CheckStatus.SKIPPED,
                skip_reason=SkipReason.INPUT_NOT_PROVIDED,
                detail="No declared publisher was found in project metadata.",
            )
        )
    elif info.signer is None:
        checks.append(
            make_check(
                catalog,
                "SEC-010",
                module_id=_MODULE_ID,
                status=CheckStatus.SKIPPED,
                skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
                detail="The verifier did not report a signer name.",
            )
        )
    elif _normalize_identity(declared) != _normalize_identity(info.signer):
        findings.append(
            _signature_finding(
                catalog,
                "SEC-010",
                status=FindingStatus.WARNING,
                severity=Severity.MEDIUM,
                confidence=Confidence.MEDIUM,
                file=path,
                summary=(
                    f"The signer {info.signer!r} does not match the declared publisher "
                    f"{declared!r}."
                ),
                description=(
                    "The Authenticode signer identity differs from the publisher declared "
                    "in project metadata."
                ),
            )
        )
        checks.append(
            check_for_findings(
                catalog,
                "SEC-010",
                module_id=_MODULE_ID,
                findings=tuple(item for item in findings if item.rule_id == "SEC-010"),
                passed_detail="The signer matches the declared publisher.",
            )
        )
    else:
        checks.append(
            make_check(
                catalog,
                "SEC-010",
                module_id=_MODULE_ID,
                status=CheckStatus.PASSED,
                detail="The signer matches the declared publisher.",
            )
        )


def _signature_finding(
    catalog: RuleCatalog,
    rule_id: str,
    *,
    status: FindingStatus,
    severity: Severity,
    confidence: Confidence,
    file: str,
    summary: str,
    description: str,
) -> Finding:
    return make_finding(
        catalog,
        rule_id,
        module_id=_MODULE_ID,
        status=status,
        severity=severity,
        confidence=confidence,
        evidence=(Evidence(kind="AUTHENTICODE", summary=summary),),
        file=file,
        description=description,
    )


def _declared_publisher(root: Path) -> str | None:
    path = root / "pyproject.toml"
    if path.is_symlink() or not path.is_file():
        return None
    try:
        data = tomllib.loads(read_text_bounded(path, label="pyproject.toml"))
    except (OSError, tomllib.TOMLDecodeError):
        return None
    project = data.get("project")
    if isinstance(project, dict):
        value = _first_author(project.get("authors"))
        if value is not None:
            return value
    poetry = data.get("tool")
    if isinstance(poetry, dict):
        tool_poetry = poetry.get("poetry")
        if isinstance(tool_poetry, dict):
            return _first_author(tool_poetry.get("authors"))
    return None


def _first_author(value: object) -> str | None:
    if not isinstance(value, list):
        return None
    for author in value:
        if isinstance(author, dict):
            name = author.get("name")
            if isinstance(name, str) and name.strip():
                return name.strip()
        elif isinstance(author, str) and author.strip():
            return author.split("<", 1)[0].strip() or None
    return None


def _normalize_identity(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


def _redact(redactor: object, text: str) -> str:
    method = getattr(redactor, "redact", None)
    if callable(method):
        return str(method(text))
    return text


def _relative(path: Path, root: Path) -> str:
    return relative_posix_path(path, root)


def _input_not_provided(catalog: RuleCatalog, rule_id: str) -> CheckResult:
    return make_check(
        catalog,
        rule_id,
        module_id=_MODULE_ID,
        status=CheckStatus.SKIPPED,
        skip_reason=SkipReason.INPUT_NOT_PROVIDED,
        detail="No release artifact was provided.",
    )


def _artifact_scan_incomplete(
    catalog: RuleCatalog,
    rule_id: str,
    inventory: ArtifactInventory | None = None,
) -> CheckResult:
    """Return the coverage-aware result for an incomplete artifact inventory.

    A fatal inventory error is an ``ERROR`` because nothing could be inspected:
    the artifact module owns the single ``SYS-003`` record for the shared root
    failure, so the security module does not add a duplicate. A bounded partial
    inventory stays ``SKIPPED``/``CAPABILITY_UNAVAILABLE`` with the actual reason
    (skipped entries or scan errors), never a generic bound description.
    """
    if inventory is not None and inventory.error is not None:
        return make_check(
            catalog,
            rule_id,
            module_id=_MODULE_ID,
            status=CheckStatus.ERROR,
            detail=(
                f"The release artifact could not be inspected ({inventory.error}); "
                "no conclusion can be drawn."
            ),
        )
    reason = inventory.incomplete_reason if inventory is not None else None
    if reason:
        detail = (
            f"The release artifact inventory is incomplete ({reason}); a clean "
            "result or absence cannot be proven."
        )
    else:
        detail = (
            "The release artifact inventory is incomplete; a clean result or absence "
            "cannot be proven."
        )
    return make_check(
        catalog,
        rule_id,
        module_id=_MODULE_ID,
        status=CheckStatus.SKIPPED,
        skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
        detail=detail,
    )
