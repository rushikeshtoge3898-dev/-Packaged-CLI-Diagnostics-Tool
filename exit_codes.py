"""Centralized exit codes for the DevHealth CLI.

Keeping exit codes in one place makes the program's contract with the
shell (and with CI systems) explicit and easy to test.
"""

# All diagnostics ran and every check passed.
SUCCESS = 0

# Diagnostics ran successfully, but at least one check failed
# (for example, low disk space or a missing required tool).
DIAGNOSTIC_FAILURE = 1

# The configuration file could not be loaded or parsed
# (missing file, invalid path, malformed JSON, invalid schema).
CONFIG_ERROR = 2

# A required dependency/tool needed to run diagnostics themselves
# (as opposed to a diagnostic *result*) is missing.
DEPENDENCY_ERROR = 3


def describe(code: int) -> str:
    """Return a short human-readable description of an exit code.

    Used by --help output and by tests that want to assert on the
    meaning of a code rather than a bare integer.
    """
    descriptions = {
        SUCCESS: "All checks passed",
        DIAGNOSTIC_FAILURE: "One or more diagnostics failed",
        CONFIG_ERROR: "Configuration error",
        DEPENDENCY_ERROR: "Required dependency/tool missing",
    }
    return descriptions.get(code, "Unknown exit code")
