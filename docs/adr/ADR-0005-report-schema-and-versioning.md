# ADR-0005 — Report Schema and Versioning

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect
- **Related:** [REPORT_SCHEMA.md](../REPORT_SCHEMA.md), [`schemas/report.schema.json`](../../schemas/report.schema.json)

## Context

The report is consumed by humans (Markdown/HTML) and machines (CI, dashboards, future integrations). The original proposal showed a loose finding example but no contract.

Requirements:
- distinguish coverage from findings;
- expose readiness and CI policy independently;
- support schema evolution without breaking consumers;
- keep HTML from becoming the only source of truth;
- avoid leaking absolute paths or secrets.

## Decision

Define a single JSON report contract, versioned as `MAJOR.MINOR`, validated by JSON Schema Draft 2020-12.

### Key choices
- JSON is authoritative; Markdown/HTML are renderings.
- `checks[]` records coverage; `findings[]` records problems.
- `completeness` and `readiness` are first-class objects.
- `policy` and `ci` are separate from readiness.
- Paths are relative; secrets are redacted.
- Deterministic ordering and stable finding IDs.
- Consumers must ignore unknown fields.
- MAJOR bumps for breaking changes; MINOR for additive fields.
- The schema file is checked in and validated in CI; the example report is a test fixture.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| HTML as primary output | Not machine-readable; fragile to parse |
| Free-form JSON without schema | Drift, incompatible consumers, no validation |
| YAML report | Less universal for CI tooling; unnecessary |
| One schema per output format | Divergence between formats |
| Embed schema version only in tool version | Couples contract to release cadence |
| Protobuf/Avro | Overkill; poor human readability; no need for binary contracts |

## Consequences

**Positive**
- CI can evaluate `policy.result` and `completeness` without prose parsing.
- Schema tests catch accidental field drift.
- Additive evolution is safe.
- Historical reports remain interpretable.

**Negative**
- More upfront design than an ad-hoc JSON blob.
- MAJOR changes require migration notes and retained schema versions.
- The report is larger than a minimal findings list.

## Compliance

- Every generated report validates against `schemas/report.schema.json`.
- `schema_version` is independent of `tool.version`.
- Removing or renaming a required field requires a MAJOR bump.
- `docs/examples/report.example.json` is validated in tests.
