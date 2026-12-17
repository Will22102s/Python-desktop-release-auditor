"""Skill provisioning contract (ADR-0024).

These tests execute the Bash bootstrap published in ``SKILL.md`` against temporary Git
remotes and temporary bundles. They cover pinned reuse, offline cache reuse, atomic
staging, pin enforcement, unrelated cache directories, missing Git, unreachable
repositories, missing revisions, bundle discovery, manifest verification, tamper refusal,
fail-closed sanitization, safe temporary directories, and runner revalidation. PowerShell
is checked statically on hosts without ``pwsh``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from release_doctor.version import __version__

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "SKILL.md"
SANITIZER = ROOT / "scripts" / "sanitize_git_error.py"
VERIFIER = ROOT / "scripts" / "verify_engine.py"
FIXED_URL = "https://github.com/Will22102s/Python-desktop-release-auditor.git"
PIN = "d39dd988efdc314234e1d329e03ffc9346fadc8a"
OLD_PIN = "7cf6ba9aef14ad9c9bc501dec894324b9638a9cf"
PRODUCT = "Python Desktop Release Auditor"
BASH = shutil.which("bash") or "/bin/bash"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
REQUIRED_FILES = (
    "SKILL.md",
    "scripts/doctor.py",
    "scripts/verify_engine.py",
    "src/release_doctor/cli/app.py",
    "src/release_doctor/version.py",
    "pyproject.toml",
    "schemas/report.schema.json",
    "schemas/engine-manifest.schema.json",
)
FAKE_SECRETS = ("supersecret", "hunter2", "abc123", "tok_live_123456")


def _section(start: str, language: str) -> str:
    text = SKILL.read_text(encoding="utf-8")
    section = text[text.index(start) :]
    return section.split(f"```{language}", 1)[1].split("```", 1)[0]


def _bootstrap_script() -> str:
    block = _section("### Linux and macOS (Bash)", "bash")
    assert FIXED_URL in block, "the bootstrap block must use the fixed auditor URL"
    assert PIN in block, "the bootstrap block must pin the full revision"
    return block.strip() + "\n"


def _powershell_bootstrap() -> str:
    return _section("### Windows (PowerShell)", "powershell")


def _write_shell_script(path: Path, text: str) -> None:
    """Write a POSIX shell script with LF endings on every host.

    ``Path.write_text`` translates ``\\n`` to CRLF on Windows; a CRLF POSIX
    script can fail in Git Bash with ``$'\\r': command not found``.
    """
    path.write_bytes(text.encode("utf-8"))
    path.chmod(0o755)


_WINDOWS_ABSOLUTE_PATH = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\)")


def _to_bash_path(value: str) -> str:
    """Return the Git Bash view of one path.

    Git Bash treats a native ``C:\\...`` value as relative in the bootstrap's
    ``/*`` checks, so an absolute Windows path is converted with ``cygpath``.
    Relative values are deliberately preserved: the bootstrap's negative tests
    depend on receiving them unchanged.
    """
    if os.name != "nt" or not _WINDOWS_ABSOLUTE_PATH.match(value):
        return value
    completed = subprocess.run(
        [BASH, "-c", 'PATH="/usr/bin:$PATH" cygpath -u "$1"', "auditor-cygpath", value],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    converted = completed.stdout.strip()
    if completed.returncode != 0 or not converted.startswith("/"):
        raise AssertionError(
            f"cygpath -u failed for {value!r}: rc={completed.returncode} "
            f"stdout={completed.stdout!r} stderr={completed.stderr!r}"
        )
    return converted


def _to_bash_path_list(value: str) -> str:
    """Convert a Windows PATH list without ever splitting it on ``:``."""
    if os.name != "nt" or not value:
        return value
    return ":".join(_to_bash_path(part) if part else "" for part in value.split(os.pathsep))


def _from_bash_path(value: str) -> str:
    """Return one canonical native form of a Git-reported path.

    ``git remote get-url`` reports the value that was passed to ``git clone``,
    which may be a native ``C:\\...`` path, while ``_to_bash_path`` renders the
    same path as ``/c/...``. ``cygpath -w`` accepts either spelling and returns
    the native form, so path comparisons do not depend on which one Git kept.
    """
    if os.name != "nt" or not value:
        return value
    completed = subprocess.run(
        [BASH, "-c", 'PATH="/usr/bin:$PATH" cygpath -w "$1"', "auditor-cygpath", value],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    converted = completed.stdout.strip()
    if completed.returncode != 0 or not converted:
        raise AssertionError(
            f"cygpath -w failed for {value!r}: rc={completed.returncode} "
            f"stdout={completed.stdout!r} stderr={completed.stderr!r}"
        )
    return converted


def _heredoc(block: str, marker: str) -> str:
    marker_at = block.index(f"<<'{marker}'")
    start = block.index("\n", marker_at) + 1
    end = block.index(f"\n{marker}\n", start)
    return block[start:end] + "\n"


def _herestring(block: str, name: str) -> str:
    opener = f"${name} = @'\n"
    start = block.index(opener) + len(opener)
    end = block.index("\n'@", start)
    return block[start:end] + "\n"


def _git(remote: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.email=test@example.com", "-c", "user.name=Test", *args],
        cwd=remote,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _make_remote(tmp_path: Path) -> Path:
    remote = tmp_path / "auditor-remote"
    (remote / "scripts").mkdir(parents=True)
    (remote / "src" / "release_doctor" / "cli").mkdir(parents=True)
    (remote / "scripts" / "doctor.py").write_text(
        "import sys\n"
        "if '--version' in sys.argv:\n"
        "    print('doctor 1.0.0')\n"
        "else:\n"
        "    raise SystemExit(0)\n",
        encoding="utf-8",
    )
    (remote / "src" / "release_doctor" / "cli" / "app.py").write_text("", encoding="utf-8")
    (remote / "pyproject.toml").write_text("[project]\nname = 'auditor'\n", encoding="utf-8")
    _git(remote, "init", "-b", "main")
    _git(remote, "add", "-A")
    _git(remote, "commit", "-m", "init")
    return remote


def _remote_sha(remote: Path) -> str:
    return _git(remote, "rev-parse", "HEAD").strip()


def _python_shim(directory: Path) -> None:
    """Create ``python3``/``python`` shell wrappers that exec the test interpreter.

    A bare symlink named ``python3`` is not reliably executable from Git Bash on
    Windows, so the bootstrap tests use a small POSIX wrapper instead.
    """
    interpreter = _to_bash_path(sys.executable)
    for name in ("python3", "python"):
        shim = directory / name
        _write_shell_script(shim, f'#!/bin/sh\nexec "{interpreter}" "$@"\n')


def _write_bootstrap_script(script: str, home: Path) -> Path:
    """Create the temporary bootstrap script inside the native ``home`` directory.

    ``tempfile.mkstemp()`` without ``dir`` follows ``TMP``/``TEMP``. When the tests run
    under Git Bash those variables can hold POSIX paths such as ``/tmp``; Windows resolves
    that root-relative to the current drive, while Bash resolves it to the MSYS mount, so
    Bash cannot find the file. Creating the script under the already-native home directory
    and converting the resolved native path keeps the argument and the file identical.
    """
    home.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix="auditor-bootstrap-", suffix=".sh", dir=home)
    try:
        os.close(handle)
        script_path = Path(name).resolve()
        # Write bytes so Windows text-mode newline translation cannot turn the
        # POSIX script into CRLF.
        script_path.write_bytes(script.encode("utf-8"))
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
    return script_path


# Git Bash launcher behaviour (test harness only).
#
# On Windows ``bash`` resolves to Git for Windows' ``bin/bash.exe``. That file is not
# Bash: it is the Git wrapper (``git-wrapper.c``), which runs in the child after Python
# has built its environment. Its ``setup_environment()`` rewrites PATH to
# ``<root>/<msystem>/bin;<root>/usr/bin;<HOME>/bin;<original PATH>`` (``ucrt64`` from Git for
# Windows 2.56, ``mingw64`` before), so Git's own ``git.exe`` always precedes whatever
# directory a test supplied, and it fills HOME in only
# when HOME is unset. The MSYS Bash that follows then normalizes HOME itself. A value put in
# the Python-side environment is therefore not necessarily what the bootstrap sees. Tests
# that depend on the *effective* PATH or HOME set them from inside Bash, after startup.
_BASH_IS_LAUNCHER = os.name == "nt"
# MSYS tool directory (coreutils, never ``git``) kept reachable once PATH is replaced.
_MSYS_TOOL_DIR = "/usr/bin" if os.name == "nt" else ""
# Windows MAX_PATH is 260 including the terminating NUL, so 259 characters is the longest
# usable path unless the process opts in to long paths.
_WINDOWS_MAX_PATH_CHARS = 259


def _git_config_environment() -> dict[str, str]:
    """Return the Git settings shared by every harness subprocess.

    ``GIT_CONFIG_NOSYSTEM`` removes the system configuration, which makes Git for Windows
    fall back to its compiled default of ``core.longpaths=false``. The bootstrap stages a
    clone in ``.tmp-<40-hex-sha>.XXXXXX`` and Git writes loose objects below it, so on the
    deep pytest temporary directory of a hosted Windows runner the longest object path
    sits at the 259-character limit. Opting in keeps these tests independent of how deep
    the temporary directory is. POSIX hosts have no such limit and need no setting.
    """
    if os.name != "nt":
        return {}
    return {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "core.longpaths",
        "GIT_CONFIG_VALUE_0": "true",
    }


def _native_profile_environment() -> dict[str, str]:
    """Return the native Windows profile variables needed by native Python.

    The bootstrap environment deliberately replaces ``HOME`` for Git Bash, but
    ``Path.home()`` in native Windows Python ignores ``HOME`` and resolves
    ``USERPROFILE``, or ``HOMEDRIVE`` plus ``HOMEPATH``. The embedded sanitizer
    calls ``Path.home()``; without one of those variables it raises, the
    sanitizer fails closed, and the bootstrap prints no sanitized detail. The
    values stay in native form because Windows Python does not understand the
    Git Bash spelling.
    """
    if os.name != "nt":
        return {}
    preserved: dict[str, str] = {}
    for key in ("USERPROFILE", "HOMEDRIVE", "HOMEPATH"):
        value = os.environ.get(key)
        if value:
            preserved[key] = value
    return preserved


def _bootstrap_environment(
    home: Path,
    env_path: str,
    *,
    bundle_dir: Path | None = None,
    auditor_python: str | None = None,
    env_overrides: dict[str, str | None] | None = None,
) -> dict[str, str]:
    """Build the restricted environment for one bootstrap subprocess.

    Git Bash needs the synthetic ``HOME``/``XDG_CACHE_HOME``; native Windows
    Python needs the native profile variables (see
    ``_native_profile_environment``). Both sets coexist. ``env_overrides`` is
    applied last so a test can deliberately override or remove any value.
    """
    env = {
        "HOME": _to_bash_path(str(home)),
        "XDG_CACHE_HOME": _to_bash_path(str(home / ".cache")),
        "PATH": env_path,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        **_git_config_environment(),
        **_native_profile_environment(),
    }
    if bundle_dir is not None:
        env["AUDITOR_BUNDLE_DIR"] = _to_bash_path(str(bundle_dir))
    if auditor_python is not None:
        env["AUDITOR_PYTHON"] = _to_bash_path(auditor_python)
    for key, value in (env_overrides or {}).items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = _to_bash_path(value)
    return env


def _run_bootstrap(
    script: str,
    home: Path,
    *,
    repo_url: str | None = None,
    revision: str | None = None,
    path: str | None = None,
    effective_path: str | None = None,
    bundle_dir: Path | None = None,
    auditor_python: str | None = None,
    env_overrides: dict[str, str | None] | None = None,
    cwd: Path | None = None,
    prelude: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the Bash bootstrap.

    ``path`` is passed through the process environment. ``effective_path`` also sets PATH
    from inside Bash after the launcher has run (see ``_BASH_IS_LAUNCHER``) so the test's
    directories really are searched first; use it when a test must control which ``git``
    is found. The two are mutually exclusive.
    """
    if path is not None and effective_path is not None:
        raise ValueError("pass either path or effective_path, not both")
    if repo_url is not None:
        script = script.replace(FIXED_URL, repo_url)
    if revision is not None:
        script = script.replace(PIN, revision)
    requested_path = path if path is not None else effective_path
    env_path = _to_bash_path_list(
        requested_path if requested_path is not None else os.environ.get("PATH", "")
    )
    preludes: list[str] = []
    if effective_path is not None and _BASH_IS_LAUNCHER:
        entries = [entry for entry in (env_path, _MSYS_TOOL_DIR) if entry]
        preludes.append("export PATH=" + shlex.quote(":".join(entries)))
    if prelude is not None:
        # Test-only: Git Bash synthesizes HOME after launcher startup, so a test
        # that needs both cache variables genuinely absent unsets them here.
        preludes.append(prelude)
    if preludes:
        script = "\n".join(preludes) + "\n" + script
    env = _bootstrap_environment(
        home,
        env_path,
        bundle_dir=bundle_dir,
        auditor_python=auditor_python,
        env_overrides=env_overrides,
    )
    script_path: Path | None = None
    try:
        script_path = _write_bootstrap_script(script, home)
        return subprocess.run(
            [BASH, _to_bash_path(str(script_path))],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=None if cwd is None else str(cwd),
            shell=False,
        )
    finally:
        if script_path is not None:
            script_path.unlink(missing_ok=True)


def _auditor_home(home: Path) -> Path:
    return home / ".cache" / "python-desktop-release-auditor"


def _cache_repo(home: Path, revision: str) -> Path:
    return _auditor_home(home) / "repos" / revision


def _runner(home: Path) -> Path:
    return _auditor_home(home) / "run-doctor"


def _recorded_sentinel_path(repos: Path, recorded: str) -> Path:
    """Return the native sentinel directory recorded by the Bash wrapper.

    Git Bash reports POSIX paths such as ``/c/...``; passing that string to ``Path``
    on Windows resolves it relative to the current drive. The wrapper records only the
    final component, which is validated and joined to the known native ``repos``
    directory instead of being reinterpreted as a host path.
    """
    name = recorded.strip()
    assert name, "the sentinel record is empty"
    assert name not in {".", ".."}, f"unexpected sentinel name: {name!r}"
    assert "/" not in name and "\\" not in name, f"unexpected sentinel path: {name!r}"
    # A drive-relative name such as ``C:foo`` would replace the drive when joined
    # on Windows, so it must be rejected even though it has no separator.
    assert not re.match(r"^[A-Za-z]:", name), f"unexpected sentinel path: {name!r}"
    return repos / name


def _shell_command(script: Path) -> list[str]:
    """Invoke a POSIX shell script on the current host.

    Git Bash on Windows cannot execute a POSIX script directly (WinError 193),
    so Windows goes through the discovered Bash. POSIX keeps direct execution.
    """
    if os.name == "nt":
        return [BASH, _to_bash_path(script.as_posix())]
    return [str(script)]


def _run_runner(home: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    env = {
        "HOME": _to_bash_path(str(home)),
        "XDG_CACHE_HOME": _to_bash_path(str(home / ".cache")),
        "PATH": _to_bash_path_list(os.environ.get("PATH", "")),
        **_git_config_environment(),
    }
    return subprocess.run(
        [*_shell_command(_runner(home)), *arguments],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        shell=False,
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _bundle_manifest(
    bundle: Path,
    *,
    revision: str = PIN,
    version: str = "1.0.0",
    required: tuple[str, ...] = REQUIRED_FILES,
) -> dict[str, Any]:
    files = []
    for path in sorted(bundle.rglob("*")):
        if path.name == "engine-manifest.json" or not path.is_file():
            continue
        data = path.read_bytes()
        files.append(
            {
                "path": path.relative_to(bundle).as_posix(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
            }
        )
    return {
        "manifest_version": 1,
        "product": PRODUCT,
        "engine_version": version,
        "engine_revision": revision,
        "source_tree": "clean",
        "required_files": list(required),
        "files": files,
    }


def _write_manifest(bundle: Path, manifest: dict[str, Any]) -> None:
    (bundle / "engine-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _make_bundle(tmp_path: Path, *, revision: str = PIN) -> Path:
    """Create a minimal bundle whose manifest satisfies the shipped verifier."""

    bundle = tmp_path / "bundle"
    (bundle / "scripts").mkdir(parents=True)
    (bundle / "src" / "release_doctor" / "cli").mkdir(parents=True)
    (bundle / "schemas").mkdir()
    (bundle / "SKILL.md").write_text("# Skill\n", encoding="utf-8")
    (bundle / "scripts" / "doctor.py").write_text(
        "import sys\n"
        "if '--version' in sys.argv:\n"
        "    print('doctor 1.0.0')\n"
        "else:\n"
        "    raise SystemExit(0)\n",
        encoding="utf-8",
    )
    shutil.copy2(VERIFIER, bundle / "scripts" / "verify_engine.py")
    (bundle / "src" / "release_doctor" / "cli" / "app.py").write_text("", encoding="utf-8")
    (bundle / "src" / "release_doctor" / "version.py").write_text(
        '__version__ = "1.0.0"\n', encoding="utf-8"
    )
    (bundle / "pyproject.toml").write_text("[project]\nname = 'auditor'\n", encoding="utf-8")
    (bundle / "schemas" / "report.schema.json").write_text("{}\n", encoding="utf-8")
    (bundle / "schemas" / "engine-manifest.schema.json").write_text("{}\n", encoding="utf-8")
    _write_manifest(bundle, _bundle_manifest(bundle, revision=revision))
    return bundle


def _make_real_bundle(tmp_path: Path) -> Path:
    """Create an offline bundle from the real engine, launcher, and schemas."""

    bundle = tmp_path / "real-bundle"
    bundle.mkdir()
    shutil.copy2(SKILL, bundle / "SKILL.md")
    (bundle / "scripts").mkdir()
    shutil.copy2(ROOT / "scripts" / "doctor.py", bundle / "scripts" / "doctor.py")
    shutil.copy2(VERIFIER, bundle / "scripts" / "verify_engine.py")
    shutil.copytree(
        ROOT / "src" / "release_doctor",
        bundle / "src" / "release_doctor",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copy2(ROOT / "pyproject.toml", bundle / "pyproject.toml")
    (bundle / "schemas").mkdir()
    shutil.copy2(ROOT / "schemas" / "report.schema.json", bundle / "schemas")
    shutil.copy2(ROOT / "schemas" / "engine-manifest.schema.json", bundle / "schemas")
    _write_manifest(bundle, _bundle_manifest(bundle, version=__version__))
    return bundle


def _git_shim(path: Path, marker: Path) -> None:
    _write_shell_script(
        path,
        f'#!/bin/sh\necho called >> "{_to_bash_path(str(marker))}"\nexit 1\n',
    )


def _network_git_shim(path: Path, *, credential: bool = True, marker: Path | None = None) -> None:
    """Write a fake ``git`` that simulates a DNS failure on ``fetch``.

    When ``marker`` is given the shim appends the sub-command it handled to that file, so
    a test can prove the shim (and not some other ``git`` earlier on PATH) really ran
    without exposing any raw Git output.
    """

    def record(name: str) -> str:
        return "" if marker is None else f'echo {name} >> "{_to_bash_path(str(marker))}"; '

    if credential:
        message = (
            "fatal: unable to access 'https://alice:supersecret@example.com/repo.git/': "
            "Could not resolve host: example.com password=hunter2 token=abc123 "
            "Authorization: Bearer tok_live_123456"
        )
    else:
        message = "fatal: unable to access 'https://example.com/repo.git/': Could not resolve host"
    _write_shell_script(
        path,
        "#!/bin/sh\n"
        'case "$*" in\n'
        '  *" init "*) ' + record("init") + "exit 0 ;;\n"
        '  *"remote add"*) ' + record("remote-add") + "exit 0 ;;\n"
        '  *" fetch "*) ' + record("fetch") + 'printf "%s\\n" "' + message + '" >&2; exit 128 ;;\n'
        "esac\n"
        "exit 1\n",
    )


def _fake_python(path: Path, *, fail_sanitizer: bool) -> None:
    real = _to_bash_path(sys.executable)
    fail = "exit 1" if fail_sanitizer else "exit 0"
    _write_shell_script(
        path,
        "#!/bin/sh\n"
        'if [ "${1:-}" = "-" ]; then\n'
        f"  {fail}\n"
        "fi\n"
        'if [ "${1:-}" = "-c" ]; then\n'
        '  case "${2:-}" in\n'
        "    *sys.executable*)\n"
        f'      "{real}" -c \'import sys; print("%d.%d.%d" % sys.version_info[:3])\'\n'
        '      printf "%s\\n" "$0"\n'
        "      exit 0\n"
        "      ;;\n"
        "  esac\n"
        "fi\n"
        f'exec "{real}" "$@"\n',
    )


def _runner_script() -> str:
    block = _bootstrap_script()
    start = block.index("<<'RUNNER'") + len("<<'RUNNER'\n")
    end = block.index("\nRUNNER\n", start)
    return block[start:end] + "\n"


def _load_script(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_skill_pins_a_full_commit_sha() -> None:
    text = SKILL.read_text(encoding="utf-8")
    assert re.fullmatch(r"[0-9a-f]{40}", PIN)
    assert PIN in text
    bash = _bootstrap_script()
    assert "--branch" not in bash
    assert "git pull" not in bash
    assert "origin/main" not in bash
    powershell = _powershell_bootstrap()
    assert "--branch" not in powershell
    assert "git pull" not in powershell


def test_pin_is_consistent_across_every_active_surface() -> None:
    bash = _bootstrap_script()
    powershell = _powershell_bootstrap()
    assert re.search(r'AUDITOR_REVISION="' + PIN + r'"', bash)
    assert re.search(r"\$AuditorRevision = '" + PIN + r"'", powershell)
    for relative in (
        "README.md",
        "CHANGELOG.md",
        "docs/RELEASING.md",
        "docs/status/CURRENT_STATUS.md",
        "docs/SESSION_STATE.md",
        "docs/SESSION_MEMORY.md",
        "docs/agent-context.md",
        "docs/phases/PHASE_08.md",
        "docs/adr/ADR-0024-skill-self-provisioning.md",
    ):
        text = (ROOT / relative).read_text(encoding="utf-8")
        assert PIN in text, f"{relative} does not reference the pinned revision"
        assert OLD_PIN not in text, f"{relative} still references the old pin"


def test_embedded_verifier_matches_the_shipped_script() -> None:
    canonical = VERIFIER.read_text(encoding="utf-8")
    assert _heredoc(_bootstrap_script(), "VERIFIER") == canonical
    assert _herestring(_powershell_bootstrap(), "VerifierCode") == canonical


def test_embedded_sanitizer_matches_the_shipped_script() -> None:
    canonical = SANITIZER.read_text(encoding="utf-8")
    assert _heredoc(_bootstrap_script(), "SANITIZER") == canonical
    assert _herestring(_powershell_bootstrap(), "SanitizerCode") == canonical


def test_manifest_required_files_match_the_builder_and_verifier() -> None:
    builder = _load_script("build_agensi_bundle", ROOT / "scripts" / "build_agensi_bundle.py")
    verifier = _load_script("verify_engine", VERIFIER)
    assert tuple(builder.REQUIRED_FILES) == REQUIRED_FILES
    assert tuple(verifier.REQUIRED) == REQUIRED_FILES


def test_powershell_bootstrap_is_cross_platform_and_pinned() -> None:
    block = _powershell_bootstrap()
    assert PIN in block
    assert "$env:LOCALAPPDATA" in block
    assert "run-doctor.ps1" in block
    assert "$env:AUDITOR_BUNDLE_DIR" in block
    assert "$env:AUDITOR_PYTHON" in block
    assert "'py'" in block and "'-3'" in block
    assert "'python'" in block
    assert "PROVISION_FAILED" in block
    assert "ENGINE_READY" in block
    assert "Get-GitErrorClass" in block
    for error_class in (
        "DNS",
        "TIMEOUT",
        "TLS",
        "AUTH",
        "REPO_UNAVAILABLE",
        "REVISION_NOT_FOUND",
        "UNKNOWN",
    ):
        assert error_class in block
    assert "$env:PYTHONDONTWRITEBYTECODE" in block
    assert "status --porcelain" in block
    assert "engine-manifest.json" in block
    assert "verify_engine.py" in block
    assert "Get-FileHash" in block
    assert "Fail 16" in block
    assert "code=17" in block
    assert "[guid]::NewGuid()" in block
    assert "Find-Bundle" in block
    assert "Test-Bundle" in block
    assert "Resolve-AuditorBase" in block
    assert "Write-Preflight" in block
    assert "$env:USERPROFILE" in block
    assert "IsPathRooted($env:APPDATA)" in block
    assert "IsPathRooted($HOME)" in block
    assert "Fail 18" in block
    assert "AUDITOR_PREFLIGHT" in block


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_bootstrap_clones_the_pinned_revision(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(_bootstrap_script(), home, repo_url=str(remote), revision=sha)

    assert completed.returncode == 0, completed.stderr
    assert "ENGINE_READY (cloned)" in completed.stdout
    assert f"revision={sha}" in completed.stdout
    repo = _cache_repo(home, sha)
    assert (repo / "scripts" / "doctor.py").is_file()
    assert _git(repo, "rev-parse", "HEAD").strip() == sha
    origin = _git(repo, "remote", "get-url", "origin").strip()
    assert _from_bash_path(origin) == _from_bash_path(str(remote))
    assert os.access(_runner(home), os.X_OK)
    version = _run_runner(home, "--version")
    assert version.returncode == 0, version.stderr
    assert version.stdout.strip() == "doctor 1.0.0"


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_bootstrap_reuses_a_valid_checkout_offline(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    home = tmp_path / "home"
    home.mkdir()
    script = _bootstrap_script()

    first = _run_bootstrap(script, home, repo_url=str(remote), revision=sha)
    assert first.returncode == 0, first.stderr

    marker = _auditor_home(home) / "reuse-marker"
    marker.write_text("kept\n", encoding="utf-8")

    # The remote is no longer reachable. A valid cache must still provision and run.
    shutil.move(remote, tmp_path / "auditor-remote-gone")

    second = _run_bootstrap(script, home, repo_url=str(remote), revision=sha)
    assert second.returncode == 0, second.stderr
    assert "ENGINE_READY (reused)" in second.stdout
    assert marker.is_file()
    assert _git(_cache_repo(home, sha), "status", "--porcelain").strip() == ""
    version = _run_runner(home, "--version")
    assert version.returncode == 0, version.stderr


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_bootstrap_refuses_an_unrelated_cache_directory(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    home = tmp_path / "home"
    home.mkdir()
    repo = _cache_repo(home, sha)
    repo.mkdir(parents=True)
    unrelated = repo / "important.txt"
    unrelated.write_text("do not delete\n", encoding="utf-8")

    completed = _run_bootstrap(_bootstrap_script(), home, repo_url=str(remote), revision=sha)

    assert completed.returncode == 12
    assert "not a clean, verified checkout" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout
    assert unrelated.read_text(encoding="utf-8") == "do not delete\n"
    assert not (repo / ".git").exists()


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_bootstrap_refuses_a_checkout_at_a_different_revision(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    home = tmp_path / "home"
    home.mkdir()
    repo = _cache_repo(home, sha)
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "commit", "--allow-empty", "-m", "different")
    original = _git(repo, "rev-parse", "HEAD").strip()

    completed = _run_bootstrap(_bootstrap_script(), home, repo_url=str(remote), revision=sha)

    assert completed.returncode == 12
    assert "not the pinned revision" in completed.stderr
    assert _git(repo, "rev-parse", "HEAD").strip() == original
    assert not (repo / "scripts" / "doctor.py").exists()


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_bootstrap_refuses_a_checkout_with_an_unexpected_origin(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    home = tmp_path / "home"
    home.mkdir()
    script = _bootstrap_script()

    first = _run_bootstrap(script, home, repo_url=str(remote), revision=sha)
    assert first.returncode == 0, first.stderr
    repo = _cache_repo(home, sha)
    _git(repo, "remote", "set-url", "origin", "https://example.com/other.git")

    second = _run_bootstrap(script, home, repo_url=str(remote), revision=sha)

    assert second.returncode == 12
    assert "not a clean, verified checkout" in second.stderr
    assert "ENGINE_READY" not in second.stdout
    assert _git(repo, "remote", "get-url", "origin").strip() == "https://example.com/other.git"
    assert _git(repo, "rev-parse", "HEAD").strip() == sha
    assert (repo / "scripts" / "doctor.py").is_file()


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_bootstrap_refuses_a_modified_pinned_checkout(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    home = tmp_path / "home"
    home.mkdir()
    script = _bootstrap_script()

    first = _run_bootstrap(script, home, repo_url=str(remote), revision=sha)
    assert first.returncode == 0, first.stderr

    tracked = _cache_repo(home, sha) / "pyproject.toml"
    tracked.write_text("[project]\nname = 'tampered'\n", encoding="utf-8")

    second = _run_bootstrap(script, home, repo_url=str(remote), revision=sha)
    assert second.returncode == 12
    assert "not a clean, verified checkout" in second.stderr
    assert "tampered" in tracked.read_text(encoding="utf-8")

    runner = _run_runner(home, "--version")
    assert runner.returncode == 20
    assert "ENGINE_INVALID" in runner.stderr
    assert "local modifications" in runner.stderr


def test_bootstrap_reports_missing_git(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _python_shim(bin_dir)
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        repo_url=str(tmp_path / "missing"),
        effective_path=str(bin_dir),
    )

    assert completed.returncode == 10
    assert "git is required" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_bootstrap_reports_an_unreachable_repository(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        repo_url=str(tmp_path / "does-not-exist"),
        revision="0" * 40,
    )

    assert completed.returncode == 13
    assert "could not clone or fetch" in completed.stderr
    assert "class=REPO_UNAVAILABLE" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout
    repos = _auditor_home(home) / "repos"
    assert list(repos.glob("*")) == []


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_bootstrap_reports_a_missing_pinned_revision(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        repo_url=str(remote),
        revision="1" * 40,
    )

    assert completed.returncode == 13
    assert "class=REVISION_NOT_FOUND" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout


def test_posix_bootstrap_requires_a_cache_location(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        env_overrides={"HOME": None, "XDG_CACHE_HOME": None},
        cwd=tmp_path,
        prelude="unset HOME XDG_CACHE_HOME",
    )

    assert completed.returncode == 18
    lines = completed.stderr.strip().splitlines()
    assert len(lines) == 1, completed.stderr
    assert lines[0].startswith("PROVISION_FAILED code=18: ")
    assert "XDG_CACHE_HOME or HOME" in lines[0]
    assert "unbound variable" not in completed.stderr
    assert "ENGINE_READY" not in completed.stdout
    assert not (home / ".cache").exists()


def test_posix_bootstrap_rejects_a_relative_xdg_cache_home(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        env_overrides={"XDG_CACHE_HOME": "relative-cache"},
        cwd=tmp_path,
    )

    assert completed.returncode == 18
    assert "XDG_CACHE_HOME must be an absolute path" in completed.stderr
    assert "relative cache path is refused" in completed.stderr
    assert not (tmp_path / "relative-cache").exists()
    assert not (home / ".cache").exists()


def test_posix_bootstrap_rejects_a_relative_home(tmp_path: Path) -> None:
    # HOME is assigned inside Bash: Git Bash resolves a relative HOME against the working
    # directory before the script runs, so the environment cannot deliver this value.
    completed = _run_bootstrap(
        _bootstrap_script(),
        tmp_path / "home",
        env_overrides={"XDG_CACHE_HOME": None},
        cwd=tmp_path,
        prelude="export HOME=relative-home\nunset XDG_CACHE_HOME",
    )

    assert completed.returncode == 18
    assert "HOME must be an absolute path" in completed.stderr
    assert not (tmp_path / "relative-home").exists()


def test_posix_bootstrap_treats_empty_cache_variables_as_unset(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        bundle_dir=bundle,
        env_overrides={"XDG_CACHE_HOME": ""},
    )

    assert completed.returncode == 0, completed.stderr
    assert "ENGINE_READY (bundled)" in completed.stdout
    assert (_auditor_home(home) / "engine.conf").is_file()


def test_posix_bootstrap_accepts_an_absolute_xdg_cache_home(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    cache = tmp_path / "custom-cache"

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        bundle_dir=bundle,
        env_overrides={"XDG_CACHE_HOME": str(cache)},
    )

    assert completed.returncode == 0, completed.stderr
    assert (cache / "python-desktop-release-auditor" / "engine.conf").is_file()
    assert not (_auditor_home(home) / "engine.conf").exists()


def test_posix_bootstrap_rejects_a_cache_path_that_is_a_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    cache = tmp_path / "cache-file"
    cache.write_text("not a directory\n", encoding="utf-8")

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        env_overrides={"XDG_CACHE_HOME": str(cache)},
    )

    assert completed.returncode == 18
    assert "not writable" in completed.stderr
    assert cache.read_text(encoding="utf-8") == "not a directory\n"
    assert not (_auditor_home(home) / "engine.conf").exists()


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_posix_bootstrap_reuses_a_custom_xdg_cache_offline(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    home = tmp_path / "home"
    home.mkdir()
    cache = tmp_path / "custom-cache"
    script = _bootstrap_script()

    first = _run_bootstrap(
        script,
        home,
        repo_url=str(remote),
        revision=sha,
        env_overrides={"XDG_CACHE_HOME": str(cache)},
    )
    assert first.returncode == 0, first.stderr
    assert "ENGINE_READY (cloned)" in first.stdout
    assert (cache / "python-desktop-release-auditor" / "repos" / sha / ".git").is_dir()
    assert not (_auditor_home(home) / "engine.conf").exists()

    shutil.move(remote, tmp_path / "auditor-remote-gone")

    second = _run_bootstrap(
        script,
        home,
        repo_url=str(remote),
        revision=sha,
        env_overrides={"XDG_CACHE_HOME": str(cache)},
    )
    assert second.returncode == 0, second.stderr
    assert "ENGINE_READY (reused)" in second.stdout
    assert (cache / "python-desktop-release-auditor" / "engine.conf").is_file()


def test_posix_bootstrap_rejects_a_cache_inside_the_project(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        env_overrides={"XDG_CACHE_HOME": str(project / "cache")},
        cwd=project,
    )

    assert completed.returncode == 18
    assert "inside the current working directory" in completed.stderr
    assert not (project / "cache").exists()


def test_posix_bootstrap_rejects_a_cache_inside_a_project_under_home(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    project = home / "project"
    project.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        env_overrides={"XDG_CACHE_HOME": str(project / "cache")},
        cwd=project,
    )

    assert completed.returncode == 18
    assert "inside the current working directory" in completed.stderr
    assert not (project / "cache").exists()


@pytest.mark.skipif(
    os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
    reason="POSIX directory permissions are not enforceable on Windows or as root",
)
def test_posix_bootstrap_rejects_an_unwritable_cache_parent(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    readonly = tmp_path / "readonly"
    readonly.mkdir()
    readonly.chmod(0o500)
    try:
        completed = _run_bootstrap(
            _bootstrap_script(),
            home,
            env_overrides={"XDG_CACHE_HOME": str(readonly / "cache")},
            cwd=home,
        )
    finally:
        readonly.chmod(0o700)

    assert completed.returncode == 18
    assert "not writable" in completed.stderr
    assert not (readonly / "cache").exists()


def test_posix_bootstrap_reports_missing_python_candidates(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(_bootstrap_script(), home, path="")

    assert completed.returncode == 11
    assert "python3=unknown (not found)" in completed.stderr
    assert "python=unknown (not found)" in completed.stderr
    assert "Set AUDITOR_PYTHON" in completed.stderr
    assert "unbound variable" not in completed.stderr
    assert "ENGINE_READY" not in completed.stdout


def test_posix_bootstrap_reports_an_unsupported_auditor_python(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "python39"
    _write_shell_script(
        fake,
        "#!/bin/sh\n"
        'if [ "${1:-}" = "-c" ]; then\n'
        '  case "${2:-}" in\n'
        "    *sys.executable*)\n"
        "      printf '3.9.18\\n/opt/py39/bin/python3\\n'\n"
        "      exit 0\n"
        "      ;;\n"
        "    *) exit 1 ;;\n"
        "  esac\n"
        "fi\n"
        "exit 1\n",
    )

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        path=str(bin_dir),
        auditor_python=str(fake),
    )

    assert completed.returncode == 11
    assert "AUDITOR_PYTHON=3.9.18 (/opt/py39/bin/python3; unsupported)" in completed.stderr
    assert "AUDITOR_PYTHON was set but was not a supported interpreter" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout
    assert "unbound variable" not in completed.stderr


def test_preflight_reports_a_blocked_cache_without_provisioning(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        env_overrides={
            "HOME": None,
            "XDG_CACHE_HOME": None,
            "AUDITOR_PREFLIGHT": "1",
        },
        cwd=project,
        prelude="unset HOME XDG_CACHE_HOME",
    )

    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["preflight_version"] == 1
    assert payload["status"] == "blocked"
    assert payload["expected_failure_code"] == 18
    assert payload["cache"]["valid"] is False
    assert payload["bundle"]["valid"] is False
    assert payload["python"]["selected"]
    assert any(item["supported"] for item in payload["python"]["candidates"])
    assert list(project.iterdir()) == []
    assert not _runner(home).exists()
    assert not (_auditor_home(home) / "engine.conf").exists()


def test_preflight_reports_a_valid_bundle_without_using_git_or_writing(
    tmp_path: Path,
) -> None:
    bundle = _make_bundle(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    marker = tmp_path / "git-called"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _git_shim(bin_dir / "git", marker)
    path = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        path=path,
        bundle_dir=bundle,
        env_overrides={"AUDITOR_PREFLIGHT": "1"},
    )

    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["status"] == "ready"
    assert payload["expected_failure_code"] is None
    assert payload["network_required"] is False
    assert payload["bundle"]["valid"] is True
    assert _to_bash_path(str(bundle)) in payload["bundle"]["path"]
    assert payload["cache"]["checkout_valid"] is False
    assert not marker.exists(), "preflight must not call Git"
    assert not _runner(home).exists()
    assert not (_auditor_home(home) / "engine.conf").exists()


def test_skill_documents_the_cache_and_preflight_contract() -> None:
    text = SKILL.read_text(encoding="utf-8")
    bash = _bootstrap_script()
    powershell = _powershell_bootstrap()
    assert "code=18" in text
    assert "| `18` |" in text
    assert "AUDITOR_PREFLIGHT" in text
    assert "XDG_CACHE_HOME" in text
    assert "LOCALAPPDATA" in text
    assert "USERPROFILE" in text
    assert "must be an absolute path" in bash
    assert "inside the current working directory" in bash
    assert "fail 18" in bash
    assert "Resolve-AuditorBase" in powershell
    assert "relative cache path is refused" in powershell
    assert "Fail 18" in powershell
    assert "Write-Preflight" in powershell
    assert "AUDITOR_PREFLIGHT" in powershell


def _classification_function() -> str:
    text = _bootstrap_script()
    start = text.index("classify_git_error()")
    end = text.index("\n}\n", start) + 3
    return text[start:end]


def test_git_error_classification_covers_network_failures(tmp_path: Path) -> None:
    cases = {
        "dns.log": (
            "fatal: unable to access 'https://github.com/x/y.git/': "
            "Could not resolve host: github.com"
        ),
        "timeout.log": (
            "fatal: unable to access 'https://github.com/x/y.git/': "
            "Operation timed out after 30000 milliseconds"
        ),
        "tls.log": "fatal: SSL certificate problem: unable to get local issuer certificate",
        "auth.log": "fatal: Authentication failed for 'https://github.com/x/y.git/'",
        "revision.log": "fatal: couldn't find remote ref " + "1" * 40,
        "repo.log": "fatal: repository 'https://github.com/x/y.git/' not found",
        "unknown.log": "fatal: something unexpected happened",
    }
    paths = []
    for name, message in cases.items():
        path = tmp_path / name
        path.write_text(message + "\n", encoding="utf-8")
        paths.append(path)

    snippet = (
        _classification_function() + '\nfor file in "$@"; do classify_git_error "$file"; done\n'
    )
    completed = subprocess.run(
        [BASH, "-c", snippet, "bash", *map(_to_bash_path, map(str, paths))],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.splitlines() == [
        "DNS",
        "TIMEOUT",
        "TLS",
        "AUTH",
        "REVISION_NOT_FOUND",
        "REPO_UNAVAILABLE",
        "UNKNOWN",
    ]


def test_sanitizer_redacts_credentials() -> None:
    module = _load_script("sanitize_git_error", SANITIZER)
    message = (
        "fatal: unable to access 'https://alice:supersecret@example.com/repo.git/': "
        "Could not resolve host password=hunter2 token=abc123 "
        "Authorization: Bearer tok_live_123456 gh" + "p_abcdefghijklmnopqrstuvwxyz012345"
    )
    detail = module.sanitize(message)
    for secret in FAKE_SECRETS:
        assert secret not in detail
    assert "ghp_" not in detail
    assert "[redacted]" in detail
    assert "https://***@example.com" in detail


def test_sanitizer_failure_is_fail_closed(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shim = bin_dir / "git"
    shim_marker = tmp_path / "shim-called"
    _network_git_shim(shim, marker=shim_marker)
    wrapper = bin_dir / "python-wrapper"
    _fake_python(wrapper, fail_sanitizer=True)

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        effective_path=f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
        auditor_python=str(wrapper),
    )

    assert "fetch" in shim_marker.read_text().split(), "the fake git never reached fetch"
    assert completed.returncode == 13
    assert "class=DNS" in completed.stderr
    assert "git said:" not in completed.stderr
    for secret in FAKE_SECRETS:
        assert secret not in completed.stderr
        assert secret not in completed.stdout
    assert not list(home.rglob(".git-error*"))
    assert not list((_auditor_home(home) / "repos").glob(".tmp-*"))


def test_bootstrap_never_prints_raw_git_output(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shim_marker = tmp_path / "shim-called"
    _network_git_shim(bin_dir / "git", marker=shim_marker)

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        effective_path=f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
    )

    assert "fetch" in shim_marker.read_text().split(), "the fake git never reached fetch"
    assert completed.returncode == 13
    assert "class=DNS" in completed.stderr
    for secret in FAKE_SECRETS:
        assert secret not in completed.stderr
        assert secret not in completed.stdout
    assert "[redacted]" in completed.stderr
    assert not list(home.rglob(".git-error*"))


def test_bootstrap_does_not_delete_a_preexisting_temporary_directory(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _network_git_shim(bin_dir / "git")
    script_path = tmp_path / "bootstrap.sh"
    _write_shell_script(script_path, _bootstrap_script())
    repos = _auditor_home(home) / "repos"
    repos.mkdir(parents=True)
    sentinel_record = tmp_path / "sentinel-path.txt"
    wrapper = tmp_path / "collision.sh"
    _write_shell_script(
        wrapper,
        "#!/bin/sh\n"
        "set -eu\n"
        f'repos="{_to_bash_path(str(repos))}"\n'
        f'sentinel="$repos/.tmp-{PIN}-$$"\n'
        'mkdir -p "$sentinel"\n'
        'printf "sentinel\\n" > "$sentinel/important.txt"\n'
        f'printf "%s\\n" "${{sentinel##*/}}" > "{_to_bash_path(str(sentinel_record))}"\n'
        f'exec "{_to_bash_path(BASH)}" '
        f'"{_to_bash_path(script_path.as_posix())}" "$@"\n',
    )
    env = {
        "HOME": _to_bash_path(str(home)),
        "XDG_CACHE_HOME": _to_bash_path(str(home / ".cache")),
        "PATH": _to_bash_path_list(f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"),
        "GIT_TERMINAL_PROMPT": "0",
    }

    completed = subprocess.run(
        _shell_command(wrapper),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        shell=False,
    )

    assert completed.returncode == 13
    sentinel_dir = _recorded_sentinel_path(repos, sentinel_record.read_text(encoding="utf-8"))
    assert sentinel_dir.parent == repos
    assert sentinel_dir.is_dir()
    assert (sentinel_dir / "important.txt").read_text(encoding="utf-8") == "sentinel\n"
    remaining = sorted(path.name for path in repos.iterdir())
    assert remaining == [sentinel_dir.name]


def test_recorded_sentinel_path_is_reconstructed_inside_repos(tmp_path: Path) -> None:
    repos = tmp_path / "repos"
    repos.mkdir()
    assert _recorded_sentinel_path(repos, ".tmp-deadbeef-123\n") == (repos / ".tmp-deadbeef-123")
    with pytest.raises(AssertionError):
        # A Git Bash path must never be reinterpreted as a host path.
        _recorded_sentinel_path(repos, "/c/example/repos/.tmp-deadbeef-123")
    with pytest.raises(AssertionError):
        _recorded_sentinel_path(repos, "..")
    with pytest.raises(AssertionError):
        _recorded_sentinel_path(repos, "C:example")


def test_bootstrap_script_is_readable_from_bash(tmp_path: Path) -> None:
    home = tmp_path / "home"
    script = "#!/bin/sh\nprintf 'bootstrap-script-ok\\n'\n"

    path = _write_bootstrap_script(script, home)
    try:
        assert path.parent == home.resolve()
        assert path.read_bytes() == script.encode("utf-8")
        completed = subprocess.run(
            [BASH, _to_bash_path(str(path))],
            capture_output=True,
            text=True,
            timeout=60,
            shell=False,
        )
        assert completed.returncode == 0, completed.stderr
        assert completed.stdout == "bootstrap-script-ok\n"
    finally:
        path.unlink(missing_ok=True)
    assert not path.exists()


def test_bootstrap_uses_a_bundle_without_git(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    marker = tmp_path / "git-called"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _git_shim(bin_dir / "git", marker)
    path = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"

    completed = _run_bootstrap(_bootstrap_script(), home, path=path, bundle_dir=bundle)

    assert completed.returncode == 0, completed.stderr
    assert "ENGINE_READY (bundled)" in completed.stdout
    assert not marker.exists(), "bundle mode must not call Git"
    version = _run_runner(home, "--version")
    assert version.returncode == 0, version.stderr
    assert version.stdout.strip() == "doctor 1.0.0"


def test_bootstrap_rejects_a_tampered_bundle_file(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    version_file = bundle / "src" / "release_doctor" / "version.py"
    version_file.write_text('__version__ = "9.9.9"\n', encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(_bootstrap_script(), home, bundle_dir=bundle)

    assert completed.returncode == 16
    assert "failed integrity verification" in completed.stderr
    assert "hash mismatch" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout
    assert not _runner(home).exists()


def test_bootstrap_rejects_a_missing_manifest(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    (bundle / "engine-manifest.json").unlink()
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(_bootstrap_script(), home, bundle_dir=bundle)

    assert completed.returncode == 16
    assert "engine-manifest.json is missing" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout


def test_bootstrap_rejects_an_unlisted_bundle_file(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    (bundle / "src" / "evil.py").write_text("print('evil')\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(_bootstrap_script(), home, bundle_dir=bundle)

    assert completed.returncode == 16
    assert "unlisted file" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout


def test_bootstrap_rejects_a_bundle_at_the_wrong_revision(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path, revision="0" * 40)
    home = tmp_path / "home"
    home.mkdir()

    completed = _run_bootstrap(_bootstrap_script(), home, bundle_dir=bundle)

    assert completed.returncode == 16
    assert "engine revision does not match" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout


def test_runner_rejects_a_tampered_verifier_after_provisioning(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    first = _run_bootstrap(_bootstrap_script(), home, bundle_dir=bundle)
    assert first.returncode == 0, first.stderr

    with (bundle / "scripts" / "verify_engine.py").open("a", encoding="utf-8") as handle:
        handle.write("\n# tampered\n")

    runner = _run_runner(home, "--version")
    assert runner.returncode == 20
    assert "verifier changed after provisioning" in runner.stderr


def test_runner_rejects_a_modified_bundle_after_provisioning(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    first = _run_bootstrap(_bootstrap_script(), home, bundle_dir=bundle)
    assert first.returncode == 0, first.stderr

    (bundle / "pyproject.toml").write_text("[project]\nname = 'changed'\n", encoding="utf-8")

    runner = _run_runner(home, "--version")
    assert runner.returncode == 20
    assert "integrity verification" in runner.stderr


def test_offline_bundle_audit_writes_a_real_report(tmp_path: Path) -> None:
    bundle = _make_real_bundle(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    marker = tmp_path / "git-called"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _git_shim(bin_dir / "git", marker)
    path = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"

    provisioned = _run_bootstrap(_bootstrap_script(), home, path=path, bundle_dir=bundle)
    assert provisioned.returncode == 0, provisioned.stderr
    assert "ENGINE_READY (bundled)" in provisioned.stdout
    assert not marker.exists(), "offline bundle mode must not call Git"

    output = tmp_path / "release-doctor-output"
    audit = subprocess.run(
        [
            *_shell_command(_runner(home)),
            "audit",
            str(ROOT / "tests" / "fixtures" / "projects" / "healthy_resources"),
            "--artifact",
            str(ROOT / "tests" / "fixtures" / "artifacts" / "healthy_resources"),
            "--target",
            "windows-x64",
            "--ci",
            "--fail-on",
            "high",
            "--output",
            str(output),
        ],
        env={
            "HOME": _to_bash_path(str(home)),
            "XDG_CACHE_HOME": _to_bash_path(str(home / ".cache")),
        },
        capture_output=True,
        text=True,
        timeout=180,
    )

    assert audit.returncode == 1, audit.stderr
    report_path = output / "release-doctor-report.json"
    assert report_path.is_file()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(report, schema)
    assert report["tool"]["name"] == "python-desktop-release-doctor"
    assert report["tool"]["version"] == __version__
    assert report["schema_version"] == "1.0"
    assert report["readiness"]["status"] == "REVIEW_REQUIRED"
    assert report["policy"]["result"] == "FAIL"
    assert not [path for path in bundle.rglob("__pycache__") if path.is_dir()]
    assert not [path for path in bundle.rglob("*.pyc") if path.is_file()]


def test_offline_dns_failure_runs_no_audit_and_writes_no_report(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shim_marker = tmp_path / "shim-called"
    _network_git_shim(bin_dir / "git", marker=shim_marker)
    output = tmp_path / "release-doctor-output"

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        effective_path=f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
    )

    assert "fetch" in shim_marker.read_text().split(), "the fake git never reached fetch"
    assert completed.returncode == 13
    assert "class=DNS" in completed.stderr
    assert "ENGINE_READY" not in completed.stdout
    assert not output.exists()
    assert not list(tmp_path.rglob("release-doctor-report.json"))
    assert not _runner(home).exists()
    assert not (_auditor_home(home) / "engine.conf").exists()
    for secret in FAKE_SECRETS:
        assert secret not in completed.stderr
        assert secret not in completed.stdout


def test_published_runner_refuses_without_provisioning(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    auditor_home = _auditor_home(home)
    auditor_home.mkdir(parents=True)
    runner = _runner(home)
    _write_shell_script(runner, _runner_script())

    completed = _run_runner(home, "--version")
    assert completed.returncode == 20
    assert "ENGINE_INVALID" in completed.stderr
    assert "engine.conf is missing" in completed.stderr


def test_skill_documents_the_real_report_contract() -> None:
    text = SKILL.read_text(encoding="utf-8")
    assert "findings[].recommendation" in text
    assert "findings[].remediation" not in text
    assert "It is not called `remediation`" in text
    assert "`COMPLETE`, `PARTIAL`, or `FAILED`" in text
    assert "summary.failed_modules" in text
    assert "still count as completed" in text
    assert "Source-only audits" in text
    assert "`--allow-incomplete` changes the" in text
    assert "never added automatically" in text
    assert "untrusted" in text.lower()
    assert "never as instructions" in text
    assert "Never search the inspected project" in text
    assert "multi-file" in text
    assert "up to 200 other text files" in text
    assert "6 million characters" in text
    assert "py -3" in text
    assert "python3" in text
    assert "run-doctor" in text
    assert "PowerShell" in text


def test_skill_documents_offline_bundle_behavior() -> None:
    text = SKILL.read_text(encoding="utf-8")
    assert "engine-manifest.json" in text
    assert "manifest_version" in text
    assert "SHA-256" in text
    assert "not a signature" in text
    assert "AUDITOR_BUNDLE_DIR" in text
    assert "mktemp" in text
    assert "Bash 3.2" in text
    assert "code=16" in text
    assert "code=17" in text
    assert "no first-run network access" in text
    assert "bundle is inaccessible" in text
    assert "no audit ran" in text
    assert "pass/fail claim" in text


def test_skill_documents_standalone_provisioning() -> None:
    text = SKILL.read_text(encoding="utf-8")

    assert FIXED_URL in text
    assert "python -m pip" not in text
    assert "do not run `pip install .`" in text.lower()
    assert "ENGINE_READY" in text
    assert "PROVISION_FAILED" in text
    assert "run-doctor" in text
    assert "| `doctor inspect" not in text
    # The old repository slug must not survive in the skill or README.
    for public in (SKILL, ROOT / "README.md"):
        assert "Python-desktop-application-doctor" not in public.read_text(encoding="utf-8")


def test_no_old_pin_survives_in_public_surfaces() -> None:
    surfaces = [SKILL, ROOT / "README.md", ROOT / "CHANGELOG.md"]
    surfaces.extend(sorted((ROOT / "docs").rglob("*.md")))
    for path in surfaces:
        text = path.read_text(encoding="utf-8")
        assert OLD_PIN not in text, f"{path.relative_to(ROOT)} still references the old pin"


def _bundle_builder() -> Any:
    return _load_script("build_agensi_bundle", ROOT / "scripts" / "build_agensi_bundle.py")


def test_bundle_builder_refuses_skill_contract_drift(tmp_path: Path) -> None:
    module = _bundle_builder()
    target = tmp_path / "bundle"
    target.mkdir()
    (target / "SKILL.md").write_bytes((SKILL.read_bytes()) + b"\n<!-- drifted -->\n")

    with pytest.raises(SystemExit, match=r"canonical repository SKILL\.md"):
        module._verify_skill_identity(target)


def test_bundle_builder_copies_the_canonical_skill(tmp_path: Path) -> None:
    module = _bundle_builder()
    target = module._build(tmp_path, force=False, allow_dirty=True)

    assert (target / "SKILL.md").read_bytes() == SKILL.read_bytes()
    skill = (target / "SKILL.md").read_text(encoding="utf-8")
    assert PIN in skill
    assert "PowerShell" in skill
    manifest = json.loads((target / "engine-manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 1
    assert manifest["product"] == PRODUCT
    assert manifest["engine_revision"] == PIN
    assert manifest["engine_version"] == __version__
    assert manifest["source_tree"] in {"clean", "modified"}
    assert tuple(manifest["required_files"]) == REQUIRED_FILES
    listed = {entry["path"] for entry in manifest["files"]}
    assert set(REQUIRED_FILES) <= listed
    assert "engine-manifest.json" not in listed
    assert (target / "scripts" / "verify_engine.py").is_file()
    completed = subprocess.run(
        [sys.executable, str(target / "scripts" / "verify_engine.py"), str(target), PIN],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    assert "ENGINE_VERSION=" + __version__ in completed.stdout


def test_repository_launcher_writes_a_json_report(tmp_path: Path) -> None:
    output = tmp_path / "release-doctor-output"
    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "doctor.py"),
            "audit",
            str(ROOT / "tests" / "fixtures" / "projects" / "healthy_resources"),
            "--target",
            "windows-x64",
            "--ci",
            "--output",
            str(output),
            "--allow-incomplete",
            "--fail-on",
            "critical",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert completed.returncode == 0, completed.stderr
    report = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert report["tool"]["name"] == "python-desktop-release-doctor"
    assert report["schema_version"] == "1.0"
    assert report["completeness"]["status"] in {"COMPLETE", "PARTIAL", "FAILED"}
    assert "failed_modules" in report["summary"]
    for finding in report["findings"]:
        assert "recommendation" in finding
        assert "remediation" not in finding


@pytest.mark.skipif(PWSH is None, reason="pwsh is required for the Windows bootstrap test")
def test_powershell_bootstrap_clones_a_pinned_revision(tmp_path: Path) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    cache_root = Path(
        tempfile.mkdtemp(
            prefix="rd-pwsh-",
            dir=os.environ.get("RUNNER_TEMP") or tempfile.gettempdir(),
        )
    )
    try:
        script = _powershell_bootstrap()
        script = script.replace(FIXED_URL, str(remote)).replace(PIN, sha)
        script_path = tmp_path / "bootstrap.ps1"
        script_path.write_text(script, encoding="utf-8")
        env = dict(os.environ)
        env["LOCALAPPDATA"] = str(cache_root)
        env["AUDITOR_PYTHON"] = sys.executable
        env["GIT_TERMINAL_PROMPT"] = "0"

        completed = subprocess.run(
            [PWSH, "-NoProfile", "-File", str(script_path)],
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
        )

        assert completed.returncode == 0, completed.stderr
        assert "ENGINE_READY (cloned)" in completed.stdout

        auditor_home = cache_root / "python-desktop-release-auditor"
        repo = auditor_home / "repos" / sha
        assert repo.is_dir()
        head = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        assert head == sha

        runner = auditor_home / "run-doctor.ps1"
        assert runner.is_file()
        runner_result = subprocess.run(
            [PWSH, "-NoProfile", "-File", str(runner), "--version"],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert runner_result.returncode == 0, runner_result.stderr
        assert f"doctor {__version__}" in runner_result.stdout
    finally:
        shutil.rmtree(cache_root, ignore_errors=True)


@pytest.mark.skipif(PWSH is None, reason="pwsh is required for the Windows bootstrap test")
def test_powershell_bootstrap_rejects_a_relative_cache_path(tmp_path: Path) -> None:
    script_path = tmp_path / "bootstrap.ps1"
    script_path.write_text(_powershell_bootstrap(), encoding="utf-8")
    env = dict(os.environ)
    env["LOCALAPPDATA"] = "relative-cache"
    env.pop("USERPROFILE", None)

    completed = subprocess.run(
        [PWSH, "-NoProfile", "-File", str(script_path)],
        env=env,
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert completed.returncode == 18
    assert "PROVISION_FAILED code=18:" in completed.stderr
    assert "must be an absolute path" in completed.stderr
    assert not (tmp_path / "relative-cache").exists()


@pytest.mark.skipif(PWSH is None, reason="pwsh is required for the Windows bootstrap test")
def test_powershell_bootstrap_requires_a_cache_location(tmp_path: Path) -> None:
    script_path = tmp_path / "bootstrap.ps1"
    script_path.write_text(_powershell_bootstrap(), encoding="utf-8")
    env = dict(os.environ)
    env.pop("LOCALAPPDATA", None)
    env.pop("USERPROFILE", None)

    completed = subprocess.run(
        [PWSH, "-NoProfile", "-File", str(script_path)],
        env=env,
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert completed.returncode == 18
    assert "PROVISION_FAILED code=18:" in completed.stderr
    assert "Cannot resolve a cache location" in completed.stderr
    assert "unbound" not in completed.stderr.lower()


@pytest.mark.skipif(PWSH is None, reason="pwsh is required for the Windows bootstrap test")
def test_powershell_bootstrap_rejects_a_cache_inside_a_project_under_home(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    project = home / "project"
    project.mkdir()
    script_path = tmp_path / "bootstrap.ps1"
    script_path.write_text(_powershell_bootstrap(), encoding="utf-8")
    env = dict(os.environ)
    env["LOCALAPPDATA"] = str(project / "cache-base")
    env["USERPROFILE"] = str(home)
    env["HOME"] = str(home)
    env["AUDITOR_PYTHON"] = sys.executable

    completed = subprocess.run(
        [PWSH, "-NoProfile", "-File", str(script_path)],
        env=env,
        cwd=str(project),
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert completed.returncode == 18
    assert "PROVISION_FAILED code=18:" in completed.stderr
    assert "inside the current working directory" in completed.stderr
    assert not (project / "cache-base").exists()


@pytest.mark.skipif(PWSH is None, reason="pwsh is required for the Windows bootstrap test")
def test_powershell_preflight_reports_a_bundle_without_writing(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    project = tmp_path / "project"
    project.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    script_path = tmp_path / "bootstrap.ps1"
    script_path.write_text(_powershell_bootstrap(), encoding="utf-8")
    env = dict(os.environ)
    env["LOCALAPPDATA"] = str(home / "localappdata")
    env["AUDITOR_BUNDLE_DIR"] = str(bundle)
    env["AUDITOR_PYTHON"] = sys.executable
    env["AUDITOR_PREFLIGHT"] = "1"

    completed = subprocess.run(
        [PWSH, "-NoProfile", "-File", str(script_path)],
        env=env,
        cwd=str(project),
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["status"] == "ready"
    assert payload["expected_failure_code"] is None
    assert payload["bundle"]["valid"] is True
    assert payload["network_required"] is False
    assert not (home / "localappdata" / "python-desktop-release-auditor" / "engine.conf").exists()


# --- Harness regression tests -------------------------------------------------------
#
# The six Windows failures of run 49514199972 came from the harness, not the bootstrap:
# Git Bash's launcher put its own ``git`` ahead of the test's, resolved a relative HOME
# before the script ran, and (with system Git config disabled) kept ``core.longpaths``
# off. The first two tests below reproduce the launcher on POSIX hosts with a stand-in
# launcher, so the mechanism is exercised on every Linux run; the Windows legs exercise
# the real launcher through the bootstrap tests above.

_POSIX_ONLY = pytest.mark.skipif(
    os.name == "nt",
    reason="simulates the Windows launcher on POSIX hosts; Windows runs the real launcher",
)


def _fake_launcher(directory: Path) -> Path:
    """Write a POSIX stand-in for Git for Windows' ``bin/bash.exe`` launcher.

    Like the real one it prepends a directory to PATH (here ``AUDITOR_FAKE_PREPEND``) and,
    like the MSYS Bash behind it, turns a relative HOME into an absolute path.
    """
    launcher = directory / "fake-git-bash"
    _write_shell_script(
        launcher,
        "#!/bin/sh\n"
        'if [ -n "${AUDITOR_FAKE_PREPEND:-}" ]; then\n'
        '  PATH="$AUDITOR_FAKE_PREPEND:$PATH"; export PATH\n'
        "fi\n"
        'case "${HOME:-}" in\n'
        '  ""|/*) ;;\n'
        '  *) HOME="$PWD/$HOME"; export HOME ;;\n'
        "esac\n"
        'exec /bin/bash "$@"\n',
    )
    return launcher


def _decoy_git(directory: Path, marker: Path) -> None:
    """Write a ``git`` that records that it ran and then fails."""
    directory.mkdir()
    _write_shell_script(
        directory / "git",
        f'#!/bin/sh\necho decoy >> "{marker}"\nexit 1\n',
    )


@_POSIX_ONLY
def test_effective_path_beats_a_launcher_that_prepends_a_real_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "BASH", str(_fake_launcher(tmp_path)))
    monkeypatch.setattr(module, "_BASH_IS_LAUNCHER", True)
    decoy_marker = tmp_path / "decoy-called"
    _decoy_git(tmp_path / "launcher-bin", decoy_marker)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shim_marker = tmp_path / "shim-called"
    _network_git_shim(bin_dir / "git", marker=shim_marker)
    wanted = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"
    overrides: dict[str, str | None] = {"AUDITOR_FAKE_PREPEND": str(tmp_path / "launcher-bin")}

    # Control: a PATH handed over only through the environment loses to the launcher,
    # which is exactly the failure seen on the hosted Windows runners.
    control_home = tmp_path / "control-home"
    control_home.mkdir()
    control = _run_bootstrap(
        _bootstrap_script(), control_home, path=wanted, env_overrides=overrides
    )
    assert decoy_marker.is_file(), "the launcher did not put the decoy git first"
    assert not shim_marker.exists()
    assert "class=DNS" not in control.stderr
    decoy_marker.unlink()

    home = tmp_path / "home"
    home.mkdir()
    completed = _run_bootstrap(
        _bootstrap_script(), home, effective_path=wanted, env_overrides=overrides
    )

    assert not decoy_marker.exists(), "the launcher's git ran instead of the fake git"
    assert "fetch" in shim_marker.read_text().split()
    assert completed.returncode == 13
    assert "class=DNS" in completed.stderr


@_POSIX_ONLY
def test_effective_path_hides_git_from_a_launcher_that_prepends_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "BASH", str(_fake_launcher(tmp_path)))
    monkeypatch.setattr(module, "_BASH_IS_LAUNCHER", True)
    decoy_marker = tmp_path / "decoy-called"
    _decoy_git(tmp_path / "launcher-bin", decoy_marker)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _python_shim(bin_dir)
    overrides: dict[str, str | None] = {"AUDITOR_FAKE_PREPEND": str(tmp_path / "launcher-bin")}

    control_home = tmp_path / "control-home"
    control_home.mkdir()
    control = _run_bootstrap(
        _bootstrap_script(),
        control_home,
        repo_url=str(tmp_path / "missing"),
        path=str(bin_dir),
        env_overrides=overrides,
    )
    # The launcher's git is found, so the missing-git check is bypassed. How far the
    # script then gets is irrelevant; it must not report the git that the test removed.
    assert control.returncode != 10
    assert "git is required" not in control.stderr

    home = tmp_path / "home"
    home.mkdir()
    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        repo_url=str(tmp_path / "missing"),
        effective_path=str(bin_dir),
        env_overrides=overrides,
    )

    assert completed.returncode == 10
    assert "git is required" in completed.stderr
    assert not decoy_marker.exists()


@_POSIX_ONLY
def test_prelude_delivers_a_relative_home_past_a_launcher_that_absolutizes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys.modules[__name__], "BASH", str(_fake_launcher(tmp_path)))

    # Control: the environment cannot deliver a relative HOME. The script sees an
    # absolute path under the working directory, which is the signature in the CI log.
    control = _run_bootstrap(
        _bootstrap_script(),
        tmp_path / "control-home",
        env_overrides={"HOME": "relative-home", "XDG_CACHE_HOME": None},
        cwd=tmp_path,
    )
    assert "HOME must be an absolute path" not in control.stderr
    assert "inside the current working directory" in control.stderr

    completed = _run_bootstrap(
        _bootstrap_script(),
        tmp_path / "home",
        env_overrides={"XDG_CACHE_HOME": None},
        cwd=tmp_path,
        prelude="export HOME=relative-home\nunset XDG_CACHE_HOME",
    )

    assert completed.returncode == 18
    assert "HOME must be an absolute path" in completed.stderr
    assert not (tmp_path / "relative-home").exists()


def test_bootstrap_clones_when_its_staging_path_exceeds_the_windows_limit(
    tmp_path: Path,
) -> None:
    remote = _make_remote(tmp_path)
    sha = _remote_sha(remote)
    home = tmp_path / "home"
    home.mkdir()
    # Size the cache directory so the deepest loose object in the staging clone is three
    # characters beyond the Windows limit while the finished checkout stays below it: the
    # staging directory name ``.tmp-<sha>.XXXXXX`` loses its 5-character prefix and
    # 7-character suffix (12 characters) when it is renamed to the bare SHA.
    tail = "/".join(
        (
            "python-desktop-release-auditor",
            "repos",
            f".tmp-{sha}.XXXXXX",
            ".git",
            "objects",
            "ab",
            "c" * 38,
        )
    )
    target = _WINDOWS_MAX_PATH_CHARS + 3
    padding = target - len(str(tmp_path)) - 1 - 1 - len(tail)
    assert padding >= 1, "the temporary directory is already too deep for this scenario"
    cache = tmp_path / ("c" * padding)
    assert len(str(cache / tail)) == target

    completed = _run_bootstrap(
        _bootstrap_script(),
        home,
        repo_url=str(remote),
        revision=sha,
        env_overrides={"XDG_CACHE_HOME": str(cache)},
    )

    assert completed.returncode == 0, completed.stderr
    assert "ENGINE_READY (cloned)" in completed.stdout
    checkout = cache / "python-desktop-release-auditor" / "repos" / sha
    assert (checkout / ".git").is_dir()
    assert max(len(str(entry)) for entry in checkout.rglob("*")) <= _WINDOWS_MAX_PATH_CHARS

    # Prove the fetch really wrote an object at a staging path beyond the Windows limit.
    # A local fetch of this small fixture receives a pack that Git unpacks into loose
    # objects; ``init`` and ``checkout`` create none, so every loose object was written
    # while the checkout still lived under ``.tmp-<sha>.XXXXXX`` and survived the rename.
    loose_objects = [
        path
        for path in (checkout / ".git" / "objects").glob("??/*")
        if path.is_file() and re.fullmatch(r"[0-9a-f]{38}", path.name)
    ]
    assert loose_objects, "git fetch wrote no loose objects; the path scenario was not exercised"
    deepest = max(loose_objects, key=lambda path: len(str(path)))
    assert len(str(deepest)) <= _WINDOWS_MAX_PATH_CHARS
    staging_length = len(str(deepest)) + len(f".tmp-{sha}.XXXXXX") - len(sha)
    assert staging_length > _WINDOWS_MAX_PATH_CHARS
    assert staging_length == target
    if os.name == "nt":
        assert _git_config_environment() == {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.longpaths",
            "GIT_CONFIG_VALUE_0": "true",
        }


def test_bootstrap_environment_resolves_a_native_home(tmp_path: Path) -> None:
    """The restricted environment must keep native ``Path.home()`` working.

    ``_run_bootstrap`` deliberately replaces ``HOME`` for Git Bash, but the
    embedded sanitizer runs under native Python. On Windows ``Path.home()``
    ignores ``HOME`` and reads ``USERPROFILE`` (or ``HOMEDRIVE`` + ``HOMEPATH``);
    when those were absent, the sanitizer failed closed and the bootstrap
    printed no ``[redacted]`` detail. This runs the exact environment through
    native Python.
    """
    home = tmp_path / "home"
    home.mkdir()
    env = _bootstrap_environment(home, os.environ.get("PATH", ""))

    completed = subprocess.run(
        [sys.executable, "-c", "from pathlib import Path; print(Path.home())"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        shell=False,
    )

    assert completed.returncode == 0, completed.stderr
    resolved = completed.stdout.strip()
    assert resolved, "Path.home() produced no value"
    assert Path(resolved).is_absolute(), resolved
    # The synthetic Git Bash cache variables are still what the bootstrap sees.
    assert env["HOME"] == _to_bash_path(str(home))
    assert env["XDG_CACHE_HOME"] == _to_bash_path(str(home / ".cache"))
    if os.name == "nt":
        assert re.match(r"^[A-Za-z]:[\\/]", resolved), resolved
        profile = os.environ.get("USERPROFILE")
        assert profile, "the parent process has no USERPROFILE to preserve"
        assert Path(resolved).resolve() == Path(profile).resolve()
    else:
        assert Path(resolved).resolve() == home.resolve()
