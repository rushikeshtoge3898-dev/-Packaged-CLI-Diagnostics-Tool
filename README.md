# DevHealth CLI – Developer Environment Diagnostics Tool

A packaged, cross-platform command-line tool that inspects a machine's
developer environment (Python setup, disk space, environment
variables, and installed developer tools) and produces a deterministic
health report in both human-readable and JSON form.

Built as a Python Software Engineering internship project.

---

## Overview

`devhealth` is a small diagnostics utility you run from a terminal. It
answers a simple question — **"Is this machine set up correctly for
development?"** — by checking:

- The Python interpreter in use (version, implementation, path)
- Free disk space against a configurable minimum threshold
- Whether important developer-related environment variables are set
  (without ever printing their values)
- Whether common developer tools (Git, Python, pip, GCC, Node.js,
  Docker, etc.) are available on `PATH`

It prints a clean report to the terminal, can emit machine-readable
JSON for CI pipelines, and returns a distinct exit code for each class
of outcome so it can be scripted reliably.

---

## Features

- ✅ Modern, installable Python package (`pyproject.toml`, `src/` layout)
- ✅ Console entry point — just type `devhealth`
- ✅ Human-readable **and** JSON reports
- ✅ Configurable via a JSON config file (thresholds, required tools, etc.)
- ✅ Deterministic output ordering (safe to diff or assert on in CI)
- ✅ Meaningful exit codes for scripting/CI
- ✅ Never prints secret values — only whether a variable is set
- ✅ Cross-platform: Windows, macOS, and Linux
- ✅ Full `pytest` suite using mocks, so tests don't depend on what's
  actually installed on the machine running them
- ✅ Zero third-party runtime dependencies (standard library only)

---

## Technologies

- **Python 3.11+** (standard library only at runtime)
- **argparse** for the CLI
- **pytest** for testing (dev dependency only)
- **pyproject.toml** / **setuptools** for packaging
- **JSON** for structured reports and configuration

---

## Project Structure

```text
devhealth-cli/
│
├── pyproject.toml            # Package metadata, build config, console entry point
├── README.md                 # This file
├── LICENSE                   # MIT license
├── .gitignore
│
├── src/
│   └── devhealth/
│       ├── __init__.py       # Package version
│       ├── cli.py            # argparse entry point, wiring, exit-code logic
│       ├── diagnostics.py    # Python/disk/env/tools checks (testable, mockable)
│       ├── config.py         # JSON config loading & validation
│       ├── report.py         # Text and JSON report rendering
│       └── exit_codes.py     # Centralized exit code constants
│
├── tests/
│   ├── __init__.py
│   ├── test_diagnostics.py   # Unit tests for each diagnostic check
│   ├── test_cli.py           # CLI-level tests (success, missing tool, bad config)
│   └── test_config.py        # Config loading/validation tests
│
├── config/
│   └── config.example.json   # Example configuration file
│
└── reports/
    ├── sample-report.txt     # Example human-readable output
    └── sample-report.json    # Example JSON output
```

---

## Installation (Windows + PyCharm)

### 1. Create and activate a virtual environment

```bash
python -m venv .venv
```

Activate it (Windows, cmd or PowerShell):

```bash
.venv\Scripts\activate
```

On macOS/Linux, activation is instead `source .venv/bin/activate`.

### 2. Install the package in editable mode

```bash
python -m pip install --upgrade pip
pip install -e .
```

For development (to also get `pytest`):

```bash
pip install -e ".[dev]"
```

### 3. Verify the CLI is installed

```bash
devhealth --version
```

---

## Usage

```bash
devhealth                      # Run all diagnostics, print a human-readable report
devhealth --json               # Print the report as JSON
devhealth --config path.json   # Use a custom configuration file
devhealth --output report.json # Write the report to a file instead of stdout
devhealth --verbose            # Print extra diagnostic detail (e.g. which config was used)
devhealth --help               # Show usage help
devhealth --version            # Show the installed version
```

### Example: human-readable report

```text
========================================
      DEVHEALTH ENVIRONMENT REPORT
========================================

Python
----------------------------------------
Version       : 3.12.5
Executable    : C:\Python312\python.exe
Implementation: CPython
Status        : PASS

Disk Space
----------------------------------------
Total         : 512.0 GB
Used          : 328.0 GB
Free          : 184.0 GB
Free %        : 35.9%
Status        : PASS

Environment
----------------------------------------
PATH          : SET
TEMP          : SET
USERPROFILE   : SET
Status        : PASS

Developer Tools
----------------------------------------
Git           : Installed
Python        : Installed
pip           : Installed
GCC           : Not Found
Node.js       : Installed
Docker        : Not Found
Status        : PASS

========================================
Overall Status: PASS
========================================
```

See [`reports/sample-report.txt`](reports/sample-report.txt) and
[`reports/sample-report.json`](reports/sample-report.json) for full
sample outputs (clearly labeled as illustrative samples).

---

## Configuration

`devhealth` uses sensible built-in defaults, but you can override them
with a JSON file passed via `--config`. See
[`config/config.example.json`](config/config.example.json):

```json
{
    "minimum_free_disk_percent": 15,
    "required_environment_variables": [
        "PATH",
        "TEMP",
        "USERPROFILE"
    ],
    "required_tools": [
        "git",
        "python",
        "pip"
    ],
    "optional_tools": [
        "gcc",
        "node",
        "docker"
    ]
}
```

| Key | Meaning |
| --- | --- |
| `minimum_free_disk_percent` | Minimum free-disk percentage that still counts as healthy |
| `required_environment_variables` | Variables checked for *presence only* — values are never printed |
| `required_tools` | Tools whose absence causes a failing/dependency-error result |
| `optional_tools` | Tools that are reported but never cause a failure if missing |

Configuration problems (missing file, invalid path, malformed JSON,
invalid values) are reported with a clear, single-line error message —
never a raw Python traceback.

---

## Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | All checks passed |
| `1` | Diagnostics ran, but one or more checks failed (e.g. low disk space) |
| `2` | Configuration error (missing/invalid/malformed config file) |
| `3` | A required developer tool is missing |

These are defined in [`src/devhealth/exit_codes.py`](src/devhealth/exit_codes.py)
and make the tool safe to use in scripts and CI pipelines, e.g.:

```bash
devhealth --json --output report.json
if [ $? -ne 0 ]; then
  echo "Environment check failed"
fi
```

---

## Running Tests

```bash
pytest
pytest -v
```

The suite covers:

- **Successful diagnostics** — all checks pass, exit code `0`
- **Missing dependency** — a required tool (e.g. Git) is unavailable,
  reported cleanly, correct exit code, no crash
- **Malformed configuration** — missing file, invalid path, and
  malformed JSON all produce clear errors and exit code `2`

All tests use dependency injection (fake `shutil.which`, fake disk
usage, fake environment dicts) so results are identical regardless of
what is actually installed on the machine running the tests.

---

## Creating a Sample Report Yourself

```bash
devhealth --output my-report.txt
devhealth --json --output my-report.json
```

---

## Future Improvements

- CI/CD integration (GitHub Actions workflow to run `pytest` on every push)
- HTML report output
- More developer-tool checks (e.g. Java, Rust, Docker Compose, kubectl)
- Structured logging
- A small plugin architecture so new checks can be added without
  touching `diagnostics.py`
- Basic performance diagnostics (CPU count, memory)

---

## License

MIT — see [LICENSE](LICENSE).
