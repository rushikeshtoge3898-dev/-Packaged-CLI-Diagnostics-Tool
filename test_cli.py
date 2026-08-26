"""CLI-level tests for DevHealth CLI.

These tests call ``devhealth.cli.main`` directly (rather than
spawning a subprocess) so they run quickly and portably on Windows,
macOS, and Linux alike. Where a test needs to control diagnostic
results, it monkeypatches ``devhealth.cli.run_all_checks`` so the
outcome does not depend on tools actually installed on the test
machine.
"""

from __future__ import annotations

import io
import json

import pytest

from devhealth import cli, exit_codes


def run_cli(argv, monkeypatch=None):
    stdout = io.StringIO()
    stderr = io.StringIO()
    code = cli.main(argv, stdout=stdout, stderr=stderr)
    return code, stdout.getvalue(), stderr.getvalue()


def _passing_report():
    return {
        "python": {
            "version": "3.12.5",
            "major": 3,
            "minor": 12,
            "micro": 5,
            "implementation": "CPython",
            "executable": "/usr/bin/python3",
            "status": "pass",
        },
        "disk": {
            "path": "/fake",
            "total_gb": 100.0,
            "used_gb": 50.0,
            "free_gb": 50.0,
            "free_percent": 50.0,
            "minimum_required_percent": 15,
            "status": "pass",
        },
        "environment": {
            "variables": {"PATH": True},
            "missing": [],
            "status": "pass",
        },
        "developer_tools": {
            "required": {"git": True, "python": True},
            "optional": {"gcc": False},
            "missing_required": [],
            "status": "pass",
        },
        "overall_status": "pass",
    }


def _failing_report_missing_tool():
    report = _passing_report()
    report["developer_tools"] = {
        "required": {"git": False, "python": True},
        "optional": {"gcc": False},
        "missing_required": ["git"],
        "status": "fail",
    }
    report["overall_status"] = "fail"
    return report


# ---------------------------------------------------------------------------
# Test 1: Successful diagnostics
# ---------------------------------------------------------------------------

def test_successful_diagnostics_exit_code_and_output(monkeypatch):
    monkeypatch.setattr(cli, "run_all_checks", lambda config: _passing_report())

    code, out, err = run_cli([])

    assert code == exit_codes.SUCCESS
    assert "DEVHEALTH ENVIRONMENT REPORT" in out
    assert "Overall Status: PASS" in out
    assert err == ""


def test_successful_diagnostics_json_output_is_valid(monkeypatch):
    monkeypatch.setattr(cli, "run_all_checks", lambda config: _passing_report())

    code, out, err = run_cli(["--json"])

    assert code == exit_codes.SUCCESS
    parsed = json.loads(out)
    assert parsed["overall_status"] == "pass"
    assert parsed["python"]["status"] == "pass"


# ---------------------------------------------------------------------------
# Test 2: Missing dependency
# ---------------------------------------------------------------------------

def test_missing_required_tool_reported_and_no_crash(monkeypatch):
    monkeypatch.setattr(cli, "run_all_checks", lambda config: _failing_report_missing_tool())

    code, out, err = run_cli([])

    assert code == exit_codes.DEPENDENCY_ERROR
    assert "Not Found" in out
    assert "Overall Status: FAIL" in out
    # No traceback should ever reach the user.
    assert "Traceback" not in out
    assert "Traceback" not in err


def test_missing_required_tool_json_reflects_status(monkeypatch):
    monkeypatch.setattr(cli, "run_all_checks", lambda config: _failing_report_missing_tool())

    code, out, err = run_cli(["--json"])

    assert code == exit_codes.DEPENDENCY_ERROR
    parsed = json.loads(out)
    assert parsed["developer_tools"]["missing_required"] == ["git"]


# ---------------------------------------------------------------------------
# Test 3: Malformed configuration path
# ---------------------------------------------------------------------------

def test_nonexistent_config_path_returns_config_error():
    code, out, err = run_cli(["--config", "this/path/does/not/exist.json"])

    assert code == exit_codes.CONFIG_ERROR
    assert "Configuration error" in err
    assert "Traceback" not in err
    assert out == ""


def test_malformed_json_config_returns_config_error(tmp_path):
    bad_config = tmp_path / "bad.json"
    bad_config.write_text("{ not valid json", encoding="utf-8")

    code, out, err = run_cli(["--config", str(bad_config)])

    assert code == exit_codes.CONFIG_ERROR
    assert "Configuration error" in err
    assert "invalid JSON" in err


# ---------------------------------------------------------------------------
# Additional useful tests
# ---------------------------------------------------------------------------

def test_version_flag_exits_zero_and_prints_version(capsys):
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--version"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "devhealth" in captured.out


def test_help_flag_exits_zero(capsys):
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--help"])
    assert exc_info.value.code == 0


def test_output_flag_writes_report_to_file(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "run_all_checks", lambda config: _passing_report())
    output_file = tmp_path / "report.json"

    code, out, err = run_cli(["--json", "--output", str(output_file)])

    assert code == exit_codes.SUCCESS
    assert out == ""  # nothing printed to stdout when writing to a file
    written = json.loads(output_file.read_text(encoding="utf-8"))
    assert written["overall_status"] == "pass"


def test_diagnostic_failure_without_missing_tools_returns_failure_code(monkeypatch):
    report = _passing_report()
    report["disk"]["status"] = "fail"
    report["overall_status"] = "fail"
    monkeypatch.setattr(cli, "run_all_checks", lambda config: report)

    code, out, err = run_cli([])

    assert code == exit_codes.DIAGNOSTIC_FAILURE
