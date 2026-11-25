# SOVEREIGN INDIVIDUAL LICENSE - Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Tests for pre-launch port and mod-key checks (Phase 0.2.4/0.2.5)."""

import socket
from pathlib import Path

from dayzconfigmaster.server.port_key_check import (
    check_port,
    check_ports,
    collect_mod_keys,
    missing_mod_keys,
    sync_mod_keys,
)


def _make_mod(root: Path, name: str, keys):
    mod = root / name
    keys_dir = mod / "keys"
    keys_dir.mkdir(parents=True)
    for key in keys:
        (keys_dir / f"{key}.bikey").write_text("key", encoding="utf-8")
    return mod


def test_check_port_free_then_used() -> None:
    # Bind a UDP socket to a specific port, then verify check_port reports it.
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    try:
        assert check_port(port, "udp").in_use is True
        assert port in [s.port for s in check_ports([port], "udp")]
    finally:
        probe.close()
    # After release the port should probe free (bind on 0.0.0.0 succeeds).
    assert check_port(port, "udp").in_use is False


def test_collect_mod_keys_both_layouts(tmp_path: Path) -> None:
    flat = _make_mod(tmp_path, "FlatMod", ["flatkey"])
    wrapped = tmp_path / "WrappedMod"
    (wrapped / "@RealName" / "keys").mkdir(parents=True)
    (wrapped / "@RealName" / "keys" / "wrappedkey.bikey").write_text("k", encoding="utf-8")
    found = collect_mod_keys([str(flat), str(wrapped)])
    assert "flatkey" in found
    assert "wrappedkey" in found


def test_missing_and_sync_mod_keys(tmp_path: Path) -> None:
    mod = _make_mod(tmp_path, "mymod", ["alpha", "beta"])
    inst = tmp_path / "inst"
    (inst / "keys").mkdir(parents=True)
    (inst / "keys" / "alpha.bikey").write_text("k", encoding="utf-8")

    missing = missing_mod_keys(inst, [str(mod)])
    assert set(missing) == {"beta"}

    result = sync_mod_keys(inst, [str(mod)])
    assert result["copied"] == ["beta"]
    assert (inst / "keys" / "beta.bikey").exists()
    # Re-running: nothing new to copy.
    again = sync_mod_keys(inst, [str(mod)])
    assert again["copied"] == []
    assert "alpha" in again["skipped"] and "beta" in again["skipped"]


def test_sync_mod_keys_dry_run(tmp_path: Path) -> None:
    mod = _make_mod(tmp_path, "mymod", ["gamma"])
    inst = tmp_path / "inst"
    (inst / "keys").mkdir(parents=True)
    result = sync_mod_keys(inst, [str(mod)], dry_run=True)
    assert result["missing"] == ["gamma"]
    assert not (inst / "keys" / "gamma.bikey").exists()
