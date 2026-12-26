#!/usr/bin/env python3
"""Windows Git Bash cache-containment diagnostic (revision 2, read-only).

Why this exists
---------------
On Windows CI, ``test_posix_bootstrap_rejects_a_cache_inside_the_project`` and
``test_posix_bootstrap_rejects_a_cache_inside_a_project_under_home`` expect the
POSIX bootstrap to exit 18 but received 0. Linux experiments have not reproduced
the failure. This diagnostic measures the actual environment and path-comparison
operands so the cause can be established on the affected Windows runner.

What it does
------------
For each of the eight scenarios (project outside or under HOME x native profile
variables present or removed x working directory delivered through
``subprocess cwd=`` or through ``cd`` inside Bash) it

1. builds the environment with the repository's own harness functions,
2. extracts the bootstrap exactly as the tests do (``_bootstrap_script()``),
3. runs it twice in its documented ``AUDITOR_PREFLIGHT`` mode (no network, no
   clone, no cache written): once unmodified and once as an *instrumented copy*,
4. classifies the production result strictly as ACCEPTED, REJECTED or
   DIAGNOSTIC_ERROR,
5. reports an ``outcome`` (EXPECTED_REJECTION, OTHER_REJECTION, ACCEPTED or
   DIAGNOSTIC_ERROR) kept separate from the raw cache decision
   (``classification``) and from process health (``process_status``),
6. records the real operands handed to ``path_within`` and every
   ``canonical_path`` call, plus the Git/MSYS environment as seen from inside Bash.

Instrumentation (read this before trusting a number)
----------------------------------------------------
The instrumented copy is made in memory from the extracted script. Production
source (SKILL.md) and the test files are never modified. The copy differs from
the original only by lines carrying the marker ``# __AUDITOR_DIAG__``:

* ``canonical_path`` and ``path_within`` are renamed to ``__diag_orig_*`` and
  replaced by thin wrappers that call the original, print their arguments and
  result to stderr, and return the original status and stdout unchanged;
* four probe lines are inserted before/after exact, uniquely matched source
  lines. Every anchor is verified to occur exactly once; otherwise the whole
  instrumentation is refused (reported as DIAGNOSTIC_ERROR) instead of guessed.

Each scenario also compares the instrumented run to the unmodified run
(``instrumentation_equivalent``). If they differ, the scenario is a
DIAGNOSTIC_ERROR and no operand evidence from it should be trusted.

Limits: preflight evaluates ``resolve_cache_home`` (the call at the top level of
the bootstrap that sets ``AUDITOR_CACHE_OK``); the real run then gates on
``[ "$AUDITOR_CACHE_OK" -eq 1 ] || fail 18``. Reaching that gate does not require
the network. The full clone path is intentionally not exercised here.

Usage (repository root; dev dependencies installed as in CI)
-----------------------------------------------------------
    python diagnose_git_bash_cache_containment.py --repo . --out "%RUNNER_TEMP%\\diag.json"
    python diagnose_git_bash_cache_containment.py --repo . --expect-commit accb333 --stop-on-mismatch
    python diagnose_git_bash_cache_containment.py --repo . --self-test

Output goes only to ``--out`` (default: ``$RUNNER_TEMP`` or the system temp
directory), never into the repository. The script exits 0 after a diagnostic
run (it is not a test), 1 if ``--self-test`` fails, 2 on usage/safety errors.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import getpass
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

MARKER = "# __AUDITOR_DIAG__"
SCRIPT_REVISION = "3"

ACCEPTED = "ACCEPTED"
REJECTED = "REJECTED"
DIAGNOSTIC_ERROR = "DIAGNOSTIC_ERROR"
# Verdicts (``outcome``); ACCEPTED and DIAGNOSTIC_ERROR are shared with the raw decision.
EXPECTED_REJECTION = "EXPECTED_REJECTION"
OTHER_REJECTION = "OTHER_REJECTION"
# Process health (``process_status``).
PROCESS_OK = "EXPECTED_SUCCESS"
PROCESS_NONZERO = "UNEXPECTED_NONZERO_EXIT"
PROCESS_FAILED = "EXECUTION_FAILURE"
PROCESS_UNKNOWN = "UNKNOWN"

# --------------------------------------------------------------------------------------
# Bash probe: identifies Git/MSYS from INSIDE Bash. Runs before the bootstrap starts,
# in the same process. Lines are ``ENV|key|value``; nothing here changes state.
# --------------------------------------------------------------------------------------
PROBE = r"""
__env() { printf 'ENV|%s|%s\n' "$1" "${2//$'\n'/\\n}" >&2 || :; }
__env pwd "$(pwd 2>&1)"
__env pwd_P "$(pwd -P 2>&1)"
__env PWD "${PWD-<unset>}"
__env HOME "${HOME-<unset>}"
__env XDG_CACHE_HOME "${XDG_CACHE_HOME-<unset>}"
__env USERPROFILE "${USERPROFILE-<unset>}"
__env HOMEDRIVE "${HOMEDRIVE-<unset>}"
__env HOMEPATH "${HOMEPATH-<unset>}"
__env MSYSTEM "${MSYSTEM-<unset>}"
__env OSTYPE "${OSTYPE-<unset>}"
__env bash_version "${BASH_VERSION-?}"
__env login_shell "$(shopt -q login_shell && echo yes || echo no)"
__env uname "$(uname -srm 2>&1)"
__env command_v_git "$(command -v git 2>&1 || echo none)"
__env type_a_git "$(type -a git 2>&1 | tr '\n' ';')"
__env git_version "$(git --version 2>&1 | head -n 1)"
__env cygpath_version "$(cygpath --version 2>&1 | head -n 1)"
__env cygpath_w_PWD "$(cygpath -w "$PWD" 2>&1 || echo n/a)"
unset -f __env
"""

# --------------------------------------------------------------------------------------
# Instrumentation of the extracted bootstrap text (in memory only).
# --------------------------------------------------------------------------------------
_DEF_CANONICAL = re.compile(r"^canonical_path\(\) \{$", re.M)
_DEF_PATH_WITHIN = re.compile(r"^path_within\(\) \{$", re.M)
_DEF_RESOLVE = re.compile(r"^resolve_cache_home\(\) \{$", re.M)

# Exact source lines (verified against SKILL.md at accb333). Each must match once.
_LINE_CWD_CANON = '  if cwd="$(canonical_path "$cwd")"; then :; else cwd="${PWD:-/}"; fi'
_LINE_COMPARE = '  if path_within "$cache" "$cwd"; then'
_LINE_HOME_EQ = '        if [ "$cwd" = "$canonical_home" ]; then'
_LINE_RESOLVE_CALL = "resolve_cache_home || true"

_WRAPPERS = r"""__diag_rec() {
  local __kind="$1" __key __val
  shift
  printf 'DIAG|@|%s\n' "$__kind" >&2 || :
  while [ "$#" -ge 2 ]; do
    __key="$1"
    __val="$2"
    shift 2
    __val="${__val//$'\n'/\\n}"
    printf 'DIAG|%s|%s\n' "$__key" "$__val" >&2 || :
  done
}
canonical_path() {
  local __out __rc
  __out="$(__diag_orig_canonical_path "$@")" && __rc=0 || __rc=$?
  __diag_rec canonical_path input "${1-}" output "$__out" rc "$__rc"
  if [ "$__rc" -eq 0 ]; then printf '%s\n' "$__out"; fi
  return "$__rc"
}
path_within() {
  local __rc
  __diag_orig_path_within "$@" && __rc=0 || __rc=$?
  __diag_rec path_within child "${1-}" base "${2-}" rc "$__rc"
  return "$__rc"
}"""

_PROBE_CWD_ORIGINAL = (
    '  __diag_rec cwd_original cwd_raw "${cwd-}" PWD "${PWD-}" '
    'pwd_P "$(pwd -P 2>&1)" pwd_L "$(pwd 2>&1)"'
)
_PROBE_PRE_COMPARE = (
    '  __diag_rec pre_comparison xdg "${xdg-}" home "${home-}" base "${base-}" '
    'resolved "${resolved-}" cache "${cache-}" cwd "${cwd-}" PWD "${PWD-}" '
    'AUDITOR_CWD "${AUDITOR_CWD-<unset>}"'
)
_PROBE_HOME_EQ = (
    '        __diag_rec home_special_case cwd "${cwd-}" canonical_home "${canonical_home-}" '
    'equal "$([ "${cwd-}" = "${canonical_home-}" ] && echo 1 || echo 0)"'
)
_PROBE_POST_RESOLVE = (
    "__diag_rec post_resolve "
    'AUDITOR_CACHE_OK "${AUDITOR_CACHE_OK-}" AUDITOR_CACHE_SOURCE "${AUDITOR_CACHE_SOURCE-}" '
    'AUDITOR_CACHE_DETAIL "${AUDITOR_CACHE_DETAIL-}" AUDITOR_CWD "${AUDITOR_CWD-<unset>}" '
    'AUDITOR_HOME "${AUDITOR_HOME-}"'
)


class InstrumentationError(Exception):
    """An anchor was missing or ambiguous; the script must not be instrumented."""


def _only_one_re(text: str, pattern: re.Pattern[str], label: str) -> None:
    count = len(pattern.findall(text))
    if count != 1:
        raise InstrumentationError(f"anchor {label!r} matched {count} times (need exactly 1)")


def _tag(lines: str) -> str:
    return "\n".join(f"{line}  {MARKER}" for line in lines.split("\n"))


def _insert_at_line(lines: list[str], anchor: str, label: str, probe: str, *, after: bool = False) -> list[str]:
    """Insert ``probe`` before (or after) the single line equal to ``anchor``.

    Matching is by whole-line equality, so adjacent duplicates are counted correctly.
    """
    hits = [index for index, line in enumerate(lines) if line == anchor]
    if len(hits) != 1:
        raise InstrumentationError(f"anchor {label!r} matched {len(hits)} lines (need exactly 1)")
    position = hits[0] + (1 if after else 0)
    return lines[:position] + _tag(probe).split("\n") + lines[position:]


def instrument(script: str) -> str:
    """Return a diagnostic copy of ``script``. Raises InstrumentationError if unsafe."""
    _only_one_re(script, _DEF_CANONICAL, "def canonical_path")
    _only_one_re(script, _DEF_PATH_WITHIN, "def path_within")
    _only_one_re(script, _DEF_RESOLVE, "def resolve_cache_home")
    out = _DEF_CANONICAL.sub(f"__diag_orig_canonical_path() {{  {MARKER}", script)
    out = _DEF_PATH_WITHIN.sub(f"__diag_orig_path_within() {{  {MARKER}", out)
    out = _DEF_RESOLVE.sub(lambda _m: _tag(_WRAPPERS) + "\nresolve_cache_home() {", out)
    lines = out.split("\n")
    lines = _insert_at_line(lines, _LINE_CWD_CANON, "cwd canonicalisation", _PROBE_CWD_ORIGINAL)
    lines = _insert_at_line(lines, _LINE_COMPARE, "path_within comparison", _PROBE_PRE_COMPARE)
    lines = _insert_at_line(lines, _LINE_HOME_EQ, "HOME special case", _PROBE_HOME_EQ)
    lines = _insert_at_line(lines, _LINE_RESOLVE_CALL, "resolve_cache_home call", _PROBE_POST_RESOLVE, after=True)
    return "\n".join(lines)


def strip_instrumentation(instrumented: str) -> str:
    """Invert :func:`instrument`; used to prove the copy only *adds* diagnostic lines."""
    kept: list[str] = []
    for line in instrumented.split("\n"):
        if line.endswith(MARKER):
            if line.startswith("__diag_orig_canonical_path() {"):
                kept.append("canonical_path() {")
            elif line.startswith("__diag_orig_path_within() {"):
                kept.append("path_within() {")
            continue
        kept.append(line)
    return "\n".join(kept)


# --------------------------------------------------------------------------------------
# Result parsing and classification (strict: missing evidence is never a decision)
# --------------------------------------------------------------------------------------
def parse_preflight(stdout: str) -> tuple[dict[str, Any] | None, str | None]:
    """Return ``(cache_object, error)``; exactly one of them is None."""
    start = stdout.find("{")
    if start == -1:
        return None, "no JSON object in stdout"
    try:
        document, _end = json.JSONDecoder().raw_decode(stdout[start:])
    except json.JSONDecodeError as error:
        return None, f"malformed JSON: {error}"
    if not isinstance(document, dict):
        return None, f"top-level JSON is {type(document).__name__}, not an object"
    cache = document.get("cache")
    if not isinstance(cache, dict):
        return None, "JSON has no 'cache' object"
    if not isinstance(cache.get("valid"), bool):
        return None, f"cache.valid is {cache.get('valid')!r}, not a boolean"
    return cache, None


def classify(stdout: str, returncode: int | None, execution_error: str | None) -> dict[str, Any]:
    """Strict three-way classification of one production preflight result."""
    if execution_error:
        return {
            "classification": DIAGNOSTIC_ERROR,
            "parse_error": None,
            "execution_error": execution_error,
            "cache": None,
        }
    cache, error = parse_preflight(stdout)
    if cache is None:
        return {
            "classification": DIAGNOSTIC_ERROR,
            "parse_error": error,
            "execution_error": None,
            "cache": None,
        }
    document, _end = json.JSONDecoder().raw_decode(stdout[stdout.find("{") :])
    return {
        "classification": ACCEPTED if cache["valid"] else REJECTED,
        "parse_error": None,
        "execution_error": None,
        "cache": cache,
        "expected_failure_code": document.get("expected_failure_code"),
        "returncode": returncode,
    }


def parse_diag(stderr: str) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Split stderr into ``ENV|k|v`` facts and ``DIAG`` records (grouped by ``@`` marker)."""
    env: dict[str, str] = {}
    records: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw in stderr.splitlines():
        line = raw.rstrip("\r")
        if line.startswith("ENV|"):
            _tag_, _, rest = line.partition("|")
            key, _, value = rest.partition("|")
            env[key] = value
        elif line.startswith("DIAG|@|"):
            current = {"kind": line[len("DIAG|@|") :]}
            records.append(current)
        elif line.startswith("DIAG|") and current is not None:
            _tag_, _, rest = line.partition("|")
            key, _, value = rest.partition("|")
            current[key] = value
    return env, records


def explain(
    classification: str,
    cache: dict[str, Any] | None,
    records: list[dict[str, Any]],
    requested_cwd_posix: str,
) -> dict[str, Any]:
    """Derive the reason from the operands the production code really used."""
    pre = [r for r in records if r["kind"] == "pre_comparison"]
    within = [r for r in records if r["kind"] == "path_within" and r.get("child") == (pre[-1].get("cache") if pre else None)]
    home_eq = [r for r in records if r["kind"] == "home_special_case"]
    info: dict[str, Any] = {"evidence_complete": bool(pre and within)}
    if not pre:
        info["reason"] = (
            "no pre-comparison record: the code path did not reach the containment "
            "comparison (an earlier check returned) or instrumentation did not fire"
        )
        if cache is not None:
            info["production_detail"] = cache.get("detail")
        return info
    operands = pre[-1]
    cache_path, cwd = operands.get("cache", ""), operands.get("cwd", "")
    info["operands"] = {k: operands.get(k) for k in ("xdg", "home", "base", "resolved", "cache", "cwd", "PWD", "AUDITOR_CWD")}
    info["path_within_rc"] = within[-1].get("rc") if within else None
    info["cwd_equals_requested_exact"] = cwd == requested_cwd_posix
    info["cwd_equals_requested_casefold"] = cwd.casefold() == requested_cwd_posix.casefold()
    info["cache_lexically_within_cwd_exact"] = cache_path == cwd or cache_path.startswith(cwd.rstrip("/") + "/")
    info["cache_lexically_within_cwd_casefold"] = cache_path.casefold() == cwd.casefold() or cache_path.casefold().startswith(
        cwd.rstrip("/").casefold() + "/"
    )
    original = [r for r in records if r["kind"] == "cwd_original"]
    if original:
        failed = [
            r
            for r in records
            if r["kind"] == "canonical_path" and r.get("input") == original[-1].get("cwd_raw") and r.get("rc") != "0"
        ]
        info["cwd_canonicalisation_failed_fell_back_to_PWD"] = bool(failed)
    if classification == ACCEPTED:
        if info["path_within_rc"] not in (None, "0"):
            if info["cache_lexically_within_cwd_casefold"] and not info["cache_lexically_within_cwd_exact"]:
                info["reason"] = "operands differ only in letter case, so the case-sensitive string comparison fails"
            elif not info["cwd_equals_requested_casefold"]:
                info["reason"] = "the working directory Bash resolved is not the requested project directory"
            else:
                info["reason"] = "cache operand is not under the canonical working directory (see operands)"
        elif home_eq and home_eq[-1].get("equal") == "1":
            info["reason"] = "allowed special case: canonical working directory equals canonical HOME"
        else:
            info["reason"] = "path_within reported containment but no rejection followed; inspect operands"
    elif classification == REJECTED:
        detail = (cache or {}).get("detail", "") or ""
        info["reason"] = detail or "rejected without detail"
    return info


# --------------------------------------------------------------------------------------
# Verdict: process health and verification of the expected containment rejection
# --------------------------------------------------------------------------------------
def process_status(returncode: Any, execution_error: str | None, cd_failed: bool = False) -> str:
    """Health of the diagnostic process, independent of the cache decision.

    Rules taken from the inspected source: the bootstrap's preflight branch is
    ``emit_preflight`` followed by ``exit 0`` for a valid AND an invalid cache, so 0 is
    the only expected status. The production ``fail 18`` comes after that branch and is
    never reached in preflight mode, so no "expected rejection exit" exists here.
    ``_run_bootstrap`` uses ``subprocess.run`` without ``check`` and with a timeout,
    so a timeout or launch failure arrives as an execution error.
    """
    if execution_error or cd_failed:
        return PROCESS_FAILED
    if isinstance(returncode, bool) or not isinstance(returncode, int):
        return PROCESS_UNKNOWN
    return PROCESS_OK if returncode == 0 else PROCESS_NONZERO


def containment_detail_template(script: str) -> str | None:
    """Return the detail text the source assigns on the containment-rejection branch."""
    lines = script.split("\n")
    hits = [index for index, line in enumerate(lines) if line == _LINE_COMPARE]
    if len(hits) != 1:
        return None
    for line in lines[hits[0] + 1 :]:
        match = re.match(r'^\s*AUDITOR_CACHE_DETAIL="([^"]*)"$', line)
        if match:
            return match.group(1)
        if line == "  fi":  # end of the comparison block
            break
    return None


def render_detail(template: str | None, cache_operand: str) -> str | None:
    """Fill the source template the way Bash and ``clean_text`` would."""
    if template is None:
        return None
    pieces = template.split("$cache")
    if any("$" in piece for piece in pieces):
        return None  # the source uses a variable this diagnostic does not know
    text = cache_operand.join(pieces)
    text = re.sub(r"[\n\r\t]", " ", text)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)


def assess(
    result: dict[str, Any],
    records: list[dict[str, Any]],
    template: str | None,
    is_project: Callable[[str], bool | None],
    process: str,
    equivalent: bool | None,
) -> dict[str, Any]:
    """Turn the raw decision plus evidence into an ``outcome``.

    ``classification`` (the raw decision) is never altered. EXPECTED_REJECTION requires
    every check below; anything contradictory or unprovable is DIAGNOSTIC_ERROR.
    """
    checks: dict[str, bool | None] = {}

    def verdict(outcome: str, why: str, stage: str | None = None) -> dict[str, Any]:
        return {"outcome": outcome, "outcome_reason": why, "rejection_stage": stage, "verification": checks}

    decision = result["classification"]
    if decision == DIAGNOSTIC_ERROR:
        why = result.get("execution_error") or result.get("parse_error") or "unknown"
        return verdict(DIAGNOSTIC_ERROR, f"no usable production result: {why}")
    checks["process_healthy"] = process == PROCESS_OK
    if process != PROCESS_OK:
        return verdict(DIAGNOSTIC_ERROR, f"cache decision parsed ({decision}) but process status is {process}")
    checks["instrumentation_equivalent"] = equivalent is True
    if equivalent is not True:
        return verdict(DIAGNOSTIC_ERROR, "instrumented and unmodified runs do not agree")

    post = [r for r in records if r["kind"] == "post_resolve"]
    checks["instrumentation_fired"] = bool(post)
    if not post:
        return verdict(DIAGNOSTIC_ERROR, "no post-resolve record; instrumentation did not fire")
    expected_flag = "1" if decision == ACCEPTED else "0"
    checks["shell_state_matches_json"] = post[-1].get("AUDITOR_CACHE_OK") == expected_flag
    if not checks["shell_state_matches_json"]:
        return verdict(DIAGNOSTIC_ERROR, "AUDITOR_CACHE_OK in Bash disagrees with the preflight JSON")
    if decision == ACCEPTED:
        return verdict(ACCEPTED, "production resolver accepted the cache")

    detail = (result.get("cache") or {}).get("detail", "")
    checks["expected_failure_code_is_18"] = result.get("expected_failure_code") == 18
    if not checks["expected_failure_code_is_18"]:
        return verdict(DIAGNOSTIC_ERROR, "rejected cache but expected_failure_code is not 18")

    pre = [r for r in records if r["kind"] == "pre_comparison"]
    within = [r for r in records if r["kind"] == "path_within"]
    prefix = template.split("$")[0] if template else None
    checks["path_within_recorded"] = bool(pre and within)
    if not pre:
        if within or (prefix and detail.startswith(prefix)):
            return verdict(DIAGNOSTIC_ERROR, "containment evidence is inconsistent (no operands recorded)")
        return verdict(OTHER_REJECTION, f"rejected before the containment comparison: {detail}", "before_containment_comparison")
    if not within:
        return verdict(DIAGNOSTIC_ERROR, "operands recorded but path_within was not invoked")

    operands, call = pre[-1], within[-1]
    checks["child_is_canonical_cache_operand"] = call.get("child") == operands.get("cache")
    checks["base_is_canonical_cwd_operand"] = call.get("base") == operands.get("cwd")
    if not (checks["child_is_canonical_cache_operand"] and checks["base_is_canonical_cwd_operand"]):
        return verdict(DIAGNOSTIC_ERROR, "path_within arguments differ from the canonical operands")

    home = [r for r in records if r["kind"] == "home_special_case"]
    allowed = bool(home and home[-1].get("equal") == "1")
    took_branch = call.get("rc") == "0" and not allowed
    expected_detail = render_detail(template, operands.get("cache", ""))
    detail_matches = expected_detail is not None and detail == expected_detail
    checks["resolver_took_containment_branch"] = took_branch
    checks["detail_matches_source_template"] = detail_matches
    if not took_branch:
        if detail_matches:
            return verdict(DIAGNOSTIC_ERROR, "containment detail present although the branch was not taken")
        return verdict(OTHER_REJECTION, f"rejected after the containment comparison: {detail}", "after_containment_comparison")
    if not detail_matches:
        return verdict(DIAGNOSTIC_ERROR, "containment branch taken but the detail does not match the source")

    same = is_project(operands.get("cwd", ""))
    checks["cwd_is_the_inspected_project"] = same
    if same is None:
        return verdict(DIAGNOSTIC_ERROR, "could not verify that the working directory is the project")
    if not same:
        return verdict(
            OTHER_REJECTION,
            f"containment rejection against a directory that is not the project: {operands.get('cwd')}",
            "containment_in_a_different_directory",
        )
    return verdict(EXPECTED_REJECTION, "cache rejected because it is inside the inspected project", "containment")


# --------------------------------------------------------------------------------------
# Helpers: quoting, redaction, exception-safe patching, provenance
# --------------------------------------------------------------------------------------
def bash_quote(value: str) -> str:
    """Quote ``value`` for Bash using single quotes only (handles ``'`` safely)."""
    return "'" + value.replace("'", "'\\''") + "'"


@contextlib.contextmanager
def patched_attribute(target: Any, name: str, value: Any) -> Iterator[None]:
    """Temporarily replace ``target.name``; always restores, even on exceptions."""
    original = getattr(target, name)
    setattr(target, name, value)
    try:
        yield
    finally:
        setattr(target, name, original)


class Redactor:
    """Replace the local account name in output (case-insensitive); keeps lengths out."""

    def __init__(self, enabled: bool) -> None:
        names = {getpass.getuser(), os.environ.get("USERNAME", ""), os.environ.get("USER", "")}
        names.discard("")
        self.patterns = (
            [
                re.compile(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", re.I)
                for name in sorted(names, key=len, reverse=True)
            ]
            if enabled
            else []
        )

    def text(self, value: str) -> str:
        for pattern in self.patterns:
            value = pattern.sub("<user>", value)
        return value

    def obj(self, value: Any) -> Any:
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, list):
            return [self.obj(item) for item in value]
        if isinstance(value, dict):
            return {self.text(str(key)): self.obj(item) for key, item in value.items()}
        return value


def _run(command: list[str], cwd: Path | None = None) -> tuple[int, str]:
    try:
        done = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, timeout=60, check=False
        )
    except (OSError, subprocess.SubprocessError) as error:
        return 127, f"unavailable: {error}"
    return done.returncode, (done.stdout or done.stderr).strip()


def provenance(repo: Path, expect: str | None) -> dict[str, Any]:
    def git(*args: str) -> str:
        code, out = _run(["git", *args], cwd=repo)
        return out if code == 0 else f"unavailable ({code})"

    head = git("rev-parse", "HEAD")
    parents = git("rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
    pr_head = pr_base = None
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if event_path and Path(event_path).is_file():
        try:
            event = json.loads(Path(event_path).read_text(encoding="utf-8"))
            pr_head = event.get("pull_request", {}).get("head", {}).get("sha")
            pr_base = event.get("pull_request", {}).get("base", {}).get("sha")
        except (OSError, ValueError):
            pass
    status = git("status", "--porcelain")
    dirty_lines = [line for line in status.splitlines() if line.strip()] if "unavailable" not in status else []
    info: dict[str, Any] = {
        "head": head,
        "head_parents": parents,
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "working_tree": "dirty" if dirty_lines else ("clean" if "unavailable" not in status else "unknown"),
        "changed_paths": [line[3:] for line in dirty_lines[:20]],
        "shallow_clone": git("rev-parse", "--is-shallow-repository"),
        "github_pr_head_sha": pr_head,
        "github_pr_base_sha": pr_base,
        "github_sha": os.environ.get("GITHUB_SHA"),
        "github_ref": os.environ.get("GITHUB_REF"),
        # CRLF is normalised so a Windows checkout reports the same hash as the published file.
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        "script_revision": SCRIPT_REVISION,
        "utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
    }
    if expect:
        candidates = [head, *parents, *([pr_head] if pr_head else [])]
        matches = [c for c in candidates if c and not c.startswith("unavailable") and c.startswith(expect)]
        if not matches:
            hint = " (shallow clone hides parents: check out with fetch-depth: 2)" if info["shallow_clone"] == "true" else ""
            info["expected_commit_check"] = f"MISMATCH: {expect} is neither HEAD nor a parent{hint}"
        elif matches[0] == head:
            info["expected_commit_check"] = "OK: HEAD matches"
        else:
            info["expected_commit_check"] = (
                "OK: HEAD is a PR merge commit and the expected commit is one of its parents "
                "or the pull request head recorded in the Actions event (Actions tests the merge)"
            )
    return info


def environment_info(harness: Any) -> dict[str, Any]:
    windows: dict[str, Any] = {}
    if hasattr(sys, "getwindowsversion"):
        version = sys.getwindowsversion()
        windows = {"major": version.major, "minor": version.minor, "build": version.build}
    keys = ("ImageOS", "ImageVersion", "RUNNER_OS", "RUNNER_ARCH", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
    return {
        "scope": "PARENT PROCESS (native Python); values from inside Bash are under 'inside_bash'",
        "platform": platform.platform(),
        "windows_version": windows,
        "python": sys.version.split()[0],
        "bash_executable": harness.BASH,
        "bash_version_parent_view": _run([harness.BASH, "--version"])[1].splitlines()[0:1],
        "git_version_parent_view": _run(["git", "--version"])[1],
        "runner": {key: os.environ.get(key) for key in keys},
    }


# --------------------------------------------------------------------------------------
# Harness access and scenario execution
# --------------------------------------------------------------------------------------
def load_harness(repo: Path, bash: str | None) -> Any:
    src = str(repo / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    path = repo / "tests" / "integration" / "test_skill_bootstrap.py"
    spec = importlib.util.spec_from_file_location("bootstrap_harness", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["bootstrap_harness"] = module
    spec.loader.exec_module(module)
    if bash:
        module.BASH = bash
    return module


def _execute(harness: Any, script: str, home: Path, cwd: Path | None, prelude: str, xdg: Path) -> dict[str, Any]:
    try:
        done = harness._run_bootstrap(
            script,
            home,
            cwd=cwd,
            prelude=prelude,
            env_overrides={"XDG_CACHE_HOME": str(xdg), "AUDITOR_PREFLIGHT": "1"},
        )
    except Exception as error:  # noqa: BLE001 - any harness failure is evidence, not a verdict
        return {"execution_error": f"{type(error).__name__}: {error}", "stdout": "", "stderr": "", "returncode": None}
    return {"execution_error": None, "stdout": done.stdout, "stderr": done.stderr, "returncode": done.returncode}


def run_scenario(harness: Any, script: str, base: Path, *, under_home: bool, profile: bool, cwd_in_bash: bool) -> dict[str, Any]:
    home = base / "home"
    project = (home / "project") if under_home else (base / "project")
    cache = project / "cache"
    project.mkdir(parents=True, exist_ok=True)
    to_bash = harness._to_bash_path
    requested_cwd = to_bash(str(project))
    prelude = PROBE
    cwd: Path | None = project
    if cwd_in_bash:
        prelude = (
            f"cd -- {bash_quote(requested_cwd)} || {{ printf 'ENV|cd_failed|1\\n' >&2; exit 97; }}\n" + PROBE
        )
        cwd = None
    try:
        instrumented_script, instrumentation_error = instrument(script), None
    except InstrumentationError as error:
        instrumented_script, instrumentation_error = None, str(error)
    replacement = (lambda: {}) if not profile else harness._native_profile_environment
    with patched_attribute(harness, "_native_profile_environment", replacement):
        original = _execute(harness, script, home, cwd, prelude, cache)
        instrumented = (
            _execute(harness, instrumented_script, home, cwd, prelude, cache)
            if instrumented_script is not None
            else None
        )

    result_original = classify(original["stdout"], original["returncode"], original["execution_error"])
    original_env, _ = parse_diag(original["stderr"])
    original_process = process_status(
        original["returncode"], original["execution_error"], original_env.get("cd_failed") == "1"
    )
    entry: dict[str, Any] = {
        "scenario": "project_under_home" if under_home else "project_outside_home",
        "profile_vars": "present" if profile else "removed",
        "cwd_delivery": "cd_in_bash" if cwd_in_bash else "subprocess_cwd",
        "expected": {
            "requested_cwd_in_bash_form": requested_cwd,
            "xdg_cache_home_in_bash_form": to_bash(str(cache)),
            "home_in_bash_form": to_bash(str(home)),
            "production_expectation": EXPECTED_REJECTION,
        },
        "uninstrumented": {
            "classification": result_original["classification"],
            "process_status": original_process,
            "returncode": original["returncode"],
            "parse_error": result_original["parse_error"],
            "execution_error": result_original["execution_error"],
            "cache": result_original["cache"],
        },
    }
    if instrumented is None:
        entry.update(
            classification=result_original["classification"],
            process_status=original_process,
            returncode=original["returncode"],
            outcome=DIAGNOSTIC_ERROR,
            outcome_reason=f"instrumentation refused: {instrumentation_error}",
            rejection_stage=None,
            verification={},
            instrumentation_equivalent=None,
            matches_production_expectation=False,
        )
        return entry

    result = classify(instrumented["stdout"], instrumented["returncode"], instrumented["execution_error"])
    env, records = parse_diag(instrumented["stderr"])
    process = process_status(
        instrumented["returncode"], instrumented["execution_error"], env.get("cd_failed") == "1"
    )
    both_unusable = result_original["classification"] == result["classification"] == DIAGNOSTIC_ERROR
    equivalent: bool | None = None
    if not both_unusable:
        equivalent = (
            result_original["classification"] == result["classification"]
            and original_process == process
            and original["returncode"] == instrumented["returncode"]
            and result_original["cache"] == result["cache"]
            and result_original.get("expected_failure_code") == result.get("expected_failure_code")
        )

    def is_project(posix_path: str) -> bool | None:
        try:
            return os.path.samefile(harness._from_bash_path(posix_path), project)
        except FileNotFoundError:
            return False
        except Exception:  # noqa: BLE001 - conversion failed, so this cannot be verified
            return None

    decision = assess(result, records, containment_detail_template(script), is_project, process, equivalent)
    if env.get("cd_failed") == "1":
        decision.update(outcome=DIAGNOSTIC_ERROR, outcome_reason="cd into the requested directory failed inside Bash")
    entry.update(
        classification=result["classification"],
        process_status=process,
        returncode=instrumented["returncode"],
        parse_error=result["parse_error"],
        execution_error=result["execution_error"],
        instrumentation_equivalent=equivalent,
        expected_failure_code=result.get("expected_failure_code"),
        **decision,
        matches_production_expectation=decision["outcome"] == EXPECTED_REJECTION,
        analysis=explain(result["classification"], result["cache"], records, requested_cwd),
        inside_bash=env,
        trace=records,
        stdout_tail=instrumented["stdout"][-600:] if decision["outcome"] != EXPECTED_REJECTION else "",
        stderr_tail=[
            line for line in instrumented["stderr"].splitlines() if not line.startswith(("DIAG|", "ENV|"))
        ][-8:],
    )
    return entry


def run_matrix(harness: Any, script: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="auditor-diag-") as raw:
        index = 0
        for under_home in (False, True):
            for profile in (True, False):
                for cwd_in_bash in (False, True):
                    base = Path(raw).resolve() / f"case{index}"
                    index += 1
                    results.append(
                        run_scenario(harness, script, base, under_home=under_home, profile=profile, cwd_in_bash=cwd_in_bash)
                    )
    return results


def profile_comparison(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    for item in results:
        grouped.setdefault((item["scenario"], item["cwd_delivery"]), {})[item["profile_vars"]] = item
    findings = []
    for (scenario, delivery), pair in grouped.items():
        present, removed = pair.get("present"), pair.get("removed")
        if not present or not removed:
            continue
        operands_p = present.get("analysis", {}).get("operands", {}) or {}
        operands_r = removed.get("analysis", {}).get("operands", {}) or {}
        findings.append(
            {
                "scenario": scenario,
                "cwd_delivery": delivery,
                "present": present["outcome"],
                "removed": removed["outcome"],
                "outcome_differs": present["outcome"] != removed["outcome"],
                "classification_differs": present["classification"] != removed["classification"],
                "canonical_cwd_differs": operands_p.get("cwd") != operands_r.get("cwd"),
            }
        )
    return findings


# --------------------------------------------------------------------------------------
# Self-tests (stdlib only; Bash required for the quoting/instrumentation checks)
# --------------------------------------------------------------------------------------
def self_test(repo: Path | None, bash: str | None) -> int:
    failures: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        print(f"  {'PASS' if condition else 'FAIL'}  {name}{'  -> ' + detail if detail and not condition else ''}")
        if not condition:
            failures.append(name)

    print("result parser / classifier")
    good_true = '{"cache": {"valid": true, "detail": ""}}'
    good_false = '{"cache": {"valid": false, "detail": "x"}}'
    check("valid true -> ACCEPTED", classify(good_true, 0, None)["classification"] == ACCEPTED)
    check("valid false -> REJECTED", classify(good_false, 0, None)["classification"] == REJECTED)
    check("noise before JSON tolerated", classify("hello\n" + good_false, 0, None)["classification"] == REJECTED)
    for label, text in {
        "empty stdout": "",
        "no JSON": "ENGINE_READY (cloned)\n",
        "truncated JSON": '{"cache": {"valid": tr',
        "JSON array": "[1, 2]",
        "missing cache": '{"git": {}}',
        "cache not an object": '{"cache": "yes"}',
        "valid missing": '{"cache": {"detail": "x"}}',
        "valid is string 'true'": '{"cache": {"valid": "true"}}',
        "valid is 1": '{"cache": {"valid": 1}}',
        "valid is null": '{"cache": {"valid": null}}',
    }.items():
        outcome = classify(text, 0, None)["classification"]
        check(f"{label} -> DIAGNOSTIC_ERROR (never ACCEPTED)", outcome == DIAGNOSTIC_ERROR, outcome)
    check(
        "execution error wins over parsable stdout",
        classify(good_true, 0, "OSError: boom")["classification"] == DIAGNOSTIC_ERROR,
    )
    check("non-zero rc with valid JSON keeps rc", classify(good_false, 3, None).get("returncode") == 3)

    print("process status (preflight exits 0 for valid and invalid caches)")
    for label, args, expected in (
        ("rc 0", (0, None), PROCESS_OK),
        ("rc 18 is unexpected in preflight", (18, None), PROCESS_NONZERO),
        ("signal", (-9, None), PROCESS_NONZERO),
        ("timeout/launch error", (None, "TimeoutExpired"), PROCESS_FAILED),
        ("cd failure", (97, None, True), PROCESS_FAILED),
        ("missing return code", (None, None), PROCESS_UNKNOWN),
    ):
        check(label, process_status(*args) == expected, process_status(*args))

    print("verdict logic (synthetic evidence)")
    tmpl = "inside: $cache"
    rejected = {
        "classification": REJECTED,
        "cache": {"valid": False, "detail": "inside: /c/p/cache/a"},
        "expected_failure_code": 18,
    }
    ev = [
        {"kind": "pre_comparison", "cache": "/c/p/cache/a", "cwd": "/c/p"},
        {"kind": "path_within", "child": "/c/p/cache/a", "base": "/c/p", "rc": "0"},
        {"kind": "post_resolve", "AUDITOR_CACHE_OK": "0"},
    ]

    def run_assess(result=rejected, records=ev, project=True, process=PROCESS_OK, equivalent=True):
        return assess(result, records, tmpl, lambda _path: project, process, equivalent)["outcome"]

    def with_record(index: int, **changes: str) -> list[dict[str, Any]]:
        return [{**r, **changes} if i == index else r for i, r in enumerate(ev)]

    check("complete evidence -> EXPECTED_REJECTION", run_assess() == EXPECTED_REJECTION)
    check("child mismatch -> DIAGNOSTIC_ERROR", run_assess(records=with_record(1, child="/c/x")) == DIAGNOSTIC_ERROR)
    check("base mismatch -> DIAGNOSTIC_ERROR", run_assess(records=with_record(1, base="/c/x")) == DIAGNOSTIC_ERROR)
    check("detail mismatch -> DIAGNOSTIC_ERROR", run_assess(result={**rejected, "cache": {"valid": False, "detail": "inside: /elsewhere"}}) == DIAGNOSTIC_ERROR)
    check("not contained, other detail -> OTHER_REJECTION", run_assess(result={**rejected, "cache": {"valid": False, "detail": "not writable"}}, records=with_record(1, rc="1")) == OTHER_REJECTION)
    check("cwd is not the project -> OTHER_REJECTION", run_assess(project=False) == OTHER_REJECTION)
    check("project identity unverifiable -> DIAGNOSTIC_ERROR", run_assess(project=None) == DIAGNOSTIC_ERROR)
    check("rejected before comparison -> OTHER_REJECTION", run_assess(result={**rejected, "cache": {"valid": False, "detail": "must be absolute"}}, records=[ev[2]]) == OTHER_REJECTION)
    check("no instrumentation record -> DIAGNOSTIC_ERROR", run_assess(records=ev[:2]) == DIAGNOSTIC_ERROR)
    check("Bash state disagrees with JSON -> DIAGNOSTIC_ERROR", run_assess(records=with_record(2, AUDITOR_CACHE_OK="1")) == DIAGNOSTIC_ERROR)
    check("expected_failure_code not 18 -> DIAGNOSTIC_ERROR", run_assess(result={**rejected, "expected_failure_code": 11}) == DIAGNOSTIC_ERROR)
    check("valid JSON cannot hide a bad exit", run_assess(process=PROCESS_NONZERO) == DIAGNOSTIC_ERROR)
    check("non-equivalent runs -> DIAGNOSTIC_ERROR", run_assess(equivalent=False) == DIAGNOSTIC_ERROR)
    accepted = {"classification": ACCEPTED, "cache": {"valid": True, "detail": ""}, "expected_failure_code": None}
    check("accepted with healthy process -> ACCEPTED", run_assess(result=accepted, records=with_record(2, AUDITOR_CACHE_OK="1")) == ACCEPTED)

    print("shell quoting")
    # Resolve like the harness does: a bare "bash" on Windows can start the WSL stub in
    # System32, because CreateProcess searches there before PATH.
    bash_exe = bash or shutil.which("bash") or "/bin/bash"
    tricky = ["plain", "with space", "it's", "a'b'c", "$HOME", "`id`", "semi;colon", "amp&ersand", "new\nline", "back\\slash", "*glob*"]
    with tempfile.TemporaryDirectory() as raw:
        for name in tricky:
            target = Path(raw) / name
            try:
                target.mkdir()
            except OSError:
                continue
            (target / "marker.txt").write_text("x")
            # Checks that cd reached exactly this directory without comparing path spellings.
            done = subprocess.run(
                [bash_exe, "-c", f"cd -- {bash_quote(str(target))} && test -f ./marker.txt"],
                capture_output=True,
                text=True,
            )
            check(f"cd survives directory name {name!r}", done.returncode == 0, done.stderr.strip())

    print("exception-safe patching")
    class Holder:
        value = "original"

    holder = Holder()
    try:
        with patched_attribute(holder, "value", "patched"):
            assert holder.value == "patched"
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    check("attribute restored after an exception", holder.value == "original")

    print("redaction")
    user = getpass.getuser()
    check("account name redacted, structure kept", Redactor(True).text(f"/c/Users/{user}/x") == "/c/Users/<user>/x")
    check("redaction can be disabled", Redactor(False).text(f"/c/Users/{user}/x") == f"/c/Users/{user}/x")

    print("operand analysis")
    pre = {"kind": "pre_comparison", "cache": "/c/p/cache/a", "cwd": "/c/p", "xdg": "", "home": "", "base": "", "resolved": "", "PWD": "", "AUDITOR_CWD": ""}
    accepted_case = explain(ACCEPTED, {"valid": True}, [{**pre, "cache": "/c/P/cache/a"}, {"kind": "path_within", "child": "/c/P/cache/a", "base": "/c/p", "rc": "1"}], "/c/p")
    check("case-only operand mismatch is named", "letter case" in accepted_case.get("reason", ""), str(accepted_case.get("reason")))
    accepted_cwd = explain(ACCEPTED, {"valid": True}, [{**pre, "cwd": "/usr"}, {"kind": "path_within", "child": "/c/p/cache/a", "base": "/usr", "rc": "1"}], "/c/p")
    check("moved working directory is named", "not the requested project" in accepted_cwd.get("reason", ""), str(accepted_cwd.get("reason")))
    no_evidence = explain(ACCEPTED, {"valid": True}, [], "/c/p")
    check("missing operand evidence is flagged incomplete", no_evidence["evidence_complete"] is False)

    if repo is not None:
        print("instrumentation against the real bootstrap")
        harness = load_harness(repo, bash)
        script = harness._bootstrap_script()
        instrumented = instrument(script)
        check("instrumentation only adds marked lines and renames two definitions", strip_instrumentation(instrumented) == script)
        expected_template = (
            "The cache path resolves inside the current working directory, which is treated "
            "as the inspected project: $cache"
        )
        check("containment detail template read from source", containment_detail_template(script) == expected_template, str(containment_detail_template(script)))
        check("decision lines are untouched", all(line in instrumented for line in (_LINE_COMPARE, _LINE_CWD_CANON, _LINE_HOME_EQ, _LINE_RESOLVE_CALL)))
        # Bytes, not text: text mode would turn LF into CRLF on Windows.
        syntax = subprocess.run([bash_exe, "-n"], input=instrumented.encode("utf-8"), capture_output=True)
        check("instrumented script passes bash -n", syntax.returncode == 0, syntax.stderr.decode("utf-8", "replace").strip()[:200])
        for needle in (_LINE_COMPARE, "canonical_path() {"):
            broken = script.replace(needle, needle + "\n" + needle, 1) if needle == _LINE_COMPARE else script + "\ncanonical_path() {\n}\n"
            try:
                instrument(broken)
                check(f"ambiguous anchor refused ({needle[:28]!r})", False)
            except InstrumentationError:
                check(f"ambiguous anchor refused ({needle[:28]!r})", True)
        try:
            instrument(script.replace(_LINE_COMPARE, "  if false; then"))
            check("missing anchor refused", False)
        except InstrumentationError:
            check("missing anchor refused", True)
        before = harness._native_profile_environment
        results = run_matrix(harness, script)
        check("harness function restored after the whole matrix", harness._native_profile_environment is before)
        check("eight scenarios generated", len(results) == 8, str(len(results)))
        check("every scenario has a three-way classification", all(r["classification"] in (ACCEPTED, REJECTED, DIAGNOSTIC_ERROR) for r in results))
        check("instrumented run equals unmodified run in every scenario", all(r.get("instrumentation_equivalent") is True for r in results), str([r.get("reason") for r in results if r.get("instrumentation_equivalent") is not True][:2]))
        json.dumps(results)
        check("results are JSON-serialisable", True)
        if os.name != "nt":
            import stat as _stat

            with tempfile.TemporaryDirectory() as raw:
                broken = Path(raw) / "broken-bash"
                broken.write_text("#!/bin/sh\nexit 5\n")
                broken.chmod(broken.stat().st_mode | _stat.S_IXUSR)
                saved = harness.BASH
                try:
                    harness.BASH = str(broken)
                    entry = run_scenario(harness, script, Path(raw) / "c", under_home=False, profile=True, cwd_in_bash=False)
                finally:
                    harness.BASH = saved
            check("a broken bash yields DIAGNOSTIC_ERROR, not ACCEPTED/REJECTED", entry["classification"] == DIAGNOSTIC_ERROR, entry["classification"])
            check("the parse failure and return code are preserved", entry["parse_error"] is not None and entry["returncode"] == 5)
            check("equivalence is not claimed when nothing ran", entry["instrumentation_equivalent"] is None)
            check("broken bash -> outcome DIAGNOSTIC_ERROR, process not healthy", entry["outcome"] == DIAGNOSTIC_ERROR and entry["process_status"] == PROCESS_NONZERO)
            check("an unmodified healthy host yields EXPECTED_REJECTION in all eight", all(r["outcome"] == EXPECTED_REJECTION for r in results), str([(r["outcome"], r["outcome_reason"][:60]) for r in results if r["outcome"] != EXPECTED_REJECTION][:2]))

            def launcher_entry(body: str) -> dict[str, Any]:
                with tempfile.TemporaryDirectory() as raw_dir:
                    fake = Path(raw_dir) / "fake-bash"
                    fake.write_text("#!/bin/sh\n" + body + "\n")
                    fake.chmod(fake.stat().st_mode | _stat.S_IXUSR)
                    saved_bash = harness.BASH
                    try:
                        harness.BASH = str(fake)
                        return run_scenario(harness, script, Path(raw_dir) / "c", under_home=False, profile=True, cwd_in_bash=False)
                    finally:
                        harness.BASH = saved_bash

            late_exit = launcher_entry('/bin/bash "$@"; exit 3')
            check("valid JSON + exit 3: decision kept, process flagged, outcome DIAGNOSTIC_ERROR", (late_exit["classification"], late_exit["process_status"], late_exit["outcome"]) == (REJECTED, PROCESS_NONZERO, DIAGNOSTIC_ERROR), str((late_exit["classification"], late_exit["process_status"], late_exit["outcome"])))
            relative = launcher_entry('XDG_CACHE_HOME=relative; export XDG_CACHE_HOME; exec /bin/bash "$@"')
            check("relative XDG -> OTHER_REJECTION before comparison", (relative["outcome"], relative["rejection_stage"]) == (OTHER_REJECTION, "before_containment_comparison"), str((relative["outcome"], relative["rejection_stage"])))
            root_cwd = launcher_entry('cd /; exec /bin/bash "$@"')
            check("cwd=/ contains the cache but is not the project -> OTHER_REJECTION", (root_cwd["outcome"], root_cwd["rejection_stage"]) == (OTHER_REJECTION, "containment_in_a_different_directory"), str((root_cwd["outcome"], root_cwd["rejection_stage"])))
        else:
            print("  SKIP  broken-bash control (POSIX launcher script; not runnable on Windows)")
    print()
    print("SELF-TEST " + ("FAILED: " + ", ".join(failures) if failures else "PASSED"))
    return 1 if failures else 0


# --------------------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------------------
def default_output() -> Path:
    base = os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()
    return Path(base) / "cache-containment-diagnostic.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Windows Git Bash cache-containment diagnostic (read-only).")
    parser.add_argument("--repo", type=Path, default=Path("."), help="repository root (default: .)")
    parser.add_argument("--bash", default=None, help="override the bash executable used by the harness")
    parser.add_argument("--out", type=Path, default=None, help="JSON output (default: $RUNNER_TEMP or system temp)")
    parser.add_argument("--expect-commit", default=None, help="warn if HEAD (or a merge parent) does not start with this SHA")
    parser.add_argument("--stop-on-mismatch", action="store_true", help="exit 2 instead of warning on a commit mismatch")
    parser.add_argument("--no-redact", action="store_true", help="keep the local account name in the output")
    parser.add_argument("--self-test", action="store_true", help="run the built-in self-tests and exit")
    args = parser.parse_args()
    repo = args.repo.resolve()

    if args.self_test:
        return self_test(repo if (repo / "SKILL.md").is_file() else None, args.bash)

    if not (repo / "SKILL.md").is_file():
        print(f"error: {repo} is not the repository root (SKILL.md not found)", file=sys.stderr)
        return 2
    out = (args.out or default_output()).resolve()
    if out == repo or repo in out.parents:
        print(f"error: refusing to write inside the repository: {out}", file=sys.stderr)
        return 2

    prov = provenance(repo, args.expect_commit)
    print(f"revision under test : {prov['head']}  (parents: {', '.join(p[:8] for p in prov['head_parents']) or '-'})")
    print(f"working tree        : {prov['working_tree']}")
    if prov["working_tree"] == "dirty":
        print(f"WARNING: repository is dirty: {prov['changed_paths']}")
    check_text = prov.get("expected_commit_check")
    if check_text:
        print(f"expected commit     : {check_text}")
        if check_text.startswith("MISMATCH"):
            print("WARNING: this is not the revision you asked for.")
            if args.stop_on_mismatch:
                return 2

    harness = load_harness(repo, args.bash)
    script = harness._bootstrap_script()
    redactor = Redactor(not args.no_redact)
    report: dict[str, Any] = {
        "provenance": prov,
        "environment": environment_info(harness),
        "authority": "WINDOWS RESULTS ARE AUTHORITATIVE ONLY WHEN platform shows Windows; other hosts are simulations",
        "scenarios": run_matrix(harness, script),
    }
    report["profile_variable_comparison"] = profile_comparison(report["scenarios"])
    report = redactor.obj(report)

    print()
    header = f"{'scenario':21s} {'profile':8s} {'cwd via':15s} {'outcome':19s} {'class':17s} {'process':24s} {'equiv':5s}"
    print(header)
    print("-" * len(header))
    for item in report["scenarios"]:
        print(
            f"{item['scenario']:21s} {item['profile_vars']:8s} {item['cwd_delivery']:15s} "
            f"{item['outcome']:19s} {item['classification']:17s} {item['process_status']:24s} "
            f"{str(item.get('instrumentation_equivalent')):5s}"
        )
        if item["outcome"] != EXPECTED_REJECTION:
            print(f"    -> {item['outcome_reason'][:150]}")
    for finding in report["profile_variable_comparison"]:
        if finding["outcome_differs"] or finding["classification_differs"]:
            print(f"PROFILE-VARIABLE EFFECT: {finding}")
    outcomes = (EXPECTED_REJECTION, OTHER_REJECTION, ACCEPTED, DIAGNOSTIC_ERROR)
    counts = {name: sum(1 for s in report["scenarios"] if s["outcome"] == name) for name in outcomes}
    print(f"\nsummary (outcome): {counts}")
    if counts[DIAGNOSTIC_ERROR]:
        print("Some scenarios produced no trustworthy evidence; do not draw conclusions from them.")

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
