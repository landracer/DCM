# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Tests for per-instance serverDZ.cfg configuration overrides."""

from pathlib import Path

import pytest

from dayzconfigmaster.config.per_instance_config import (
    InstanceServerConfig,
    PerInstanceConfigManager,
)
from dayzconfigmaster.config.cfg_generator import generate_instance_cfgs


class _MockVar:
    """Tiny Tkinter-Variable stand-in for cfg_generator tests."""

    def __init__(self, value: str) -> None:
        self._value = value

    def get(self) -> str:
        return self._value


@pytest.fixture
def tmp_instance(tmp_path: Path) -> Path:
    """Return a temporary instance root."""
    return tmp_path / "server1"


def test_instance_server_config_round_trip(tmp_instance: Path) -> None:
    """Per-instance server config can be saved and loaded intact."""
    mgr = PerInstanceConfigManager(tmp_instance)
    config = InstanceServerConfig(
        hostname="Alteria PVP",
        max_players=40,
        password="secret",
        server_time_acceleration=6.0,
    )
    mgr.save_server_config(config)

    loaded = mgr.load_server_config()
    assert loaded.hostname == "Alteria PVP"
    assert loaded.max_players == 40
    assert loaded.password == "secret"
    assert loaded.server_time_acceleration == 6.0
    assert loaded.password_admin is None


def test_instance_server_config_empty_when_missing(tmp_instance: Path) -> None:
    """Loading a missing config returns an empty override object."""
    mgr = PerInstanceConfigManager(tmp_instance)
    config = mgr.load_server_config()
    assert isinstance(config, InstanceServerConfig)
    assert config.to_dict() == {}


def test_apply_overrides_keeps_base_when_none() -> None:
    """Overrides with None values do not replace base config values."""
    base = {
        "name": "DayZ Server",
        "max_players": 60,
        "password": "",
        "server_time_acceleration": 1.0,
    }
    overrides = InstanceServerConfig(max_players=100)
    merged = overrides.apply_overrides(base)
    assert merged["name"] == "DayZ Server"
    assert merged["max_players"] == 100
    assert merged["password"] == ""
    assert merged["server_time_acceleration"] == 1.0


def test_apply_overrides_changes_name_key() -> None:
    """The hostname override maps to the 'name' base key used by the generator."""
    base = {"name": "DayZ Server"}
    overrides = InstanceServerConfig(hostname="Custom Name")
    merged = overrides.apply_overrides(base)
    assert merged["name"] == "Custom Name"


def test_generate_instance_cfgs_uses_per_instance_overrides(
    tmp_path: Path,
) -> None:
    """generate_instance_cfgs applies per-instance server config overrides."""
    instance_root = tmp_path / "server2"
    mgr = PerInstanceConfigManager(instance_root)
    mgr.save_server_config(
        InstanceServerConfig(
            hostname="Instance Two",
            max_players=20,
            password="pw2",
            server_time_acceleration=12.0,
        )
    )

    instances = [
        {
            "id": _MockVar("2"),
            "game_port": _MockVar("2304"),
            "query_port": _MockVar("2305"),
            "map": _MockVar("Alteria"),
            "profile": _MockVar("profiles"),
            "mod_paths": _MockVar("@3296994216"),
        }
    ]

    configs = generate_instance_cfgs(
        "DayZ Server",
        {
            "max_players": 60,
            "password": "",
            "password_admin": "",
            "description": "",
            "enable_whitelist": "0 (No)",
            "map_size": 2000,
            "server_time": "SystemTime",
            "server_time_acceleration": 1.0,
            "server_night_time_acceleration": 1.0,
            "server_time_persistent": "0 (No)",
            "disable_von": "0 (No)",
            "von_codec_quality": 20,
            "disable_3rd_person": "0 (No)",
            "disable_crosshair": "0 (No)",
            "disable_personal_light": "1 (Yes)",
            "lighting_config": "0 (Bright)",
            "shard_id": "",
            "guaranteed_updates": 1,
            "login_queue_concurrent_players": 5,
            "login_queue_max_players": 500,
            "storage_auto_fix": "1 (Yes)",
            "verify_signatures": "2 (Verify)",
            "force_same_build": "1 (Yes)",
            "mod_paths": "",
            "game_mode": "Survival",
        },
        instances,
        resolved_maps={"Alteria": "alteria"},
        resolved_mods={2: "@3296994216"},
        resolved_server_configs={2: mgr.load_server_config()},
    )

    cfg = configs[2]
    assert 'hostname = "Instance Two"' in cfg
    assert "maxPlayers = 20" in cfg
    assert 'password = "pw2"' in cfg
    assert "serverTimeAcceleration = 12.0" in cfg
    assert "maxPlayers = 60" not in cfg


def test_generate_instance_cfgs_falls_back_to_base_when_no_overrides(
    tmp_path: Path,
) -> None:
    """Without overrides, generate_instance_cfgs uses base config values."""
    instances = [
        {
            "id": _MockVar("1"),
            "game_port": _MockVar("2302"),
            "query_port": _MockVar("2303"),
            "map": _MockVar(""),
            "profile": _MockVar("profiles"),
            "mod_paths": _MockVar(""),
        }
    ]

    configs = generate_instance_cfgs(
        "DayZ Server",
        {
            "max_players": 60,
            "password": "",
            "password_admin": "",
            "description": "",
            "enable_whitelist": "0 (No)",
            "map_size": 2000,
            "server_time": "SystemTime",
            "server_time_acceleration": 1.0,
            "server_night_time_acceleration": 1.0,
            "server_time_persistent": "0 (No)",
            "disable_von": "0 (No)",
            "von_codec_quality": 20,
            "disable_3rd_person": "0 (No)",
            "disable_crosshair": "0 (No)",
            "disable_personal_light": "1 (Yes)",
            "lighting_config": "0 (Bright)",
            "shard_id": "",
            "guaranteed_updates": 1,
            "login_queue_concurrent_players": 5,
            "login_queue_max_players": 500,
            "storage_auto_fix": "1 (Yes)",
            "verify_signatures": "2 (Verify)",
            "force_same_build": "1 (Yes)",
            "mod_paths": "",
            "game_mode": "Survival",
        },
        instances,
    )

    cfg = configs[1]
    assert 'hostname = "DayZ Server"' in cfg
    assert "maxPlayers = 60" in cfg
    assert "serverTimeAcceleration = 1.0" in cfg
