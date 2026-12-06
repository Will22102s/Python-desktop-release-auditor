# ADR-0023 — Adopt the MIT License

- **Status:** Accepted
- **Date:** 2026-12-05
- **Related:** [README.md](../../README.md), [LICENSE](../../LICENSE),
  [RELEASING.md](../RELEASING.md), [PRODUCT_SPEC.md](../PRODUCT_SPEC.md),
  [ADR-0020](ADR-0020-distribution-packaging-and-release-supply-chain.md),
  [ADR-0022](ADR-0022-product-rebranding-and-stable-identifiers.md)

## Context

The project shipped through V1 without a root `LICENSE` file, and `pyproject.toml`
declared `license = { text = "Proprietary" }`. Licensing was deliberately deferred to the
owner while the public identity was rebranded (ADR-0022).

The owner then added an MIT `LICENSE` file to the repository and updated the README to
state the MIT License. That created a contradiction: the published `LICENSE` and README
said MIT while the package metadata and maintainer documentation still said
`Proprietary`. A repository must not make two different licensing statements.

The copyright line in `LICENSE` is the owner's statement; this ADR does not change it.

## Decision

1. The project is licensed under the **MIT License**. The root `LICENSE` file is the
   authoritative text.
2. `pyproject.toml` declares `license = { text = "MIT" }` and adds the
   `License :: OSI Approved :: MIT License` classifier.
3. The `LICENSE` file is included in the curated sdist allowlist, the wheel metadata, and
   the Agensi bundle.
4. The README license section and badge, the release documentation, and the status notes
   describe the MIT License consistently.
5. No diagnostic rule, report contract, version, or compatibility identifier changes.
   Licensing is orthogonal to the engine.

## Consequences

- The published metadata, README, and `LICENSE` agree.
- Downstream users can rely on the MIT terms stated in `LICENSE`.
- `docs/RELEASING.md` no longer instructs maintainers to avoid adding a license file; it
  requires the `LICENSE` file to be present and consistent with the metadata.
- Marketplace distribution and pricing remain a separate owner decision; the license does
  not by itself approve a marketplace upload.
- Redistributors must preserve the copyright notice and permission notice, as the MIT
  License requires.

## Alternatives considered

- **Keep `Proprietary` metadata while publishing an MIT `LICENSE`.** Rejected: contradictory
  statements about the same artifact are worse than either choice.
- **Remove the MIT `LICENSE` and stay proprietary.** Rejected: the owner added the file
  deliberately, and removing a published license is a withdrawal of permissions that
  requires its own explicit decision.
- **Defer the alignment until the next release.** Rejected: the repository would keep
  shipping a wheel whose metadata contradicts its `LICENSE`.

## Verification

- `tests/integration/test_branding.py` asserts the MIT metadata, the presence of the root
  `LICENSE`, and the stable compatibility identifiers.
- The sdist/wheel build and `twine check` confirm the license metadata is packaged.
- README, `docs/RELEASING.md`, and `docs/status/CURRENT_STATUS.md` state the MIT License.
