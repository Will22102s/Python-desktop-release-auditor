# Security Model — Python Desktop Release Doctor

- **Status:** Phase 0 baseline (authoritative for security boundaries)
- **Version:** 0.1
- **Date:** 2026-11-30
- **Related:** [ARCHITECTURE.md](ARCHITECTURE.md), [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [TEST_STRATEGY.md](TEST_STRATEGY.md), [ADR-0003](adr/ADR-0003-static-inspection-by-default.md)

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

### 4.3 Symlinks and junctions

- Symlinks are **not followed** during traversal. A symlink entry is reported as `SKIPPED` with a detail, and may produce an `ART`/`SEC` observation.
- Windows junctions/reparse points are treated like symlinks.
- The explicit project root itself may be a symlink supplied by the user; it is resolved once and then treated as the boundary.
- Hardlinks are read only if their path is inside the root; the tool does not attempt inode-level secret detection.

### 4.4 Default exclusions

Not traversed by default:
`.git`, `.hg`, `.svn`, `.venv`, `venv`, `env`, `node_modules`, `__pycache__`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.tox`, `.nox`, `site-packages`, `build`, `dist` (unless explicitly provided as artifact), `.idea`, `.vscode`.

Users may override exclusions; doing so increases scan cost and should be logged.

### 4.5 Limits (defaults)

| Limit | Default | Behavior when exceeded |
|---|---:|---|
| Max file size read | 5 MiB | `SKIPPED` (oversize) or `ERROR`; never truncated silently |
| Max total bytes read | 512 MiB | Abort module with `ERROR` |
| Max files traversed | 50,000 | Abort module with `ERROR` |
| Max directory depth | 32 | Skip deeper entries with detail |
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

- Parse errors become `CheckResult.status=ERROR` with `SYS-003`, not exceptions.
- Permission denied becomes `ERROR` with the file path and a short reason.
- Undecodable text is read with a documented fallback (`utf-8`, `errors="replace"`) and marked in evidence.
- Binary files are never decoded as text; only known formats are parsed.
- A module must not retry aggressively; one retry at most for transient OS errors.

### 4.7 Archives

- Archives are **listed, not extracted**.
- Supported: ZIP, TAR (including `.tar.gz`), and PyInstaller archive listing where a safe reader exists.
- Entry count, per-entry uncompressed size, and total uncompressed size are bounded.
- Entries with absolute paths, `..` traversal, or drive letters are rejected and reported.
- Encrypted archives are skipped with a reason.
- MSI is treated as an opaque binary unless `MSITOOLS` is available; even then, only read/query operations are allowed.
- Archive contents are not executed, imported, or written to disk.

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

---

## 6. External tool invocation

Only two categories of subprocess are permitted in V1:

1. **Authenticode verification** via `signtool.exe verify /pa /all <file>` or an equivalent WinVerifyTrust call.
2. **Read-only archive/MSI listing** via `7z l`, `msiinfo`, or equivalent, only when the capability is present.

Controls:
- `shell=False`; argument arrays; no string interpolation of untrusted paths into a shell.
- Resolve the executable from a fixed allowlist, not `PATH` alone; record its resolved path.
- Set a minimal environment and working directory.
- Enforce a hard timeout and output cap.
- Never pass signing keys, passwords, or environment secrets.
- Treat tool output as untrusted text; parse only expected fields.
- A missing tool ⇒ `SKIPPED`/`CAPABILITY_UNAVAILABLE`, never a synthetic pass.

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

---

## 10. Known security limitations

1. **TOCTOU.** A file can change between the check and the read. The tool reads each file once and documents the limitation.
2. **Parser bugs.** `ast`, `tomllib`, `configparser`, and custom parsers can have bugs. Malformed input is bounded but not formally verified.
3. **Zip bombs.** Entry sizes are bounded, but compression-ratio attacks against listing code remain possible; extraction is never performed.
4. **Decompression in artifacts.** PyInstaller one-file archives may contain compressed data; the tool does not extract them in V1.
5. **Signature verification trust.** SignTool/WinVerifyTrust results depend on the host's certificate store and network/time configuration.
6. **Secret detection is probabilistic.** A missed secret is possible; redaction prevents the tool from becoming a leak vector but does not guarantee detection.
7. **No sandbox.** Subprocesses and parsers run with the user's privileges.
8. **Symlink races.** Atomic replacement between `lstat` and `open` is not fully preventable in portable Python.
9. **Memory exhaustion.** Python objects for large ASTs or TOML documents can consume significant memory; limits reduce but do not eliminate risk.
10. **Windows-specific behavior.** Authenticode, installer semantics, and SmartScreen cannot be fully validated on non-Windows hosts.
11. **Custom build backends.** The tool cannot safely understand arbitrary code; it reports detection and unsupported status.
12. **No malware analysis.** The tool does not determine whether an artifact is malicious.

---

## 11. Security acceptance criteria

A release is not acceptable unless:

- [ ] A test proves target modules are never imported during a static audit.
- [ ] A test proves `.spec` files are parsed, not executed (sentinel side effect absent).
- [ ] A test proves secrets are redacted in JSON, Markdown, logs, and errors.
- [ ] A test proves symlinks outside the root are not read.
- [ ] A test proves oversized/zip-bomb inputs are bounded.
- [ ] A test proves malformed metadata produces `ERROR`, not a crash or `PASSED`.
- [ ] A test proves missing capabilities produce `SKIPPED`, not `PASSED`.
- [ ] A test proves `doctor audit` never launches an executable.
- [ ] Code review confirms `shell=True`, `eval`, `exec`, `pickle.load`, and target `import` are absent or justified.
- [ ] Documentation states the limitations above without overclaiming.

See [TEST_STRATEGY.md](TEST_STRATEGY.md) for the test design.
