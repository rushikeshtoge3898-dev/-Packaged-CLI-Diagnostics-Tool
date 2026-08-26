"""Tests for devhealth.config."""

from __future__ import annotations

import json

import pytest

from devhealth.config import ConfigError, DevHealthConfig, load_config, default_config


def test_default_config_used_when_no_path_given():
    config = load_config(None)
    assert isinstance(config, DevHealthConfig)
    assert config == default_config()
    assert config.minimum_free_disk_percent == 15
    assert "PATH" in config.required_environment_variables


def test_load_valid_config(tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(
        json.dumps(
            {
                "minimum_free_disk_percent": 25,
                "required_environment_variables": ["PATH"],
                "required_tools": ["git"],
                "optional_tools": ["docker"],
            }
        ),
        encoding="utf-8",
    )

    config = load_config(str(config_file))

    assert config.minimum_free_disk_percent == 25.0
    assert config.required_environment_variables == ["PATH"]
    assert config.required_tools == ["git"]
    assert config.optional_tools == ["docker"]


def test_missing_config_file_raises_clear_error():
    with pytest.raises(ConfigError, match="not found"):
        load_config("this/path/does/not/exist/config.json")


def test_config_path_that_is_a_directory_raises_clear_error(tmp_path):
    with pytest.raises(ConfigError, match="directory"):
        load_config(str(tmp_path))


def test_malformed_json_raises_clear_error(tmp_path):
    config_file = tmp_path / "bad.json"
    config_file.write_text("{ this is not valid json ", encoding="utf-8")

    with pytest.raises(ConfigError, match="invalid JSON"):
        load_config(str(config_file))


def test_non_object_json_raises_clear_error(tmp_path):
    config_file = tmp_path / "list.json"
    config_file.write_text(json.dumps([1, 2, 3]), encoding="utf-8")

    with pytest.raises(ConfigError, match="JSON object"):
        load_config(str(config_file))


def test_invalid_minimum_free_disk_percent_type_raises(tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"minimum_free_disk_percent": "a lot"}), encoding="utf-8")

    with pytest.raises(ConfigError, match="minimum_free_disk_percent"):
        load_config(str(config_file))


def test_invalid_minimum_free_disk_percent_range_raises(tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"minimum_free_disk_percent": 150}), encoding="utf-8")

    with pytest.raises(ConfigError, match="between 0 and 100"):
        load_config(str(config_file))


def test_invalid_tool_list_type_raises(tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"required_tools": "git"}), encoding="utf-8")

    with pytest.raises(ConfigError, match="required_tools"):
        load_config(str(config_file))


def test_invalid_tool_list_item_type_raises(tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"required_tools": ["git", 123]}), encoding="utf-8")

    with pytest.raises(ConfigError, match="required_tools"):
        load_config(str(config_file))


def test_partial_config_falls_back_to_defaults_for_missing_keys(tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"minimum_free_disk_percent": 5}), encoding="utf-8")

    config = load_config(str(config_file))

    assert config.minimum_free_disk_percent == 5.0
    assert config.required_tools == ["git", "python", "pip"]
