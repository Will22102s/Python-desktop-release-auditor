# Limitations

- **Status:** Phase 8 implemented
- **Related:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md#8-product-limitations-must-be-stated-in-reports), [SECURITY_MODEL.md](SECURITY_MODEL.md#10-known-security-limitations), [TROUBLESHOOTING.md](TROUBLESHOOTING.md)

The tool is deliberately static and evidence-based. It does not prove that an application
will run on a user's machine, and it does not replace runtime testing or a clean-machine
test. This page lists the limits that must be stated in reports and marketing.

## What the audit cannot prove

1. **Runtime behavior.** The audit never launches the application, an installer, a
   PyInstaller `.spec`, a build backend, or project code. A clean static report does not
   prove the app starts, renders, or exits correctly.
2. **Clean-machine compatibility.** A successful audit on one machine is not a test on a
   fresh Windows install. Use a disposable VM or a separate machine for that.
3. **SmartScreen reputation.** Reputation depends on Microsoft telemetry and cannot be
   computed locally. `SEC-011` is guidance only; it never reports trust or distrust.
4. **Malware safety.** The tool is not an antivirus or sandbox. It does not determine
   whether an artifact is malicious.
5. **Signature validity without a verifier.** An embedded certificate table can be detected
   statically, but chain and timestamp validation require SignTool/WinVerifyTrust on
   Windows. A present signature without a verifier is `SKIPPED`, not a pass. Catalog-signed
   files are not detected as signed by the embedded-table check.
6. **Cross-platform runtime behavior.** Inspecting a Windows artifact on Linux does not
   prove it runs on Windows. Windows-only checks are `SKIPPED` on other hosts.

## Detection limits

- **Dynamic dependencies.** `dynamic = ["dependencies"]`, non-literal `setup.py` lists, and
  `-r` includes are reported, not resolved.
- **Import-name overrides.** The dependency module uses a maintained allowlist. An unusual
  package may need an entry; an unknown mapping can produce a candidate finding.
- **Heuristics are candidates.** Dynamic imports (`DEP-003`/`DEP-004`), credential-shaped
  assignments (`SEC-003`), and dynamic resource paths (`RES-007`) are evidence, not proof.
  Do not present them as confirmed defects.
- **Secret detection is probabilistic.** Redaction prevents the tool from leaking a secret
  it detected, but a missed secret is possible.
- **Framework and packager ambiguity.** A monorepo or multi-target project may legitimately
  contain more than one framework or manager. The tool reports ambiguity instead of
  guessing.
- **Custom build backends and hooks.** Arbitrary backend code and custom PyInstaller hooks
  are not executed or deeply understood. Coverage can be incomplete.
- **Build-time resources.** Files generated during the build may not exist in the source
  tree; unresolved spec expressions lower confidence.
- **Extensionless resources.** They are recognized only through a recognized loader API and
  a path separator.

## Framework and artifact limits

- **Qt/Tk layouts vary.** Plugin and theme layouts differ across packager versions. Checks
  are evidence-based and may lower confidence or skip when the layout is ambiguous.
- **Artifact checks are Windows-first.** macOS/Linux deep artifact checks are out of V1
  scope.
- **`ART-007` requires a Windows host.** A Linux host cannot grant
  `READY_FOR_MANUAL_VALIDATION` for a Windows artifact when this check is required.
- **Flet is partial.** `flet build` is detection-only; `flet pack` diagnostics cover
  declared assets and extension packages, not Flutter internals.
- **Nuitka and pyside6-deploy are detection-only.** Deep diagnostics are not implemented.
- **Development directories are not traversed.** Artifact inventory records them and marks
  the manifest incomplete rather than reading their contents.

## Installer limits

- **Inno Setup only.** NSIS, WiX, and MSI are detection-only.
- **Static text comparison.** Inno Setup constants such as `{app}` are compared as text, not
  evaluated. Installer heuristics (`INST-002`, `INST-003`, `INST-004`) are evidence-based
  warnings, not proof of data loss.
- **No compilation or execution.** The tool does not build or run an installer.

## Reporting and CI limits

- **Output is opt-in.** A plain audit is read-only; `--output`, `--format`, or `--ci` is
  required to write files.
- **No overwrite without `--force`.** Existing report files are not replaced silently.
- **`--ci` writes JSON only.** HTML requires a separate non-CI invocation.
- **`--allow-incomplete` does not fix coverage.** It can pass the policy but cannot change
  readiness or completeness.
- **Readiness is not a guarantee.** `READY_FOR_MANUAL_VALIDATION` means the static checks
  that could run found no blocker; it still requires manual validation.
- **Reports are not signed.** Treat a report as tool output, not a trusted attestation.
- **No network, telemetry, or cloud upload.** The tool is local by design.

## Platform and environment limits

- **Python 3.11+.** Older interpreters are not supported.
- **Windows-first target.** V1 defines and tests Windows x64 as the primary target.
- **Host capability gaps.** A missing capability produces `SKIPPED`, never `PASSED`.
- **Locale-dependent tool output.** Signtool output is localized; unrecognized output
  becomes `UNVERIFIED` rather than a fabricated pass.
- **TOCTOU and parser bugs.** A file can change between check and read; parsers are
  bounded but not formally verified.
- **Memory limits.** Large ASTs and TOML documents can consume significant memory; limits
  reduce but do not eliminate the risk.

## Version and packaging limits

- **Agensi layout is an assumption.** The bundle layout (`SKILL.md` + `src/` +
  `scripts/`) is documented in [ADR-0019](adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md)
  and must be confirmed by a real marketplace upload.
- **No runtime smoke test in V1.** Phase 7 is deferred to V1.1 by
  [ADR-0009](adr/ADR-0009-runtime-test-separation.md).
- **No PyPI publication in this phase.** Release artifacts are built and verified locally
  or in the release workflow.

## Related

- [PRODUCT_SPEC.md](PRODUCT_SPEC.md) — product scope and support matrix.
- [SECURITY_MODEL.md](SECURITY_MODEL.md) — security boundaries and known limitations.
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — common failures and false positives.
