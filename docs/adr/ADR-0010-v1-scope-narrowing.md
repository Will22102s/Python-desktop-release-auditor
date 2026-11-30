# ADR-0010 — V1 Scope Narrowing

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect, Product
- **Related:** [PRODUCT_SPEC.md](../PRODUCT_SPEC.md#5-supported-technologies), [PHASE_ROADMAP.md](../PHASE_ROADMAP.md)

## Context

The original proposal lists Tkinter, PySide6, PyQt6, and Flet, with PyInstaller as the primary packager, Flet packaging partial, Nuitka detection-only, and Inno Setup as the installer target.

Supporting all of these deeply in V1 risks:
- shipping shallow checks that produce false confidence;
- missing the release date;
- spreading tests too thin;
- overclaiming "full support".

The independent-review section explicitly asks whether the scope is too ambitious and whether PyInstaller should be the only fully supported packager.

## Decision

### Frameworks
- **Tkinter, PySide6, PyQt6:** full coverage of the **defined** V1 rule set (not universal compatibility).
- **Flet:** **partial**, limited to packaging-method detection, declared assets, dependency presence, and known `flet pack` limitations. No `flet build` internals.
- No other frameworks in V1.

### Packaging
- **PyInstaller:** the only fully supported packager.
- **Flet packaging (`flet pack`):** partial, because it is PyInstaller-based.
- **Nuitka, pyside6-deploy, other packagers:** detection only, with explicit unsupported status (`SYS-005`) and readiness ≤ `REVIEW_REQUIRED`.
- **Inno Setup:** deep static inspection.
- **NSIS/MSI:** detection only in V1.

### Platform
- Windows x64 is the primary target.
- Host support: Windows, Linux, macOS.
- Windows-only checks skip honestly on other hosts.
- macOS/Linux target deep inspection is V3.

### Runtime
- Deferred to V1.1 (ADR-0009).

### Reports
- JSON + Markdown in V1; HTML in Phase 6 (still V1, but after core checks).
- No hosted service, telemetry, or cloud dependency.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Deep support for all four frameworks | Too much domain surface; Flet's `flet build` is a different toolchain |
| PySide6 only | Misses large Tkinter and PyQt audiences; Qt rules are shared |
| All packagers | Each packager has different semantics; shallow support creates false confidence |
| Runtime test in V1 | Security and platform complexity; see ADR-0009 |
| HTML first | JSON/Markdown deliver CI and human value sooner |

## Consequences

**Positive**
- The team can ship accurate PyInstaller/Tkinter/Qt diagnostics first.
- "Full support" has a precise, testable meaning.
- Unsupported cases are explicit, not silently passed.
- Flet users still get detection and known limitations.

**Negative**
- Flet and Nuitka users get limited value in V1.
- Users may expect `pyside6-deploy` support; it is detection-only.
- Windows-target CI on Linux may need policy adjustments.

## Follow-up
- Revisit Flet depth after V1 based on demand.
- Add Nuitka/pyside6-deploy deep support in V2.
- Add macOS/Linux targets in V3.
