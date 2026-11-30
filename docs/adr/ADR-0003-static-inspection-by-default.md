# ADR-0003 — Static Inspection by Default

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect, Security
- **Related:** [SECURITY_MODEL.md](../SECURITY_MODEL.md), [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md)

## Context

Python projects and their packaging configuration are executable code:

- PyInstaller `.spec` files are executable Python and are executed to build the app: <https://pyinstaller.org/en/stable/spec-files.html>.
- Build backends and `setup.py` can execute arbitrary code.
- Qt deployment tooling may install packages and invoke a compiler: <https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-deploy.html>.
- Installers and packaged executables are untrusted binaries.

Importing or executing a target project to inspect it would give the project control of the developer's machine and CI environment.

## Decision

The static audit **never**:

- imports target modules;
- executes `.spec` files, build backends, `setup.py`, or installer scripts;
- installs dependencies;
- launches packaged executables;
- evaluates arbitrary expressions from project configuration.

It uses:

- `ast.parse` for Python source and `.spec` files;
- `tomllib` for TOML;
- `configparser` for INI-like files;
- bounded custom parsers for PE, Inno Setup, and requirements files;
- read-only archive listing with no extraction.

Runtime smoke testing, if implemented, is a separate explicitly approved command (ADR-0009).

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Execute `.spec` in a subprocess | Still arbitrary code execution; no portable sandbox; violates user trust |
| Import the app to discover dependencies | Executes module-level code and may have side effects |
| Run the build in a container | Requires Docker/VM, platform-specific, heavy, not local-first |
| Static parse plus "safe" import allowlist | No reliable way to prove a module is safe |
| Use PyInstaller's own analysis API | Imports PyInstaller and runs its hooks; still executes target-adjacent code |

## Consequences

**Positive**
- Predictable, auditable security posture.
- Works on any host without installing project dependencies.
- No risk of launching a malicious build or app during an audit.

**Negative**
- Cannot discover dependencies created purely at runtime.
- Cannot evaluate arbitrary spec logic (loops, computed paths).
- Some custom hooks and dynamic imports remain heuristic.
- Users may need to supply explicit inputs (artifact, entry point, framework) when static detection is ambiguous.

## Compliance

- `exec`, `eval`, `compile`, `pickle.load`, and target `import` are forbidden in static modules.
- Spec files are parsed with `ast` and never passed to `runpy`/`exec`.
- Security tests assert sentinel files are not created.
- Any future exception requires a superseding ADR and security review.
