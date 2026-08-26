"""Core diagnostic checks for DevHealth CLI.

Every public function here returns a plain ``dict`` built with
``collections.OrderedDict``-friendly insertion order (Python dicts
preserve insertion order since 3.7) so that both the text report and
the JSON report are deterministic.

Functions are written as small, pure-ish units around a few
system-call "seams" (``shutil.which``, ``shutil.disk_usage``,
``os.environ``) so tests can monkeypatch just those seams instead of
depending on the real machine's installed tools or disk state.
"""

from __future__ import annotations

import os
import platform
import shutil
import sys
from typing import Dict, Iterable, List

from devhealth.config import DevHealthConfig

STATUS_PASS = "pass"
STATUS_FAIL = "fail"
STATUS_WARN = "warn"


# ---------------------------------------------------------------------------
# Python diagnostics
# ---------------------------------------------------------------------------

def check_python() -> Dict[str, object]:
    """Inspect the running Python interpreter.

    This check always passes: if this code is executing at all, a
    working Python interpreter is present. It exists to *report*
    interpreter details, not to gate pass/fail.
    """
    version_info = sys.version_info
    return {
        "version": f"{version_info.major}.{version_info.minor}.{version_info.micro}",
        "major": version_info.major,
        "minor": version_info.minor,
        "micro": version_info.micro,
        "implementation": platform.python_implementation(),
        "executable": sys.executable,
        "status": STATUS_PASS,
    }


# ---------------------------------------------------------------------------
# Disk space diagnostics
# ---------------------------------------------------------------------------

def check_disk(
    config: DevHealthConfig,
    path: str | None = None,
    usage_provider=shutil.disk_usage,
) -> Dict[str, object]:
    """Inspect free disk space on the volume containing ``path``.

    ``usage_provider`` defaults to ``shutil.disk_usage`` but can be
    swapped out in tests (it must accept a path and return an object
    with ``total``, ``used`` and ``free`` attributes, matching the
    ``shutil.disk_usage`` contract).
    """
    target_path = path or os.getcwd()

    try:
        usage = usage_provider(target_path)
    except OSError as exc:
        return {
            "path": target_path,
            "error": f"Could not read disk usage: {exc}",
            "status": STATUS_FAIL,
        }

    total_gb = _bytes_to_gb(usage.total)
    used_gb = _bytes_to_gb(usage.used)
    free_gb = _bytes_to_gb(usage.free)
    free_percent = round((usage.free / usage.total) * 100, 1) if usage.total else 0.0

    status = (
        STATUS_PASS
        if free_percent >= config.minimum_free_disk_percent
        else STATUS_FAIL
    )

    return {
        "path": target_path,
        "total_gb": total_gb,
        "used_gb": used_gb,
        "free_gb": free_gb,
        "free_percent": free_percent,
        "minimum_required_percent": config.minimum_free_disk_percent,
        "status": status,
    }


def _bytes_to_gb(num_bytes: int) -> float:
    return round(num_bytes / (1024 ** 3), 1)


# ---------------------------------------------------------------------------
# Environment variable diagnostics
# ---------------------------------------------------------------------------

def check_environment(
    config: DevHealthConfig,
    environ: Dict[str, str] | None = None,
) -> Dict[str, object]:
    """Report whether required environment variables are set.

    Only presence/absence is reported -- never the value -- so that
    secrets stored in environment variables are never leaked in a
    report. ``environ`` defaults to ``os.environ`` but can be
    injected for tests.
    """
    env = environ if environ is not None else os.environ

    variables: Dict[str, bool] = {}
    for name in config.required_environment_variables:
        variables[name] = name in env and env[name] != ""

    missing = [name for name, present in variables.items() if not present]
    status = STATUS_PASS if not missing else STATUS_FAIL

    return {
        "variables": variables,
        "missing": missing,
        "status": status,
    }


# ---------------------------------------------------------------------------
# Developer tool diagnostics
# ---------------------------------------------------------------------------

def check_tools(
    config: DevHealthConfig,
    which=shutil.which,
) -> Dict[str, object]:
    """Detect whether required and optional developer tools are on PATH.

    Uses ``shutil.which`` (safe, does not assume fixed install
    locations, works on Windows/macOS/Linux) rather than hard-coded
    paths. ``which`` can be swapped out in tests.
    """
    required_results = {name: which(name) is not None for name in config.required_tools}
    optional_results = {name: which(name) is not None for name in config.optional_tools}

    missing_required = [name for name, found in required_results.items() if not found]
    status = STATUS_PASS if not missing_required else STATUS_FAIL

    return {
        "required": required_results,
        "optional": optional_results,
        "missing_required": missing_required,
        "status": status,
    }


# ---------------------------------------------------------------------------
# Aggregate report
# ---------------------------------------------------------------------------

def run_all_checks(
    config: DevHealthConfig,
    disk_path: str | None = None,
    environ: Dict[str, str] | None = None,
    which=shutil.which,
    usage_provider=shutil.disk_usage,
) -> Dict[str, object]:
    """Run every diagnostic check and assemble the full report data.

    The returned dict's key order is fixed (python, disk,
    environment, developer_tools, overall_status) to keep both report
    renderers deterministic.
    """
    python_result = check_python()
    disk_result = check_disk(config, path=disk_path, usage_provider=usage_provider)
    environment_result = check_environment(config, environ=environ)
    tools_result = check_tools(config, which=which)

    statuses = [
        python_result["status"],
        disk_result["status"],
        environment_result["status"],
        tools_result["status"],
    ]
    overall_status = STATUS_PASS if all(s == STATUS_PASS for s in statuses) else STATUS_FAIL

    return {
        "python": python_result,
        "disk": disk_result,
        "environment": environment_result,
        "developer_tools": tools_result,
        "overall_status": overall_status,
    }


def collect_missing_required_tools(report: Dict[str, object]) -> List[str]:
    """Convenience accessor used by the CLI to decide on exit codes."""
    return list(report["developer_tools"]["missing_required"])
