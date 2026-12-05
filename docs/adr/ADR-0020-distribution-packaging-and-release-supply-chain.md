# ADR-0020 — Distribution Packaging and Release Supply Chain

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Product, Lead Architect
- **Related:** [RELEASING.md](../RELEASING.md), [CI.md](../CI.md),
  [ADR-0009](ADR-0009-runtime-test-separation.md),
  [ADR-0011](ADR-0011-stdlib-first-dependency-policy.md),
  [ADR-0019](ADR-0019-agensi-skill-packaging-and-cli-orchestration.md)

## Context

The V1 release audit found that `python -m build` produced a source distribution from the
whole working tree. Because the repository root is also the Obsidian vault and the
development workspace, the sdist carried `.obsidian/`, `.opencode/`, `opencode.json`,
`.graphifyignore`, and GitHub workflow files. Those files are local tooling, not product
content, and must not be published.

The same audit found four related gaps:

1. The Agensi bundle layout was documented but assembled by hand, so it could drift from
   the documented shape.
2. Third-party Obsidian plugin bundles (`.obsidian/plugins/`) were untracked but not
   ignored, leaving an unresolved Git decision.
3. GitHub Actions used floating major tags (`@v4`, `@v5`), so a release could change its
   own build behavior without a repository change.
4. `build` and `twine` were installed ad hoc in workflows and the release instructions; no
   dependency group declared them.

The runtime package must remain standard-library-only (ADR-0011), and V1 remains
static-only (ADR-0009). Packaging and release tooling are development concerns and must
not change the runtime dependency contract.

## Decision

- **The sdist is an explicit allowlist.** `[tool.hatch.build.targets.sdist]` includes
  `src/`, `tests/`, `docs/`, `schemas/`, `scripts/`, `SKILL.md`, `README.md`, `AGENTS.md`,
  `CHANGELOG.md`, and `pyproject.toml`. It excludes `.github/`, `.obsidian/`, `.opencode/`,
  `opencode.json`, `.graphifyignore`, `graphify-out/`, build output, and caches.
- **The wheel contains only the package.** `[tool.hatch.build.targets.wheel]` keeps
  `packages = ["src/release_doctor"]`; documentation, tests, and tooling are not installed.
- **The Agensi bundle is built by a script.** `scripts/build_agensi_bundle.py` copies the
  curated bundle shape from ADR-0019 into `dist/agensi-bundle/`. It includes `SKILL.md`,
  `README.md`, `AGENTS.md`, `CHANGELOG.md`, `pyproject.toml`, `src/`, `scripts/`,
  `schemas/`, and `docs/`. It excludes `tests/`, `.github/`, `.obsidian/`, `.opencode/`,
  `opencode.json`, `.graphifyignore`, `graphify-out/`, caches, and generated output.
- **Third-party Obsidian plugins are local tooling.** `.obsidian/plugins/` and
  `.obsidian/community-plugins.json` are gitignored. The portable vault configuration under
  `.obsidian/*.json` remains tracked. Plugin bundles are never shipped.
- **GitHub Actions are pinned to commit SHAs.** Each `uses:` entry names a full
  40-character SHA and a reviewed version comment. `persist-credentials: false` is set on
  checkouts. A pin change is a deliberate, reviewable change.
- **Release tooling is a declared extra.** The `release` optional-dependency group contains
  `build` and `twine`; the `dev` group also contains `build` so packaging tests run in CI.
  The runtime `dependencies` list stays empty.
- **The application version is `1.0.0` for V1.** The release manager creates the `v1.0.0`
  tag; the repository does not self-tag. Report schema and rule catalog versions remain
  independent contracts.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Publish the whole tree as the sdist | Leaks local vault/AI tooling and makes release contents non-deterministic |
| Maintain a hand-copied bundle | Drifts from the documented shape and invites accidental local files |
| Track `.obsidian/plugins/` | Vendors third-party plugin code into the product repository and the sdist risk |
| Ignore the plugin directory but track its list | Leaves a dangling plugin reference in clones; no product value |
| Keep floating `@v4`/`@v5` action tags | A release can silently change its build behavior |
| Add `build`/`twine` to runtime dependencies | Violates ADR-0011 for no runtime benefit |
| Automatically tag on every version bump | Removes the release manager's review gate and risks tagging an unverified tree |

## Consequences

**Positive**
- The published sdist, wheel, and Agensi bundle contain only reviewed product content.
- The bundle shape is reproducible and testable.
- Action pins make the release supply chain reviewable.
- The runtime dependency contract remains empty and explicit.
- The Git status no longer shows untracked plugin bundles.

**Negative**
- The sdist allowlist and the bundle builder must be updated when a new top-level
  directory becomes product content. The packaging tests fail if the documented sets drift.
- Pinned actions require periodic review to pick up security fixes.
- Internal development notes stay in the repository and must be curated out of public
  artifacts deliberately.

## Addendum — V1 blocker remediation (2026-12-05)

The pre-commit review found four refinements:

- **Private session metadata.** `docs/SESSION_STATE.md` and `docs/SESSION_MEMORY.md`
  contained a local absolute path and a private Graphify workspace URL. The metadata was
  sanitized, and both files are now excluded from the sdist and Agensi bundle along with
  internal status pages, phase records, prompt archives, and agent workflow notes.
- **Bundle bytecode.** The bundle verification step created `__pycache__` inside the
  bundle. The release procedure now runs the launcher with
  `PYTHONDONTWRITEBYTECODE=1` and requires the final bundle to contain no `__pycache__` or
  `.pyc` files. A packaging test enforces this.
- **Development tooling.** The `.opencode/` Graphify skill/plugin is generated by the
  external `graphifyy` package 0.9.115, which is Apache-2.0 with a NOTICE file. It is kept
  local and gitignored rather than committed or shipped.
- **Release gate.** `.github/workflows/release.yml` now runs a quality job (full tests,
  security tests, static security invariants, lint, format, type checking) before building;
  publishing requires the quality, build, and verify jobs to pass and remains tag-gated.

## Compliance

- `pyproject.toml` declares the sdist allowlist and the `release` extra.
- `scripts/build_agensi_bundle.py` builds the curated bundle from public product roots and
  refuses to overwrite without `--force`.
- `tests/integration/test_release_packaging.py` verifies the sdist/wheel contents, the
  bundle shape, the absence of private paths and bytecode, the action pins, and the release
  tooling declaration.
- `docs/RELEASING.md` records the distribution contents, licensing status, and the exact V1
  release procedure.
- Any change to the published contents, the bundle shape, or the pinning policy requires a
  superseding ADR.
