# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Workshop/steamcmd tests (audit item 4.4).

Discovery order, missing-steamcmd handling, and download command
construction — all with mocked subprocess (no network, no real steamcmd).
"""

import subprocess
from pathlib import Path

from dayzconfigmaster.workshop import api as workshop_api
from dayzconfigmaster.workshop.api import SteamWorkshopAPI, discover_steamcmd_dir
from dayzconfigmaster.workshop.steamcmd import BaseSteamCmd


def _make_fake_steamcmd(root: Path, name: str = "steamcmd.sh") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    launcher = root / name
    launcher.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    return root


# ---------------------------------------------------------------- discovery


def test_discovery_env_override_wins(tmp_path, monkeypatch) -> None:
    env_dir = _make_fake_steamcmd(tmp_path / "envdir")
    monkeypatch.setenv("DCM_STEAMCMD_PATH", str(env_dir))
    monkeypatch.setattr(workshop_api.shutil, "which", lambda n: None)
    assert discover_steamcmd_dir() == env_dir


def test_discovery_path_lookup_when_no_env(tmp_path, monkeypatch) -> None:
    bindir = _make_fake_steamcmd(tmp_path / "bin")
    monkeypatch.delenv("DCM_STEAMCMD_PATH", raising=False)
    monkeypatch.setattr(workshop_api.shutil, "which",
                        lambda n: str(bindir / "steamcmd"))
    assert discover_steamcmd_dir() == bindir


def test_discovery_rejects_empty_dir(tmp_path, monkeypatch) -> None:
    """A directory without an actual launcher file must never be 'found'
    (the original bug: repo symlink -> empty dir counted as installed)."""
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("DCM_STEAMCMD_PATH", str(empty))
    monkeypatch.setattr(workshop_api.shutil, "which", lambda n: None)
    # Also ensure home-based fallbacks do not resolve on this box.
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "nohome")
    assert discover_steamcmd_dir() is None


def test_discovery_plain_steamcmd_file_without_sh(tmp_path, monkeypatch) -> None:
    d = _make_fake_steamcmd(tmp_path / "sc", name="steamcmd")
    monkeypatch.setenv("DCM_STEAMCMD_PATH", str(d))
    monkeypatch.setattr(workshop_api.shutil, "which", lambda n: None)
    assert discover_steamcmd_dir() == d


# ------------------------------------------------------- missing steamcmd


def test_download_fails_honestly_without_steamcmd(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("DCM_STEAMCMD_PATH", str(tmp_path / "missing"))
    monkeypatch.setattr(workshop_api.shutil, "which", lambda n: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "nohome")
    api = SteamWorkshopAPI()
    ok, msg = api.download_item("1234", install_dir=str(tmp_path),
                                use_steamcmd=True)
    assert ok is False
    assert "SteamCMD installation not found" in msg


# ------------------------------------------------ command construction


def test_download_workshop_item_command_construction(tmp_path, monkeypatch) -> None:
    root = _make_fake_steamcmd(tmp_path / "sc")
    cmd_obj = BaseSteamCmd(str(root))
    captured = {}

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["timeout"] = kwargs.get("timeout")

        class R:
            stdout = "Success item updated"
            stderr = ""
            returncode = 0

        return R()

    monkeypatch.setattr(subprocess, "run", fake_run)
    ok, msg = cmd_obj.download_workshop_item("999", install_dir=str(tmp_path / "mods"))
    assert ok is True, msg
    cmd = captured["cmd"]
    assert cmd[0].endswith("steamcmd.sh")
    assert cmd[1:3] == ["+login", "anonymous"]
    assert "+force_install_dir" in cmd
    assert str((tmp_path / "mods").resolve()) in cmd
    # DayZ app id + item id + quit terminate the script.
    assert cmd[-4:] == ["+workshop_download_item", "221100", "999", "+quit"]


def test_download_reports_failure_output(tmp_path, monkeypatch) -> None:
    root = _make_fake_steamcmd(tmp_path / "sc")
    cmd_obj = BaseSteamCmd(str(root))

    def fake_run(cmd, **kwargs):
        class R:
            stdout = ""
            stderr = "ERROR! Failed App Install"
            returncode = 1

        return R()

    monkeypatch.setattr(subprocess, "run", fake_run)
    ok, msg = cmd_obj.download_workshop_item("999")
    assert ok is False
    assert "Failed App Install" in msg


def test_download_timeout_message(tmp_path, monkeypatch) -> None:
    root = _make_fake_steamcmd(tmp_path / "sc")
    cmd_obj = BaseSteamCmd(str(root))

    def fake_run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout", 0))

    monkeypatch.setattr(subprocess, "run", fake_run)
    ok, msg = cmd_obj.download_workshop_item("999")
    assert ok is False
    assert "timed out" in msg.lower()


def test_base_steamcmd_missing_exe_returns_error(tmp_path) -> None:
    empty = tmp_path / "nothing"
    empty.mkdir()
    cmd_obj = BaseSteamCmd(str(empty))
    ok, msg = cmd_obj.download_workshop_item("999")
    assert ok is False
    assert "not found" in msg
