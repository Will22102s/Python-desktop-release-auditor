# ADR-0001 — Python Version Baseline

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md), [PHASE_ROADMAP.md](../PHASE_ROADMAP.md)

## Context

The tool must run on Windows, Linux, and macOS, parse TOML, inspect Python source, and remain installable for developers using current Python versions.

Candidate baselines:

- **3.10** — broad reach, but no standard-library `tomllib`.
- **3.11** — `tomllib` added; modern typing; widely available.
- **3.12/3.13** — newer features, smaller install base.
- **3.14** — too new for a conservative developer tool and for broad packaging-tool compatibility.

`tomllib` was added in Python 3.11: <https://docs.python.org/3/library/tomllib.html>.

## Decision

Support **Python 3.11 or newer** (`requires-python = ">=3.11"`).

- CI tests 3.11, 3.12, and 3.13.
- The code must not use syntax or stdlib APIs introduced after 3.11 without a compatibility fallback.
- Python 3.14 support is evaluated after Phase 1, not assumed.
- The tool's own runtime does not need to match the target project's Python version; it parses metadata and source statically.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Python 3.10 | Requires a third-party TOML dependency (`tomli`) or custom parser; adds supply-chain surface for no user benefit |
| Python 3.12 | Excludes developers on 3.11, a still-supported version |
| Python 3.13/3.14 | Narrows the audience and risks incompatibility with packaging tools used in tests |
| Support 3.9+ | Unnecessary compatibility burden; 3.9 is past end-of-life for security support |

## Consequences

**Positive**
- Zero-dependency TOML parsing via `tomllib`.
- Modern typing (`X | None`, `Self`, `tomllib`).
- Broad compatibility with current Python desktop projects.

**Negative**
- Users on 3.10 or older cannot run the tool.
- Some very old enterprise environments are excluded.
- The minimum version must be revisited when 3.11 reaches end-of-life (October 2027).

## Compliance

- `pyproject.toml` sets `requires-python = ">=3.11"`.
- CI matrix starts at 3.11.
- No `tomli` fallback is added unless this ADR is superseded.
