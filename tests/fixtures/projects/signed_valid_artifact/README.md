# Signed Valid Artifact Fixture

The PE has a synthetic certificate-table entry. It is not a cryptographically
valid signature; Phase 5 tests inject a verifier to exercise `SEC-006`–`SEC-010`
without running SignTool.
