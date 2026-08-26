"""Tests for devhealth.diagnostics.

All checks that depend on the real machine (installed tools, disk
usage, environment variables) are exercised through injected fakes so
the test suite behaves identically on any developer's computer,
regardless of what is actually installed.
"""

from __future__ import annotations

from collections import namedtuple

from devhealth.config import DevHealthConfig
from devhealth.diagnostics import (
    check_disk,
    check_environment,
    check_python,
    check_tools,
    collect_missing_required_tools,
    run_all_checks,
)

_DiskUsage = namedtuple("_DiskUsage", ["total", "used", "free"])


def make_config(**overrides) -> DevHealthConfig:
    defaults = dict(
        minimum_free_disk_percent=15,
        required_environment_variables=["PATH", "MY_TEST_VAR"],
        required_tools=["git", "python"],
        optional_tools=["gcc", "node"],
    )
    defaults.update(overrides)
    return DevHealthConfig(**defaults)


# ---------------------------------------------------------------------------
# Python diagnostics
# ---------------------------------------------------------------------------

def test_check_python_reports_pass_and_expected_fields():
    result = check_python()
    assert result["status"] == "pass"
    assert result["executable"]
    assert result["implementation"]
    assert isinstance(result["major"], int)


# ---------------------------------------------------------------------------
# Disk diagnostics
# ---------------------------------------------------------------------------

def test_check_disk_passes_when_free_space_above_threshold():
    config = make_config(minimum_free_disk_percent=10)

    def fake_usage(path):
        total = 100 * (1024 ** 3)
        free = 50 * (1024 ** 3)  # 50% free
        used = total - free
        return _DiskUsage(total=total, used=used, free=free)

    result = check_disk(config, path="/fake", usage_provider=fake_usage)

    assert result["status"] == "pass"
    assert result["free_percent"] == 50.0
    assert result["total_gb"] == 100.0


def test_check_disk_fails_when_free_space_below_threshold():
    config = make_config(minimum_free_disk_percent=50)

    def fake_usage(path):
        total = 100 * (1024 ** 3)
        free = 5 * (1024 ** 3)  # 5% free
        used = total - free
        return _DiskUsage(total=total, used=used, free=free)

    result = check_disk(config, path="/fake", usage_provider=fake_usage)

    assert result["status"] == "fail"
    assert result["free_percent"] == 5.0


def test_check_disk_handles_os_error_gracefully():
    config = make_config()

    def failing_usage(path):
        raise OSError("disk not accessible")

    result = check_disk(config, path="/fake", usage_provider=failing_usage)

    assert result["status"] == "fail"
    assert "error" in result


# ---------------------------------------------------------------------------
# Environment diagnostics
# ---------------------------------------------------------------------------

def test_check_environment_passes_when_all_variables_present():
    config = make_config(required_environment_variables=["PATH", "MY_TEST_VAR"])
    fake_env = {"PATH": "/usr/bin", "MY_TEST_VAR": "value"}

    result = check_environment(config, environ=fake_env)

    assert result["status"] == "pass"
    assert result["missing"] == []
    assert result["variables"]["PATH"] is True


def test_check_environment_never_leaks_values():
    config = make_config(required_environment_variables=["SECRET_TOKEN"])
    fake_env = {"SECRET_TOKEN": "super-secret-value"}

    result = check_environment(config, environ=fake_env)

    rendered = str(result)
    assert "super-secret-value" not in rendered
    assert result["variables"]["SECRET_TOKEN"] is True


def test_check_environment_fails_when_variable_missing():
    config = make_config(required_environment_variables=["PATH", "MISSING_VAR"])
    fake_env = {"PATH": "/usr/bin"}

    result = check_environment(config, environ=fake_env)

    assert result["status"] == "fail"
    assert result["missing"] == ["MISSING_VAR"]


# ---------------------------------------------------------------------------
# Tool diagnostics (missing dependency scenario)
# ---------------------------------------------------------------------------

def test_check_tools_reports_installed_and_missing_tools():
    config = make_config(required_tools=["git", "python"], optional_tools=["gcc"])

    def fake_which(name):
        installed = {"git": "/usr/bin/git", "python": "/usr/bin/python"}
        return installed.get(name)

    result = check_tools(config, which=fake_which)

    assert result["status"] == "pass"
    assert result["required"]["git"] is True
    assert result["required"]["python"] is True
    assert result["optional"]["gcc"] is False


def test_check_tools_fails_when_required_tool_missing():
    """Simulates the 'missing dependency' scenario: Git is unavailable."""
    config = make_config(required_tools=["git", "python"], optional_tools=[])

    def fake_which(name):
        if name == "git":
            return None  # Git not found
        return "/usr/bin/python"

    result = check_tools(config, which=fake_which)

    assert result["status"] == "fail"
    assert result["required"]["git"] is False
    assert "git" in result["missing_required"]


# ---------------------------------------------------------------------------
# Aggregate report
# ---------------------------------------------------------------------------

def test_run_all_checks_overall_pass(monkeypatch):
    config = make_config(
        required_environment_variables=["PATH"],
        required_tools=["git"],
        optional_tools=[],
        minimum_free_disk_percent=10,
    )

    def fake_usage(path):
        total = 100 * (1024 ** 3)
        free = 50 * (1024 ** 3)
        return _DiskUsage(total=total, used=total - free, free=free)

    def fake_which(name):
        return "/usr/bin/git"

    report = run_all_checks(
        config,
        disk_path="/fake",
        environ={"PATH": "/usr/bin"},
        which=fake_which,
        usage_provider=fake_usage,
    )

    assert report["overall_status"] == "pass"
    assert list(report.keys()) == [
        "python",
        "disk",
        "environment",
        "developer_tools",
        "overall_status",
    ]
    assert collect_missing_required_tools(report) == []


def test_run_all_checks_overall_fail_on_missing_tool():
    config = make_config(
        required_environment_variables=["PATH"],
        required_tools=["git"],
        optional_tools=[],
        minimum_free_disk_percent=10,
    )

    def fake_usage(path):
        total = 100 * (1024 ** 3)
        free = 50 * (1024 ** 3)
        return _DiskUsage(total=total, used=total - free, free=free)

    def fake_which(name):
        return None  # nothing installed

    report = run_all_checks(
        config,
        disk_path="/fake",
        environ={"PATH": "/usr/bin"},
        which=fake_which,
        usage_provider=fake_usage,
    )

    assert report["overall_status"] == "fail"
    assert collect_missing_required_tools(report) == ["git"]
