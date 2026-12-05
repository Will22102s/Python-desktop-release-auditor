# ADR-0022 — Product rebranding and stable technical identifiers

- **Status:** Accepted
- **Date:** 2026-12-05
- **Related:** [README.md](../../README.md), [SKILL.md](../../SKILL.md),
  [PRODUCT_SPEC.md](../PRODUCT_SPEC.md), [ARCHITECTURE.md](../ARCHITECTURE.md),
  [RELEASING.md](../RELEASING.md), [ADR-0019](ADR-0019-agensi-skill-packaging-and-cli-orchestration.md),
  [ADR-0020](ADR-0020-distribution-packaging-and-release-supply-chain.md)

## Context

The product shipped through V1 as **Python Desktop Release Doctor**. The owner selected a
new public identity:

- Product name: **Python Desktop Release Auditor**
- Short name: **Release Auditor**
- Tagline: *Audit your Python desktop application before it reaches your users.*
- Description: *Static release-readiness auditing for Python desktop applications.*
- Positioning: **Security. Dependencies. Packaging. Release readiness.**

The rebranding is a public-identity change. It does not change the diagnostic engine,
rule catalog, report model, or runtime behavior. Several technical identifiers are already
embedded in installations, scripts, CI pipelines, configuration files, report consumers,
and documented contracts. Renaming them would be a compatibility break that is not
justified by a display-name change, especially while the application version remains
`1.0.0`.

Licensing is a separate owner decision. The copyright holder was not verified in the
repository, and the owner elected to configure the license separately. This ADR therefore
does not relicense the project or change its licensing metadata.

## Decision

1. The public identity is **Python Desktop Release Auditor**, short name **Release
   Auditor**, with the tagline, description, and positioning above.
2. Active public documentation, the README, the `SKILL.md` frontmatter and heading, CLI
   banners, report headings and footers, schema titles, and the curated Agensi bundle
   directory use the new identity.
3. The following technical identifiers remain **unchanged** for compatibility:
   - Python distribution: `python-desktop-release-doctor`
   - CLI command: `doctor`
   - Python import package: `release_doctor`
   - Configuration file: `release-doctor.toml`
   - Output directory: `release-doctor-output/`
   - Report filenames: `release-doctor-report.json`, `release-doctor-report.html`,
     `release-checklist.md`, `artifact-manifest.json`
   - Rule identifiers and the rule catalog version
   - Report schema version `1.0`, schema `$id`, and the `tool.name` constant
     `python-desktop-release-doctor`
   - Existing CI workflows and exit-code behavior
   - Application version `1.0.0`
4. The Agensi bundle directory is renamed to `python-desktop-release-auditor/`. This is a
   bundle path, not an installed distribution or import package, so it does not affect
   installation compatibility. The bundle contents and curation rules are unchanged.
5. Historical ADRs, phase completion records, prompt archives, and the Phase 8 security
   review keep the previous name where it is historically accurate. They are evidence
   records, not active branding surfaces.
6. The GitHub repository is now `Will22102s/Python-desktop-release-auditor`, replacing
   `Will22102s/Python-desktop-application-doctor`. This changes only the remote location;
   the local checkout, distribution name, import package, and CLI are unaffected. The
   previous slug is retained in historical records where it is accurate.
7. The Python distribution name remains unchanged for V1. A future major release may
   introduce a new distribution name only with an explicit migration plan, install
   instructions, and a superseding ADR.
8. Licensing is not changed by this ADR. `pyproject.toml` remains `Proprietary`, no root
   `LICENSE` is added, and no license badge is introduced. The owner will configure the
   license and copyright holder separately.

## Consequences

- Users continue to install `python-desktop-release-doctor`, run `doctor`, import
  `release_doctor`, use `release-doctor.toml`, and read the existing report filenames and
  schema.
- Human-readable CLI and report output identifies the product as Python Desktop Release
  Auditor.
- The `SKILL.md` name and the curated bundle directory use the new identity.
- Documentation tests assert both the new public identity and the stable identifiers, so
  a future rename cannot silently break the compatibility contract.
- README and product documentation explain the distinction between the display name and
  the retained technical identifiers.
- The licensing statements in the repository remain accurate for the current tree and are
  intentionally outside this change.

## Alternatives considered

- **Rename the Python distribution and import package immediately.** Rejected: it breaks
  existing installation commands, entry points, imports, and downstream scripts for a
  branding-only change.
- **Rename the CLI command.** Rejected: `doctor` is documented, scripted, and embedded in
  CI; a display-name change does not justify a command migration.
- **Change the report schema `$id` or `tool.name`.** Rejected: these are machine contract
  identifiers, not display strings. Changing them would break schema consumers and
  require a schema-major migration.
- **Rewrite historical ADRs and phase records mechanically.** Rejected: it would falsify
  the historical record and obscure when the rename happened.
- **Combine the rebranding with the license migration.** Rejected: the copyright holder is
  unverified, licensing is an independent owner decision, and the two changes have
  different review and approval needs.

## Verification

- `tests/integration/test_branding.py` asserts the public identity in the README,
  `SKILL.md`, and package metadata, the absence of the previous product name from active
  public documentation, and the stability of the distribution, CLI, import package,
  configuration, report filenames, and schema `tool.name` constant.
- Request/report tests assert the new Markdown and HTML display titles.
- Packaging tests build the curated sdist, wheel, and Agensi bundle and verify the bundle
  directory and public documentation.
- The full test suite, Ruff, formatting, Mypy, security invariants, `twine check`, a clean
  wheel install, and the bundle launcher verification pass on Linux. Windows execution
  remains CI evidence.
