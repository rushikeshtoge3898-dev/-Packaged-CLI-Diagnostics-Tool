"""Report rendering for DevHealth CLI.

Two renderers are provided:

* ``render_text`` -- a professional, human-readable terminal report.
* ``render_json`` -- a machine-readable JSON report with a fixed key
  order, suitable for piping into other tools or CI systems.

Both renderers are pure functions of the report dict produced by
``devhealth.diagnostics.run_all_checks`` -- they perform no I/O and
no system calls, which keeps them trivial to unit test.
"""

from __future__ import annotations

import json
from typing import Dict

_WIDTH = 40
_LABEL_WIDTH = 14


def render_text(report: Dict[str, object]) -> str:
    """Render the diagnostics report as a human-readable string."""
    lines = []
    lines.append("=" * _WIDTH)
    lines.append(_center("DEVHEALTH ENVIRONMENT REPORT"))
    lines.append("=" * _WIDTH)
    lines.append("")

    lines.extend(_render_python_section(report["python"]))
    lines.append("")
    lines.extend(_render_disk_section(report["disk"]))
    lines.append("")
    lines.extend(_render_environment_section(report["environment"]))
    lines.append("")
    lines.extend(_render_tools_section(report["developer_tools"]))
    lines.append("")

    lines.append("=" * _WIDTH)
    lines.append(f"Overall Status: {report['overall_status'].upper()}")
    lines.append("=" * _WIDTH)

    return "\n".join(lines) + "\n"


def render_json(report: Dict[str, object]) -> str:
    """Render the diagnostics report as pretty-printed, valid JSON."""
    return json.dumps(report, indent=2, sort_keys=False) + "\n"


# ---------------------------------------------------------------------------
# Internal section renderers
# ---------------------------------------------------------------------------

def _center(text: str) -> str:
    return text.center(_WIDTH)


def _row(label: str, value: object) -> str:
    return f"{label:<{_LABEL_WIDTH}}: {value}"


def _render_python_section(python: Dict[str, object]) -> list[str]:
    lines = ["Python", "-" * _WIDTH]
    lines.append(_row("Version", python["version"]))
    lines.append(_row("Executable", python["executable"]))
    lines.append(_row("Implementation", python["implementation"]))
    lines.append(_row("Status", python["status"].upper()))
    return lines


def _render_disk_section(disk: Dict[str, object]) -> list[str]:
    lines = ["Disk Space", "-" * _WIDTH]
    if "error" in disk:
        lines.append(_row("Error", disk["error"]))
        lines.append(_row("Status", disk["status"].upper()))
        return lines
    lines.append(_row("Total", f"{disk['total_gb']} GB"))
    lines.append(_row("Used", f"{disk['used_gb']} GB"))
    lines.append(_row("Free", f"{disk['free_gb']} GB"))
    lines.append(_row("Free %", f"{disk['free_percent']}%"))
    lines.append(_row("Status", disk["status"].upper()))
    return lines


def _render_environment_section(environment: Dict[str, object]) -> list[str]:
    lines = ["Environment", "-" * _WIDTH]
    for name, present in environment["variables"].items():
        lines.append(_row(name, "SET" if present else "NOT SET"))
    lines.append(_row("Status", environment["status"].upper()))
    return lines


def _render_tools_section(tools: Dict[str, object]) -> list[str]:
    lines = ["Developer Tools", "-" * _WIDTH]
    for name, found in tools["required"].items():
        lines.append(_row(_display_name(name), "Installed" if found else "Not Found"))
    for name, found in tools["optional"].items():
        lines.append(_row(_display_name(name), "Installed" if found else "Not Found"))
    lines.append(_row("Status", tools["status"].upper()))
    return lines


def _display_name(tool_name: str) -> str:
    """Map lowercase tool identifiers to friendlier display labels."""
    overrides = {
        "git": "Git",
        "python": "Python",
        "pip": "pip",
        "gcc": "GCC",
        "node": "Node.js",
        "docker": "Docker",
        "java": "Java",
        "code": "VS Code",
    }
    return overrides.get(tool_name, tool_name)
