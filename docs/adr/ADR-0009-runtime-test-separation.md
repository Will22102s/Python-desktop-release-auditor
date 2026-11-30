# ADR-0009 — Runtime Test Separation

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect, Security
- **Related:** [SECURITY_MODEL.md](../SECURITY_MODEL.md#7-runtime-smoke-testing-v11-only), [PHASE_ROADMAP.md](../PHASE_ROADMAP.md#phase-7--runtime-smoke-testing-optional-v11)

## Context

A runtime smoke test can detect startup crashes that static analysis cannot. It also introduces the most dangerous operation in the product: executing an untrusted binary on the developer's machine or CI runner.

The original proposal positioned runtime testing as optional and later. The question is whether it belongs in V1 and whether it can share the audit command.

## Decision

- **V1 excludes runtime execution.** Phase 7 is deferred to **V1.1**.
- Runtime testing is a **separate command**: `doctor smoke-test`, never part of `doctor audit`.
- It requires explicit approval (`--approve-execution`), plus interactive confirmation outside CI.
- It launches only the explicitly supplied executable with a fixed argument list and no shell.
- It uses a temporary working directory, a sanitized environment, a startup timeout, bounded output capture, and process-tree termination.
- It reports exit code, timeout, and crash evidence.
- It explicitly states that a successful launch is **not** clean-machine validation and **not** a sandbox.
- It does not claim network, filesystem, or registry isolation.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Include runtime test in V1 audit | Violates static-by-default; expands security surface before the static engine is proven |
| Add `--run` to `doctor audit` | Blurs the security boundary; users could enable execution accidentally |
| Run the app in a subprocess and call it a sandbox | False security claim; subprocesses share the host |
| Require Docker/VM for runtime tests | Heavy, platform-specific, out of scope for a local CLI |
| Never implement runtime testing | Leaves a real class of failures undetected; keep as an explicit V1.1 option |

## Consequences

**Positive**
- V1 remains static and auditable.
- Users cannot execute a binary by running the normal audit.
- Runtime testing can be designed and reviewed independently.
- The report can clearly separate static readiness from runtime evidence.

**Negative**
- V1 cannot detect startup crashes.
- V1.1 requires a new security review and platform-specific process handling.
- A successful smoke test may still mislead users if the limitations are not prominent.

## Compliance

- `runtime/` is not imported by the static audit path.
- `doctor audit` has no execution flag.
- Phase 7 acceptance requires the security tests in [TEST_STRATEGY.md](../TEST_STRATEGY.md#6-security-tests).
- Any change to this decision requires a superseding ADR.
