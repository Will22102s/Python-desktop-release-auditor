# Security Model — Python Desktop Release Auditor

- **Status:** Phase 6 implemented (authoritative for security boundaries); V1.1 Phase 3
  partial-inventory semantics and ADR-0027 Increment 1 applied; Increment 2 blocked
- **Version:** 0.5
- **Date:** 2026-12-05 (V1.1 Phase 3 note added 2026-12-11; ADR-0027 Increment 1 added
  2026-12-12)
- **Related:** [ARCHITECTURE.md](ARCHITECTURE.md), [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [TEST_STRATEGY.md](TEST_STRATEGY.md), [ADR-0003](adr/ADR-0003-static-inspection-by-default.md), [ADR-0016](adr/ADR-0016-framework-and-artifact-inspection-boundaries.md), [ADR-0017](adr/ADR-0017-security-and-installer-inspection-boundaries.md)

> This document is the authoritative source for **what the tool may execute, read, store, and report**.
> Any implementation that weakens these boundaries requires an ADR and a security review.

---

## 1. Security principles

1. **Static inspection by default.** Reading and parsing only; no target execution.
2. **Least privilege.** The tool reads the minimum files needed and never elevates.
3. **Untrusted input.** Project files, configuration, artifacts, and installer scripts are hostile until proven otherwise.
4. **No secret retention.** Detect, redact, and discard raw secret values.
5. **Honest capability.** Never claim a check ran when it was skipped.
6. **No false sandbox claims.** Subprocess execution is not a sandbox.
7. **Fail closed for readiness.** Incomplete audits cannot be reported as ready.

---

## 2. Threat model

### 2.1 Assets

| Asset | Why it matters |
|---|---|
| Developer workstation | The tool runs locally with the developer's privileges |
| Source code and project secrets | May contain credentials, tokens, private keys |
| Code-signing keys/certificates | Compromise enables malicious signed releases |
| Release artifacts | May be tampered with or contain unwanted files |
| CI credentials and environment | A malicious project could attempt exfiltration |
| Report integrity | A forged "ready" report could cause a bad release |

### 2.2 Adversaries and failure modes

| Threat | Example | Primary control |
|---|---|---|
| Malicious project | `pyproject.toml` with a custom backend that executes code on import | Never import/execute project code |
| Malicious `.spec` file | PyInstaller spec containing `os.system(...)` | Parse AST; never `exec` |
| Malicious installer script | Inno Setup `[Run]` entry that executes a payload | Static parse only; never compile/run |
| Malicious artifact | Executable with a crafted PE header | Bounded parser; no execution |
| Secret harvesting | Tool logs a `.env` value into CI output | Redaction filter; evidence summaries only |
| Path traversal | Symlink inside project pointing to `~/.ssh/id_rsa` | Root-bounded realpath checks; no symlink following |
| Resource exhaustion | Huge file, deep TOML, zip bomb | Size/count/depth limits; no extraction |
| TOCTOU | File swaps between check and read | Best-effort single read; documented limitation |
| Report tampering | Consumer trusts a hand-edited JSON | Schema validation; no signature claim |

### 2.3 Trust boundaries

```mermaid
flowchart LR
    subgraph Untrusted["Untrusted input"]
        P["Project files"]
        S["PyInstaller .spec"]
        I["Installer scripts"]
        A["Release artifacts"]
        M["Project metadata"]
    end

    subgraph Trusted["Trusted tool code"]
        E["Engine + parsers"]
        R["Redactor"]
        L["Limits"]
    end

    subgraph External["External tools"]
        ST["SignTool"]
        MS["msitools/7z (optional)"]
    end

    P --> E
    S --> E
    I --> E
    A --> E
    M --> E
    E --> R
    E --> L
    E -->|allowlisted args| ST
    E -->|read-only listing| MS
```

The tool's own code and the Python standard library are trusted. External tools are trusted only through a narrow, allowlisted invocation.

---

## 3. Forbidden operations during static inspection

The engine must **never**:

- import, `exec`, `eval`, `compile`, or run target project modules;
- execute PyInstaller `.spec` files;
- import or invoke custom build backends;
- install, upgrade, or uninstall target dependencies;
- run installers, uninstallers, or packaged executables;
- execute shell commands found in project/installer configuration;
- evaluate arbitrary expressions from configuration;
- load pickles, `marshal`, or other code-bearing serialization from the target;
- follow symlinks outside the allowed root;
- extract archives automatically;
- read or export private signing keys or complete credential files;
- send project data over the network.

### Safe alternatives

| Dangerous action | Safe alternative |
|---|---|
| Importing target modules | `ast.parse()` source and inspect import nodes |
| Executing `.spec` | Parse AST for `Analysis(...)`, `EXE(...)`, `COLLECT(...)` keyword arguments |
| Running resource-loading code | Parse AST path expressions and `stat` candidate files only |
| Listing an archive | Read the central directory/TAR headers without extracting |
| Running `pyside6-deploy` | Read `pysidedeploy.spec` / `pyproject.toml` as data |
| Compiling Inno Setup | Parse `.iss` text sections statically |
| Running `flet pack` | Read its configuration and inspect the resulting artifact |
| Verifying a signature by loading the binary | Invoke `signtool verify` on Windows with fixed args, or parse certificate tables read-only |
| Reading a secret to report it | Report file, line, and pattern class with `[REDACTED]` |

PyInstaller explicitly documents that a `.spec` file is executable Python and is executed to build the app: <https://pyinstaller.org/en/stable/spec-files.html>. This is the canonical example of why static parsing is mandatory.

Qt's `pyside6-deploy` is a build wrapper around Nuitka and may install packages into the Python environment: <https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-deploy.html>. The doctor never runs it.

---

## 4. File access boundaries

### 4.1 Allowed roots
- The explicit project root (`doctor audit <path>`).
- The explicit artifact root (`--artifact`).
- The explicit installer file or directory (`--installer`), if supported.
- The configured output directory.

No other paths are read by diagnostic modules. Tool-internal reads (rule catalog, schema) are package resources.

### 4.2 Path resolution

1. Resolve the user-supplied root once with `Path.resolve(strict=True)`.
2. Require it to be a directory (project/artifact) or a regular file (installer).
3. For every candidate file:
   - reject absolute paths originating from project content;
   - join to the allowed root;
   - resolve the real path;
   - require the real path to remain under the allowed root (`is_relative_to`);
   - reject symlinks by default (`lstat` check), even if they resolve inside the root.
4. Reject paths containing NUL bytes or invalid encodings.
5. Normalize case according to the host filesystem, not the target OS.

Resource references are **not opened**. The resource module resolves the literal path,
performs an existence/directory check with `stat`, and reports the result. It never reads
resource contents, follows a reference outside the project root, or searches the wider
filesystem for a similar name.

### 4.3 Symlinks and junctions

- Symlinks are **not followed** during traversal. A symlink entry is never opened, read, resolved to a target, or traversed; the target may be outside the root and is never inspected even to test containment.
- A skipped symlink marks the artifact inventory `PARTIAL`. It is a coverage limitation, not a `SYS-003` engine error; it stays visible in module notes, check details, and `completeness.skipped_checks`.
- Windows junctions/reparse points are treated like symlinks.
- The explicit project root itself may be a symlink supplied by the user; it is resolved once and then treated as the boundary.
- Hardlinks are read only if their path is inside the root; the tool does not attempt inode-level secret detection.

### 4.4 Default exclusions

Not traversed by default:
`.git`, `.hg`, `.svn`, `.venv`, `venv`, `env`, `node_modules`, `__pycache__`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.tox`, `.nox`, `site-packages`, `build`, `dist` (unless explicitly provided as artifact), `.idea`, `.vscode`.

First-party source analysis additionally excludes `tests`, `test`, `docs`, `examples`,
`scripts`, `vendor`, `vendored`, `third_party`, and `_vendor` so framework evidence is not
taken from tests, documentation, or bundled dependencies.

Users may override exclusions; doing so increases scan cost and should be logged.

### 4.5 Limits (defaults)

| Limit | Default | Behavior when exceeded |
|---|---:|---|
| Max file size read | 5 MiB | `SKIPPED` (oversize) or `ERROR`; never truncated silently |
| Max total bytes read | 512 MiB | Abort module with `ERROR` |
| Max files traversed | 50,000 | Fingerprinting records `INCOMPLETE`; other modules may `ERROR` |
| Max directory depth | 32 | Skip deeper entries with detail; fingerprinting records `INCOMPLETE` |
| Max findings | 10,000 | Stop emitting, add `SYS-002`/`ERROR` |
| Max evidence items per finding | 20 | Truncate with a note |
| Max line length retained | 4,000 chars | Truncate excerpt |
| Max AST nodes parsed per file | 500,000 | `ERROR` for that file |
| Module soft timeout | 30 s | Cooperative `ERROR` |
| Whole audit soft timeout | 300 s | Cooperative `ERROR` |
| Subprocess timeout | 15 s | Kill process, `ERROR` |
| Max subprocess output | 1 MiB | Truncate, mark redacted |

Limits are configurable but cannot be disabled to the point of removing the safety property. Configuration is validated (Phase 1).

### 4.6 Malformed input and permissions

- A metadata file that cannot be parsed becomes `CheckResult.status=ERROR` with `SYS-003`,
  not an exception. Fingerprinting records an individual unreadable or invalid Python
  source file in `ScanMetadata.parse_errors`, marks the scan incomplete, and continues.
- The resource module records per-file source parse failures as `SYS-003` (`ERROR`) and
  keeps any findings from files that parsed. A malformed PyInstaller spec is recorded in
  `ProjectMetadata.spec_errors` instead of aborting fingerprinting; `RES-003` becomes a
  `SKIPPED` (`INPUT_NOT_PROVIDED`) check. The spec is never executed.
- Permission denied becomes `ERROR` with the file path and a short reason.
- Undecodable text is read with a documented fallback (`utf-8`, `errors="replace"`) and marked in evidence.
- Binary files are never decoded as text; only known formats are parsed.
- A module must not retry aggressively; one retry at most for transient OS errors.

### 4.7 Archives

- Archives are **listed, not extracted**.
- Phase 3 implements `parsing/archive.py`: bounded ZIP/TAR listing that marks absolute,
  parent-traversal, NUL, drive-letter, and symlink entries unsafe. It performs no
  extraction and writes nothing to disk.
- Supported: ZIP, TAR (including `.tar.gz`), and PyInstaller archive listing where a safe reader exists.
- Entry count, per-entry uncompressed size, and total uncompressed size are bounded.
- Entries with absolute paths, `..` traversal, or drive letters are rejected and reported.
- Encrypted archives are skipped with a reason.
- MSI is treated as an opaque binary unless `MSITOOLS` is available; even then, only read/query operations are allowed.
- Archive contents are not executed, imported, or written to disk.

### 4.8 Framework and artifact inspection (Phase 4)

- Framework API detection uses `ast.parse` on first-party source only. No framework module
  is imported and no widget or application object is created.
- Artifact traversal is bounded by `Limits`. Symlinked files and directories are never
  followed; a skipped symlink marks the artifact inventory incomplete.
- A partial inventory still evaluates positive evidence from visible regular files.
  Absence-based conclusions (missing executable/runtime DLL, clean development-artifact,
  large-file, empty-directory, or secret result) become `SKIPPED`/`CAPABILITY_UNAVAILABLE`
  instead of `PASSED`. A skipped symlink alone does not raise `SYS-003`; a genuine read
  error or exhausted bound keeps `SYS-003`/`ERROR`.
- Known development directories (`.git`, `.venv`, caches, `node_modules`, and similar) are
  recorded but not traversed. The artifact manifest marks such an inventory incomplete so
  it cannot claim to list every file.
- The PE parser reads the DOS header, COFF header, optional header, section table, and
  resource directory with `struct`. It never loads, maps, imports, or executes the file.
  Reads are bounded and malformed headers become `SYS-003`/`ERROR`, not a crash.
- Artifact file hashing reads file bytes only. It does not execute, extract, or decode
  them.
- The audit never launches a packaged executable, installer, or framework runtime.
- Qt/Tk artifact checks require `--artifact`; `ART-007` requires a Windows host. Missing
  prerequisites are `SKIPPED`, never `PASSED`.

### 4.9 Security and installer inspection (Phase 5)

- **Secret scanning is read-only and bounded.** Project files and, when supplied, artifact
  files are read once with the configured size limit. Binary and oversized files are
  skipped with a note. Symlinks are never followed. The scanner never decodes binary
  content as text.
- **Secrets are never retained.** `io/redaction.py` replaces private-key blocks, reserved
  provider tokens, and credential-shaped assignments with fixed markers. Evidence records
  only the relative path, line, pattern class, and value length.
- **Signature checks use static PE data or one allowlisted verifier.** The PE parser reads
  the certificate-table directory entry only; it does not validate the signature. When a
  certificate table is present, the security module may invoke `signtool verify /pa /all`
  with a fixed argument list, `shell=False`, a 15-second timeout, and a 1 MiB output cap.
  Under ADR-0027, the verifier is discovered only on a Windows host, only below an OS-known
  Program Files anchor (`SHGetKnownFolderPath`; never `ProgramFiles*` environment values),
  and only when every path component passes the fixed-volume/NTFS, ACL, reparse, and
  containment checks and the candidate is a real console PE whose architecture matches its
  SDK directory. `PATH`, the current working directory, relative `PATH` entries, the
  inspected project, and the artifact root are never trusted and are never searched.
  ACL evaluation follows ADR-0027 Amendment 1 (Accepted 2026-12-13): an `INHERIT_ONLY` ACE is
  not effective on the object that stores it; it is evaluated on each child, which is
  inspected as its own object with its own owner and DACL. `CREATOR OWNER` (`S-1-3-0`) and
  `OWNER RIGHTS` (`S-1-3-4`) are never added to the trusted SID set and receive no blanket
  exemption. `OWNER RIGHTS` is resolved contextually: it denotes the inspected object's owner,
  whose identity and trust are validated before any ACE, so an effective `OWNER RIGHTS` ACE
  with a trusted owner is redundant and cannot rescue an untrusted owner. `CREATOR OWNER`
  denotes a future child's creator, has no resolvable identity on the inspected object, and
  stays fail-closed.
  **Increment 1 (confinement) is implemented; Increment 2 (publisher identity via
  `WinVerifyTrust`) is blocked because the expected Microsoft publisher identity has not
  been established from reliable evidence.** Until both increments pass, `SIGNTOOL` is
  false, the audit does not launch SignTool, and a present signature is
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`. A non-Windows host never runs a same-named tool.
- **No executable is launched.** Signature verification reads the file; it does not run it.
- **Installer scripts are parsed as text.** `.iss` files are read with the bounded text
  reader and split into sections and parameters. `[Run]`, `[UninstallRun]`, and `[Code]`
  content is never executed or compiled. NSIS, WiX, and MSI inputs are detected by suffix
  only and reported as unsupported.
- **No Inno Setup constants are evaluated.** Values such as `{app}`, `{pf}`, and
  `{autopf}` are compared as literal text. A heuristic finding therefore carries
  `MEDIUM` or `LOW` confidence where the meaning could vary.
- **A skipped signature or unsupported installer check is a coverage gap.** It cannot
  produce `READY_FOR_MANUAL_VALIDATION`.

---

## 5. Secret handling

### 5.1 Detection classes

| Class | Example signal | Default severity/confidence |
|---|---|---|
| Private key material | `BEGIN ... PRIVATE KEY` block | `CRITICAL`/`HIGH` |
| Credential file | `.env`, `.netrc`, `credentials.json`, `id_rsa` | `CRITICAL`/`HIGH` |
| Likely API key/token | Provider-specific prefix + length/context | `HIGH`/`MEDIUM` |
| Generic high-entropy string | Entropy + assignment context | `MEDIUM`/`LOW` |
| Session/debug artifact | Logs containing tokens | `MEDIUM`/`MEDIUM` |

### 5.2 Redaction rules

- Never copy a complete secret value into a report, log, stdout, or exception message.
- Evidence contains: file path, line number, pattern class, and a masked summary such as `[REDACTED: 32-char token]`.
- If an excerpt is necessary, show at most the first 2 and last 2 characters for identifiers longer than 16 characters; otherwise show `[REDACTED]`.
- Do not hash secrets: a hash can still leak low-entropy values.
- Do not include secret values in finding fingerprints. Fingerprints hash the rule ID + relative path + location + a stable description, not the secret.
- Redaction runs before logging and before report serialization. A single redaction filter wraps the logger.
- Debug mode does not disable redaction. A separate, explicit `--unsafe-dump` flag is **not** provided.

### 5.3 Confirmed vs suspected
- A private-key PEM block is strong evidence (`HIGH`) but is still reported as "key material present", not as a validated key.
- An API-key regex is `MEDIUM` confidence until context confirms production use.
- Test fixtures and documentation examples must not be treated as confirmed production leaks; confidence reflects context.
- Reports must say "suspected secret" when not confirmed.

### 5.4 Report examples

Safe:

```json
{
  "kind": "SECRET_PATTERN",
  "summary": "Environment file contains a variable matching an API-key pattern at line 4",
  "redacted": true,
  "excerpt": "[REDACTED]"
}
```

Unsafe (forbidden):

```json
{ "summary": "OPENAI_API_KEY=sk-proj-abc123..." }
```

### 5.5 Implementation (Phase 5)

- `parsing/secrets.py` detects `SEC-001` private-key blocks and `SEC-003` provider tokens
  and credential-shaped assignments. It returns `SecretHit` records containing only the
  path, line, pattern name, and value length.
- `io/redaction.py` implements `PatternRedactor`. It is used by the CLI context and by the
  security module before evidence text is built. It replaces the whole match and never
  echoes a value.
- `SEC-002` classifies credential file names without reading their contents. Example
  templates (`.env.example`, `.env.sample`, `.env.template`) are excluded.
- The audit does not hash secrets and does not include them in finding fingerprints. A
  fingerprint covers the rule, relative path, location, and stable title.
- Tests assert that fixture secrets never appear in `DoctorReport.as_dict()`, CLI stdout,
  or CLI stderr.

### 5.6 Report output and rendering (Phase 6)

- Report writing is opt-in (`--output`, `--format`, or `--ci`). A plain audit remains
  read-only and does not modify the inspected project.
- Redaction runs before every serialization path. JSON, Markdown, and HTML writers apply
  `PatternRedactor` to dynamic text; a recursive pass protects the JSON document.
- Markdown escapes raw `<`/`>` so project-derived text cannot inject HTML into a Markdown
  renderer.
- HTML escapes every dynamic value with `html.escape(..., quote=True)`, uses inline CSS
  only, includes a restrictive Content-Security-Policy, and references no external
  scripts, stylesheets, images, fonts, or loaded URLs. Official references are rendered as
  text, not links.
- Reports contain relative paths, not absolute host paths. The `audit.command` field is
  sanitized by replacing resolved project/artifact/installer/config/output paths with
  relative forms.
- Writes are atomic per file. Existing output files are not replaced unless `--force` is
  supplied; without it, the command exits `2` before writing.
- Output errors (invalid directory, existing file without `--force`) do not produce a
  partial success report.

---

## 6. External tool invocation

Only two categories of subprocess are permitted in V1:

1. **Authenticode verification** via `signtool.exe verify /pa /all <file>` or an equivalent WinVerifyTrust call.
2. **Read-only archive/MSI listing** via `7z l`, `msiinfo`, or equivalent, only when the capability is present.

Phase 5 implements category 1 through `parsing/authenticode.py`. Category 2 remains
groundwork; Phase 5 does not extract or query archives or MSI packages.

Controls:
- `shell=False`; argument arrays; no string interpolation of untrusted paths into a shell.
- Never resolve the verifier from `PATH`, the current working directory, relative `PATH`
  entries, the inspected project, the artifact root, or a `ProgramFiles*` environment
  variable. SignTool is confined to an OS-known Program Files anchor on a Windows host,
  validated for a fixed NTFS volume, ACL safety, reparse-free components, direct-child
  containment, console PE type, and architecture, and resolved to its canonical absolute
  path before use.
- **Publisher-identity gate.** No SignTool execution occurs until Increment 1 (confinement)
  and Increment 2 (`WinVerifyTrust` publisher identity) both pass. In this implementation
  Increment 2 is blocked, so the capability is false and the verifier is never constructed
  from the host.
- **Inheritance-aware ACL check.** Every object on the trusted path (anchor, `Windows Kits`,
  SDK major, `bin`, version, architecture, executable) is checked on its own effective DACL.
  Inherit-only ACEs are evaluated on the child where they become effective. A directory is
  rejected if an untrusted principal can create, replace, delete, re-permission, or take
  ownership of a child; an existing child with an untrusted owner or dangerous effective ACE
  is rejected. `CREATOR OWNER`/`OWNER RIGHTS` receive no blanket exemption. `OWNER RIGHTS` is
  resolved against the object's already-validated owner; `CREATOR OWNER` remains unresolved
  and fail-closed
  ([ADR-0027 Amendment 1](adr/ADR-0027-amendment-1-ace-inheritance-semantics.md)).
- Set a minimal environment (`SystemRoot`, `windir`, `TEMP`, `TMP` only; no `PATH`, no
  `SIGNTOOL_*`, no project variables) and a neutral working directory (the ACL-verified SDK
  directory, not the project or artifact).
- Pass an explicit absolute executable (`executable=`), close inherited descriptors, and
  use a fixed argument list.
- Enforce a hard timeout and output cap.
- Never pass signing keys, passwords, or environment secrets.
- Treat tool output as untrusted text; parse only expected fields. Only positive failure
  markers produce `INVALID`; unrecognized output is `UNVERIFIED`, never an invalid-signature
  conclusion.
- A missing, untrusted, or identity-unverified tool, or a non-Windows host, ⇒
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`, never a synthetic pass.
- `signtool verify` may perform network revocation retrieval; the CLI has no documented
  switch to prevent it. A genuinely offline identity check requires direct `WinVerifyTrust`
  with `WTD_CACHE_ONLY_URL_RETRIEVAL`. Do not claim that disabling revocation checks alone
  guarantees zero network access.

Subprocess execution is **not a sandbox**. A compromised `signtool.exe` or a malicious DLL search path could still affect the host. The tool reduces exposure but does not contain it.

---

## 7. Runtime smoke testing (V1.1 only)

Runtime execution is excluded from V1 static audits. If Phase 7 is approved:

- It is a separate command: `doctor smoke-test ...`.
- It requires `--approve-execution` (and an interactive confirmation unless `--ci` is also combined with an explicit approval file/token).
- It never runs during `doctor audit`.
- It launches only the explicitly supplied executable, with a fixed argument list, no shell.
- It uses a temporary working directory and a sanitized environment; it does not pass the developer's full environment.
- It applies a startup timeout and kills the process tree on timeout.
- It captures bounded stdout/stderr, redacted.
- It reports exit code, timeout, and crash evidence.
- It states clearly: a successful launch on this machine is **not** clean-machine validation and **not** proof of compatibility.
- It does not claim network isolation, filesystem isolation, registry isolation, or sandboxing.

A true clean-machine test requires a disposable VM or separate machine. The report must say so.

---

## 8. Logging requirements

- Default log level: `WARNING`; `--verbose` adds progress; `--debug` adds structured diagnostics.
- Logs go to stderr, never into the JSON report.
- Every log record passes through the redaction filter.
- Never log: file contents, environment values, command output containing credentials, full paths outside the project root, certificate private data.
- Log: module start/end, check counts, skipped reasons, durations, and error codes.
- In CI, logs must not include the report body; the report is an artifact.
- Exception tracebacks are logged at debug level with redaction; reports include only a short error code/message.

---

## 9. Report integrity and distribution

- The report is not signed. Consumers must treat it as tool output, not a trusted attestation.
- The report records `tool.version`, `rule_catalog_version`, host capabilities, and coverage so a human can judge scope.
- A report with `completeness.status != COMPLETE` must not be presented as a clean bill of health.
- Report paths are relative to avoid leaking developer directory structures.
- CI artifacts should be retained according to the customer's policy; the tool does not upload them.
- No telemetry, analytics, or network calls in V1.

### 9.1 Skill provisioning and bundle integrity

The marketplace skill is delivered either as a multi-file bundle or as a standalone
`SKILL.md`. Both shapes have explicit security boundaries:

- **Validated cache location.** The cache is resolved from an absolute `XDG_CACHE_HOME`
  or `HOME` (POSIX) or `LOCALAPPDATA` or `USERPROFILE` (Windows) before any directory is
  created. Empty values are unset; relative, control-character, project-local,
  non-directory, or unwritable locations are refused with `PROVISION_FAILED code=18`. The
  cache is never resolved against the current working directory. The bootstrap does not
  create a directory until this validation succeeds.
- **Read-only preflight.** `AUDITOR_PREFLIGHT=1` reports the environment as JSON and exits
  without cloning, fetching, creating the cache, executing inspected code, or writing a
  report. It cannot be used as audit evidence.
- **Fixed source.** Standalone provisioning fetches only the pinned full commit SHA from
  `https://github.com/Will22102s/Python-desktop-release-auditor.git`. It rejects a branch,
  a tag, a fork, a mirror, a user-supplied URL, and any path derived from the inspected
  project.
- **Pinned checkout validation.** A cache checkout must be a Git checkout at the pinned
  `HEAD`, with the fixed `origin`, the required engine files, and a clean tree. A checkout
  that fails validation is refused and left untouched; it is never repaired or deleted.
- **Bundle manifest.** `engine-manifest.json` records the format version, product name,
  engine version, full Git revision, source-tree state, required files, and a SHA-256 hash
  and byte size for every other bundle file. It is an integrity and consistency record,
  not a signature and not a publisher-authentication mechanism. Anyone who can rewrite the
  bundle can rewrite the manifest.
- **Bundle verification.** The bootstrap and every runner invocation verify the manifest
  format, product, pinned revision, required files, every hash, the verifier hash, and the
  absence of unlisted or non-regular files. A symlink, special file, path escape, missing
  required file, size mismatch, or hash mismatch is `PROVISION_FAILED code=16` or
  `ENGINE_INVALID code=20`; the audit never starts.
- **No project-derived engine.** The bootstrap never searches the inspected project, the
  current working directory, or a path derived from the project for a bundle or a
  `doctor.py`. It never executes a `doctor.py` found in the inspected project.
- **Fail-closed Git diagnostics.** Raw Git stderr is never printed. The sanitizer keeps one
  line, replaces the home directory with `~`, masks URL credentials, redacts authorization
  values and token/password/secret assignments, removes known token shapes, strips control
  characters, and truncates the result. If sanitization fails, the detail is empty and only
  the generic classification (`DNS`, `TIMEOUT`, `TLS`, `AUTH`, `REPO_UNAVAILABLE`,
  `REVISION_NOT_FOUND`, `UNKNOWN`) is reported.
- **Safe temporary state.** POSIX staging uses `mktemp -d`; Windows uses an exclusive random
  GUID directory. The bootstrap never pre-deletes a guessed path and removes only the
  directory it created. The temporary Git error log is removed on both success and failure.
- **Explicit shell requirement.** The POSIX block requires Bash 3.2+ and fails with code
  `17` under POSIX `sh`. It does not claim `sh` compatibility.
- **Network failure is not an audit result.** With no valid bundle, no valid cache, and no
  network, the skill reports the sanitized classification, states that no audit ran, creates
  no report, and makes no pass/fail claim.

---

## 10. Known security limitations

1. **TOCTOU.** A file can change between the check and the read. The tool reads each file once and documents the limitation.
2. **Parser bugs.** `ast`, `tomllib`, `configparser`, and custom parsers can have bugs. Malformed input is bounded but not formally verified.
3. **Zip bombs.** Entry sizes are bounded, but compression-ratio attacks against listing code remain possible; extraction is never performed.
4. **Decompression in artifacts.** PyInstaller one-file archives may contain compressed data; the tool does not extract them in V1.
5. **Signature verification trust.** SignTool/WinVerifyTrust results depend on the host's certificate store and network/time configuration. Signtool output is localized on some systems; unrecognized output becomes `UNVERIFIED` rather than a fabricated pass. In this implementation SignTool publisher identity is not verified (ADR-0027 Increment 2 is blocked), so no signature result is produced from the host tool and a present signature is `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
6. **Secret detection is probabilistic.** A missed secret is possible; redaction prevents the tool from becoming a leak vector but does not guarantee detection.
7. **No sandbox.** Subprocesses and parsers run with the user's privileges.
8. **Symlink races.** Atomic replacement between `lstat` and `open` is not fully preventable in portable Python.
9. **Memory exhaustion.** Python objects for large ASTs or TOML documents can consume significant memory; limits reduce but do not eliminate risk.
10. **Windows-specific behavior.** Authenticode, installer semantics, and SmartScreen cannot be fully validated on non-Windows hosts.
11. **Custom build backends.** The tool cannot safely understand arbitrary code; it reports detection and unsupported status.
12. **No malware analysis.** The tool does not determine whether an artifact is malicious.
13. **PE parser scope.** The PE parser reads headers and the resource directory only. It does not validate signatures, verify code integrity, or prove that an executable is safe to run.
14. **Artifact inventory exclusions.** Development directories are intentionally not traversed; the manifest marks that inventory incomplete.
15. **Catalog signing.** `SEC-006` reports the absence of an embedded Authenticode certificate table. A file signed through a Windows catalog is not detected as signed.
16. **Inno Setup scope.** Only Inno Setup is parsed. NSIS, WiX, and MSI are detection-only. Inno Setup constants are compared as text, not evaluated.
17. **Installer heuristics.** `INST-002`, `INST-003`, and `INST-004` use path and suffix hints. They are evidence-based warnings, not proof of data loss.
18. **Secret confidence.** A generic credential-shaped assignment is `MEDIUM`/`LOW`; test fixtures and documentation examples are still scanned.
19. **ACL point-in-time.** The Windows ACL check is a point-in-time inspection. A parent ACL change after the check, a concurrent security-descriptor change, or an administrator-level attacker can invalidate it. The model does not claim a formal proof.
20. **SignTool network egress.** `signtool verify` may retrieve revocation data over the network and exposes no documented switch to forbid it. The auditor's no-network statement covers its own code, not the external verifier. Direct `WinVerifyTrust` with cache-only retrieval is required for a strict offline claim.
21. **Increment 2 blocked.** The expected Microsoft publisher identity (subject, issuer, root, thumbprint, rotation) has not been established from reliable evidence. No SignTool execution is permitted until Increment 2 is completed and validated on Windows.

---

## 11. Security acceptance criteria

A release is not acceptable unless:

- [x] A test proves target modules are never imported during a static audit.
- [x] A test proves `.spec` files are parsed, not executed (sentinel side effect absent).
- [x] A test proves release executables are never launched during an audit.
- [x] A test proves secrets are redacted in JSON, Markdown, HTML, logs, and errors.
- [x] A test proves the provisioning sanitizer is fail-closed and never prints raw Git
      output or credentials.
- [x] A test proves a tampered, incomplete, or unlisted bundle is rejected before an audit.
- [x] A test proves provisioning never deletes a pre-existing guessed temporary path.
- [x] A test proves an offline bundle audit writes a real report and a DNS failure creates
      no report.
- [x] A test proves HTML contains no unescaped project content and no external resources.
- [x] A test proves a plain audit does not write output files or modify the project.
- [x] A test proves symlinks outside the root are not read.
- [x] A test proves oversized/zip-bomb inputs are bounded.
- [x] A test proves malformed metadata produces `ERROR`, not a crash or `PASSED`.
- [x] A test proves missing capabilities produce `SKIPPED`, not `PASSED`.
- [x] A test proves `doctor audit` never launches an executable.
- [x] A test proves Inno Setup `[Run]` content is never executed.
- [x] A test proves `ProgramFiles*` environment variables cannot redirect SignTool discovery.
- [x] A test proves ACL/volume failures, NULL/defaulted DACLs, untrusted owners, unsupported
      ACEs, and hard links produce `CAPABILITY_UNAVAILABLE`.
- [x] A test proves symlinks, junctions, mount points, and unknown reparse points are
      rejected by the classification and discovery paths.
- [x] A test proves `SIGNTOOL` remains false until publisher identity is verified and that
      the host verifier is never constructed while Increment 2 is blocked.
- [x] A test proves the child environment excludes `PATH`/`SIGNTOOL_*`/project variables and
      the working directory is neutral.
- [ ] Windows-native validation confirms ACL inspection, junction/mount-point rejection,
      and publisher identity on a real SDK installation. **Outstanding.**
- [x] Code review confirms `shell=True`, `eval`, `exec`, `pickle.load`, and target `import` are absent or justified.
- [x] Documentation states the limitations above without overclaiming.

See [TEST_STRATEGY.md](TEST_STRATEGY.md) for the test design. The Phase 8 review maps each
criterion to evidence and records the residual risks in
[security/PHASE_8_SECURITY_REVIEW.md](security/PHASE_8_SECURITY_REVIEW.md).
