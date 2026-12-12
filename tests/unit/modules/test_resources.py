"""Resource and path module tests."""

from __future__ import annotations

from pathlib import Path

from tests.support.context import make_context

from release_doctor.domain.enums import CheckStatus, Confidence, FindingStatus, Severity, SkipReason
from release_doctor.modules.resources import ResourcesModule
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "projects"


def run_resources(fixture: Path, target: str = "windows-x64"):
    catalog = build_default_catalog()
    context = make_context(fixture, target=parse_target(target))
    return ResourcesModule(catalog).run(context)


def checks_by_id(result):
    return {check.check_id: check for check in result.checks}


def test_missing_literal_resource_is_failed_high() -> None:
    result = run_resources(FIXTURES / "missing_literal_resource")
    missing = [finding for finding in result.findings if finding.rule_id == "RES-001"]
    assert len(missing) == 1
    assert missing[0].status is FindingStatus.FAILED
    assert missing[0].severity is Severity.HIGH
    assert missing[0].confidence is Confidence.HIGH
    assert missing[0].file == "main.py"
    assert missing[0].location is not None
    assert checks_by_id(result)["RES-001"].status is CheckStatus.FAILED


def test_relative_resource_is_cwd_warning() -> None:
    result = run_resources(FIXTURES / "missing_literal_resource")
    cwd = [finding for finding in result.findings if finding.rule_id == "RES-002"]
    assert len(cwd) == 1
    assert cwd[0].status is FindingStatus.WARNING
    assert cwd[0].severity is Severity.MEDIUM
    assert cwd[0].confidence is Confidence.MEDIUM


def test_dynamic_path_is_warning_not_missing() -> None:
    result = run_resources(FIXTURES / "dynamic_resource_path")
    rule_ids = {finding.rule_id for finding in result.findings}
    assert "RES-007" in rule_ids
    assert "RES-001" not in rule_ids
    dynamic = [finding for finding in result.findings if finding.rule_id == "RES-007"]
    assert all(finding.status is FindingStatus.WARNING for finding in dynamic)
    assert all(finding.severity is Severity.LOW for finding in dynamic)
    assert checks_by_id(result)["RES-007"].status is CheckStatus.WARNING


def test_unlisted_pyinstaller_data_is_warning() -> None:
    result = run_resources(FIXTURES / "unlisted_pyinstaller_data")
    findings = [finding for finding in result.findings if finding.rule_id == "RES-003"]
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.HIGH
    assert findings[0].confidence is Confidence.MEDIUM
    assert findings[0].file == "main.py"
    assert findings[0].title == ("Resource is not covered by statically visible PyInstaller datas")
    assert "--add-data" in findings[0].description
    assert checks_by_id(result)["RES-003"].status is CheckStatus.WARNING


def test_healthy_resources_have_no_findings() -> None:
    result = run_resources(FIXTURES / "healthy_resources")
    assert result.findings == ()
    checks = checks_by_id(result)
    assert checks["RES-001"].status is CheckStatus.PASSED
    assert checks["RES-002"].status is CheckStatus.PASSED
    assert checks["RES-003"].status is CheckStatus.PASSED
    assert checks["RES-004"].status is CheckStatus.NOT_APPLICABLE


def test_onefile_write_is_reported() -> None:
    result = run_resources(FIXTURES / "onefile_meipass_write")
    findings = [finding for finding in result.findings if finding.rule_id == "RES-004"]
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.MEDIUM
    assert findings[0].confidence is Confidence.MEDIUM
    assert checks_by_id(result)["RES-004"].status is CheckStatus.WARNING


def test_broken_pyqt6_resource_portion() -> None:
    result = run_resources(FIXTURES / "broken_pyqt6")
    rule_ids = {finding.rule_id for finding in result.findings}
    assert {"RES-001", "RES-002"} <= rule_ids


def test_non_pyinstaller_checks_are_not_applicable() -> None:
    result = run_resources(FIXTURES / "missing_literal_resource")
    checks = checks_by_id(result)
    assert checks["RES-003"].status is CheckStatus.NOT_APPLICABLE
    assert checks["RES-004"].status is CheckStatus.NOT_APPLICABLE


def test_absolute_path_is_reported(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        'open("C:/dev/app/assets/logo.png", "rb")\n', encoding="utf-8"
    )
    result = run_resources(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "RES-006"]
    assert len(findings) == 1
    assert findings[0].severity is Severity.MEDIUM
    assert findings[0].confidence is Confidence.HIGH
    assert not any(finding.rule_id == "RES-001" for finding in result.findings)


def test_external_config_escape_is_reported(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text('open("../config.json", "rb")\n', encoding="utf-8")
    result = run_resources(tmp_path)
    rule_ids = {finding.rule_id for finding in result.findings}
    assert "RES-005" in rule_ids
    assert "RES-002" in rule_ids
    assert "RES-001" not in rule_ids


def test_spec_missing_data_source_is_reported(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text(
        "a = Analysis(['main.py'], datas=[('assets/missing.png', 'assets')])\n"
        "exe = EXE(a.scripts)\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "RES-001"]
    assert len(findings) == 1
    assert findings[0].file == "app.spec"
    assert findings[0].status is FindingStatus.FAILED


def test_spec_absolute_path_is_reported(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text(
        "a = Analysis(['main.py'], pathex=['C:\\\\dev\\\\app'], datas=[])\nexe = EXE(a.scripts)\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "RES-006"]
    assert len(findings) == 1
    assert findings[0].file == "app.spec"


def test_spec_glob_is_dynamic(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text(
        "a = Analysis(['main.py'], datas=['assets/*.png'])\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "RES-007"]
    assert len(findings) == 1
    assert "glob pattern" in findings[0].evidence[0].summary


def test_spec_unresolved_expression_is_dynamic(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text(
        "import glob\na = Analysis(['main.py'], datas=glob.glob('assets/*'))\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "RES-007"]
    assert len(findings) == 1
    assert "could not be resolved statically" in findings[0].evidence[0].summary


def test_spec_missing_runtime_hook_is_reported(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text(
        "a = Analysis(['main.py'], runtime_hooks=['hooks/missing.py'])\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "RES-001"]
    assert len(findings) == 1
    assert findings[0].file == "app.spec"


def test_malformed_spec_is_controlled(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text("a = Analysis([\n", encoding="utf-8")
    result = run_resources(tmp_path)
    check = checks_by_id(result)["RES-003"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.INPUT_NOT_PROVIDED
    assert any("could not be parsed" in note for note in result.notes)


def test_unknown_onefile_mode_is_skipped(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text("a = Analysis(['main.py'], datas=[])\n", encoding="utf-8")
    result = run_resources(tmp_path)
    check = checks_by_id(result)["RES-004"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.PROFILE_AMBIGUOUS


def test_source_parse_error_is_reported_without_crashing(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "broken.py").write_text("def broken(:\n", encoding="utf-8")
    result = run_resources(tmp_path)
    assert result.status is CheckStatus.ERROR
    assert result.errors
    assert any(
        finding.rule_id == "SYS-003" and finding.status is FindingStatus.ERROR
        for finding in result.findings
    )


def test_results_are_deterministic() -> None:
    first = run_resources(FIXTURES / "unlisted_pyinstaller_data")
    second = run_resources(FIXTURES / "unlisted_pyinstaller_data")
    projection = lambda result: (  # noqa: E731
        [(finding.rule_id, finding.file, finding.fingerprint) for finding in result.findings],
        [(check.check_id, check.status.value) for check in result.checks],
    )
    assert projection(first) == projection(second)


def test_glob_datas_covers_resource(tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "logo.png").write_text("logo", encoding="utf-8")
    (tmp_path / "main.py").write_text(
        '(Path(__file__).parent / "assets" / "logo.png").read_bytes()\n',
        encoding="utf-8",
    )
    (tmp_path / "app.spec").write_text(
        "a = Analysis(['main.py'], datas=['assets/*.png'])\nexe = EXE(a.scripts)\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    assert not any(finding.rule_id == "RES-003" for finding in result.findings)


def test_collect_call_lowers_data_confidence(tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "logo.png").write_text("logo", encoding="utf-8")
    (tmp_path / "main.py").write_text(
        '(Path(__file__).parent / "assets" / "logo.png").read_bytes()\n',
        encoding="utf-8",
    )
    (tmp_path / "app.spec").write_text(
        "from PyInstaller.utils.hooks import collect_data_files\n"
        "collected = collect_data_files('pkg')\n"
        "a = Analysis(['main.py'], datas=collected)\n"
        "exe = EXE(a.scripts)\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "RES-003"]
    assert len(findings) == 1
    assert findings[0].confidence is Confidence.LOW


def test_meipass_read_is_checked_against_datas(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        '(Path(sys._MEIPASS) / "assets" / "logo.png").read_bytes()\n',
        encoding="utf-8",
    )
    (tmp_path / "app.spec").write_text(
        "a = Analysis(['main.py'], datas=[])\nexe = EXE(a.scripts)\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "RES-003"]
    assert len(findings) == 1


def test_onedir_meipass_write_is_not_applicable(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        '(Path(sys._MEIPASS) / "cache" / "settings.json").write_text("{}")\n',
        encoding="utf-8",
    )
    (tmp_path / "app.spec").write_text(
        "a = Analysis(['main.py'], datas=[])\n"
        "exe = EXE(a.scripts)\n"
        "coll = COLLECT(exe, a.binaries)\n",
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    assert not any(finding.rule_id == "RES-004" for finding in result.findings)
    assert checks_by_id(result)["RES-004"].status is CheckStatus.NOT_APPLICABLE


def test_home_config_is_not_flagged(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        '(Path.home() / ".config" / "app" / "settings.json").read_text()\n',
        encoding="utf-8",
    )
    result = run_resources(tmp_path)
    flagged = {"RES-002", "RES-005", "RES-006"}
    assert not any(finding.rule_id in flagged for finding in result.findings)
