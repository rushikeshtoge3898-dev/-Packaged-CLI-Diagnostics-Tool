"""Configuration loading and validation for DevHealth CLI.

The configuration file controls which environment variables and
developer tools are checked, and what disk-space threshold counts
as healthy. This module is responsible for turning a path on disk
into a validated, in-memory configuration object -- and for failing
*safely* (clear error, no traceback) whenever the input is bad.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import List


class ConfigError(Exception):
    """Raised for any problem loading or validating configuration.

    The CLI layer catches this exception and turns it into a clean
    error message plus exit_codes.CONFIG_ERROR, instead of letting a
    raw traceback reach the user.
    """


# Sensible defaults used when the user does not supply --config.
DEFAULT_MINIMUM_FREE_DISK_PERCENT = 15
DEFAULT_REQUIRED_ENVIRONMENT_VARIABLES = ["PATH", "TEMP", "USERPROFILE"]
DEFAULT_REQUIRED_TOOLS = ["git", "python", "pip"]
DEFAULT_OPTIONAL_TOOLS = ["gcc", "node", "docker"]


@dataclass(frozen=True)
class DevHealthConfig:
    """Validated configuration used to drive diagnostics."""

    minimum_free_disk_percent: float = DEFAULT_MINIMUM_FREE_DISK_PERCENT
    required_environment_variables: List[str] = field(
        default_factory=lambda: list(DEFAULT_REQUIRED_ENVIRONMENT_VARIABLES)
    )
    required_tools: List[str] = field(
        default_factory=lambda: list(DEFAULT_REQUIRED_TOOLS)
    )
    optional_tools: List[str] = field(
        default_factory=lambda: list(DEFAULT_OPTIONAL_TOOLS)
    )


def default_config() -> DevHealthConfig:
    """Return the built-in default configuration."""
    return DevHealthConfig()


def load_config(path: str | None) -> DevHealthConfig:
    """Load and validate a DevHealthConfig from a JSON file.

    If ``path`` is None, the built-in defaults are returned. Any
    problem reading or validating the file is raised as ConfigError
    with a message suitable for direct display to the user.
    """
    if path is None:
        return default_config()

    raw_text = _read_file(path)
    data = _parse_json(raw_text, path)
    return _validate(data, path)


def _read_file(path: str) -> str:
    if not os.path.exists(path):
        raise ConfigError(f"Configuration file not found: {path}")
    if os.path.isdir(path):
        raise ConfigError(f"Configuration path is a directory, not a file: {path}")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    except OSError as exc:
        raise ConfigError(f"Could not read configuration file '{path}': {exc}") from exc


def _parse_json(raw_text: str, path: str) -> dict:
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"Configuration file '{path}' contains invalid JSON: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise ConfigError(
            f"Configuration file '{path}' must contain a JSON object at the top level."
        )
    return data


def _validate(data: dict, path: str) -> DevHealthConfig:
    minimum_free_disk_percent = data.get(
        "minimum_free_disk_percent", DEFAULT_MINIMUM_FREE_DISK_PERCENT
    )
    if not isinstance(minimum_free_disk_percent, (int, float)) or isinstance(
        minimum_free_disk_percent, bool
    ):
        raise ConfigError(
            f"'minimum_free_disk_percent' in '{path}' must be a number."
        )
    if not (0 <= minimum_free_disk_percent <= 100):
        raise ConfigError(
            f"'minimum_free_disk_percent' in '{path}' must be between 0 and 100."
        )

    required_environment_variables = _validate_string_list(
        data, "required_environment_variables", DEFAULT_REQUIRED_ENVIRONMENT_VARIABLES, path
    )
    required_tools = _validate_string_list(
        data, "required_tools", DEFAULT_REQUIRED_TOOLS, path
    )
    optional_tools = _validate_string_list(
        data, "optional_tools", DEFAULT_OPTIONAL_TOOLS, path
    )

    return DevHealthConfig(
        minimum_free_disk_percent=float(minimum_free_disk_percent),
        required_environment_variables=required_environment_variables,
        required_tools=required_tools,
        optional_tools=optional_tools,
    )


def _validate_string_list(
    data: dict, key: str, default: List[str], path: str
) -> List[str]:
    value = data.get(key, default)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"'{key}' in '{path}' must be a list of strings.")
    return list(value)
