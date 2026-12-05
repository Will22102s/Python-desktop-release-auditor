# Development Workflow

> The procedure every coding session follows. `AGENTS.md` holds the non-negotiables;
> this note holds the practical steps.

## 1. Orient

1. Read `AGENTS.md`.
2. Read `docs/agent-context.md` for the persistent brief.
3. Read `docs/SESSION_STATE.md` and `docs/SESSION_MEMORY.md` for the last handoff.
4. Open [[Home]] and read the relevant architecture, security, phase, and status notes.
5. Read the authoritative document for the area you will touch:
   - scope → [[PRODUCT_SPEC]]
   - structure → [[ARCHITECTURE]]
   - rule meaning → [[DIAGNOSTIC_RULES]]
   - wire format → [[REPORT_SCHEMA]]
   - security → [[SECURITY_MODEL]]
   - tests → [[TEST_STRATEGY]]
   - phase boundary → [[PHASE_ROADMAP]]
6. Check [[status/CURRENT_STATUS]] and [[status/NEXT_STEPS]].

## 2. Understand before editing

- Query Graphify before significant cross-module changes or when the code is unfamiliar:

  ```bash
  graphify query "how does the fingerprint module publish the project profile?"
  graphify path "FingerprintModule" "ProjectProfile"
  graphify explain "DiagnosticModule"
  ```

- Read the actual source, tests, and fixtures. The graph is a map, not a substitute for
  the code.
- Write a short implementation plan. Keep it inside the requested phase.

## 3. Implement

- Implement only the requested phase. Do not jump ahead to later phases.
- Preserve existing behavior outside the requested change.
- Do not refactor for taste, rename for style, or add speculative abstractions.
- Follow the existing package structure, naming, and test patterns.
- Keep all target inspection static. Never import, `exec`, `eval`, or run target code,
  `.spec` files, build backends, installers, or packaged executables.
- Never install dependencies from an inspected project.
- Do not add runtime dependencies without an ADR.

## 4. Test

- Add or update a fixture and a test for every rule or behavior change.
- Cover the positive case, the negative case, and the "cannot inspect" case where relevant.
- Run the full verification set:

  ```bash
  .venv/bin/python -m pytest
  .venv/bin/ruff check .
  .venv/bin/ruff format --check .
  .venv/bin/mypy src
  .venv/bin/doctor --version
  ```

- Optional coverage:

  ```bash
  .venv/bin/python -m pytest --cov=release_doctor --cov-report=term-missing
  ```

- Report the actual result. A skipped check is not a pass.

## 5. Update documentation

Update the authoritative document in the same change:

| Change | Document |
|---|---|
| Product scope, users, support matrix | `docs/PRODUCT_SPEC.md` |
| Package layout, interfaces, lifecycle | `docs/ARCHITECTURE.md` |
| Rule meaning, severity, readiness | `docs/DIAGNOSTIC_RULES.md` |
| JSON field names or schema | `docs/REPORT_SCHEMA.md` + `schemas/report.schema.json` |
| Execution/read boundaries | `docs/SECURITY_MODEL.md` |
| Fixtures, test layers, quality targets | `docs/TEST_STRATEGY.md` |
| Phase scope or acceptance criteria | `docs/PHASE_ROADMAP.md` |
| Distribution contents, versioning, release procedure | `docs/RELEASING.md` + ADR-0020 |
| Verified state | `docs/status/CURRENT_STATUS.md` |
| Next work | `docs/status/NEXT_STEPS.md` |
| Phase completion record | `docs/phases/` |

Also update `docs/Home.md` when you add a new note, and refresh
`docs/agent-context.md` at phase boundaries. Record significant decisions in `docs/adr/`
and link them from [[DECISIONS]] and [[adr/README]]. Never document unimplemented behavior
as complete. Update the phase record and [[status/CURRENT_STATUS]] with actual evidence,
and keep internal links current.

Internal session notes, status pages, phase completion records, prompt archives, and agent
workflow notes stay in the repository for maintainers. They are excluded from the sdist and
Agensi bundle; public docs are the product/engineering documents listed in
[RELEASING.md](RELEASING.md#source-distribution-contents).

## 6. Refresh Graphify

After structural code changes:

```bash
graphify update .
```

This is AST-only and has no API cost. Do not enable paid APIs, Graphify Cloud, or any
integration that sends private project content externally without explicit approval.
Generated graph files stay in `graphify-out/` and are not hand-edited. Indexing exclusions
live in `.graphifyignore` (virtual environments, caches, build output, `graphify-out/`,
`.obsidian/`, `.opencode/`, and similar generated content).

Third-party Obsidian plugin bundles under `.obsidian/plugins/` and the plugin list
`.obsidian/community-plugins.json` are local tooling and are gitignored. The portable vault
configuration files under `.obsidian/*.json` remain tracked. Plugin bundles are never
included in the sdist or the Agensi bundle (ADR-0020).

Verify the refresh succeeded: the command exits successfully, `graphify-out/graph.json`
exists and reflects the change, and a follow-up `graphify query` finds the changed area.
If refresh fails, report the failure; do not claim the graph is current.

If you want Graphify's optional Obsidian export, write it under a generated directory such
as `graphify-out/obsidian/`; do not overwrite the hand-written notes in `docs/`. The
Markdown notes in `docs/` remain the canonical documentation.

## 7. Definition of done

The canonical gate is the **Phase completion checklist** in `AGENTS.md`; every item must be
true before a phase is reported complete. In addition:

- [ ] The requested phase scope is implemented; nothing later was started.
- [ ] `git diff` contains only intentional changes.
- [ ] No commit is made unless the user asked for one.

## 8. Change discipline

- Small, reviewable changes.
- No drive-by formatting or dependency upgrades.
- No weakening of the security model, readiness rules, or vocabulary.
- No fake diagnostics, placeholder findings, or claims of unverified behavior.
- If a document and an ADR disagree, the ADR wins until the document is corrected.
- If two documents disagree, fix the conflict rather than adding a third description.
