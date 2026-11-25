# SOVEREIGN INDIVIDUAL LICENSE - Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Preflight integration tests for the Phase 0 drift/port/key checks."""

import os
import socket
from pathlib import Path

from dayzconfigmaster.server.instance_preflight import InstancePreflightChecker


def _minimal_instance(root: Path, instance_id: int = 1) -> Path:
    inst = root / f"instance_{instance_id}"
    (inst / "profiles").mkdir(parents=True)
    (inst / "mpmissions" / "dayzOffline.chernarusplus" / "storage_1" / "data").mkdir(parents=True)
    (inst / f"serverDZ_{instance_id}.cfg").write_text(
        'hostname = "test"; password = ""; passwordAdmin = "";',
        encoding="utf-8",
    )
    (inst / "mpmissions" / "dayzOffline.chernarusplus" / "cfggameplaydescription.xml").write_text(
        "<cfg></cfg>", encoding="utf-8"
    )
    return inst


def _minimal_base(root: Path) -> Path:
    base = root / "base"
    (base / "dta").mkdir(parents=True)
    (base / "DayZServer").write_bytes(b"binary")
    (base / "mpmissions" / "dayzOffline.chernarusplus").mkdir(parents=True)
    (base / "addons").mkdir()
    (base / "battleye").mkdir()
    (base / "dayz.gproj").write_text("g", encoding="utf-8")
    (base / "dayzsetting.xml").write_text("x", encoding="utf-8")
    (base / "steam_appid.txt").write_text("221100", encoding="utf-8")
    (base / "libsteam_api.so").write_bytes(b"l")
    (base / "steamclient.so").write_bytes(b"s")
    return base


def _link(inst: Path, base: Path) -> None:
    for name in ("dayz.gproj", "dayzsetting.xml", "steam_appid.txt",
                 "addons", "dta", "battleye", "libsteam_api.so", "steamclient.so"):
        os.symlink(base / name, inst / name)


def test_preflight_reports_drift_when_base_updated(tmp_path: Path) -> None:
    base = _minimal_base(tmp_path)
    inst = _minimal_instance(tmp_path)
    _link(inst, base)
    os.symlink(base / "DayZServer", inst / "DayZServer")
    # Stale binary copy that predates the current base install.
    (inst / "DayZServer_instance_1").write_bytes(b"ancient v1.27 bytes")
    checker = InstancePreflightChecker(
        instance_root=inst,
        instance_id=1,
        base_server_dir=base,
    )
    result = checker.run()
    drift_rules = [i.rule for i in result.issues if i.rule.startswith("drift-")]
    assert "drift-stale-binary" in drift_rules
    assert result.has_errors


def test_preflight_reports_port_in_use(tmp_path: Path) -> None:
    base = _minimal_base(tmp_path)
    inst = _minimal_instance(tmp_path)
    _link(inst, base)
    os.symlink(base / "DayZServer", inst / "DayZServer")
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    try:
        checker = InstancePreflightChecker(
            instance_root=inst,
            instance_id=1,
            base_server_dir=base,
            ports=(port,),
        )
        result = checker.run()
        assert any(i.rule == "port-in-use" for i in result.issues)
    finally:
        probe.close()


def test_preflight_reports_missing_mod_key(tmp_path: Path) -> None:
    base = _minimal_base(tmp_path)
    inst = _minimal_instance(tmp_path)
    _link(inst, base)
    os.symlink(base / "DayZServer", inst / "DayZServer")
    mod = tmp_path / "mod"
    (mod / "keys").mkdir(parents=True)
    (mod / "keys" / "coolmod.bikey").write_text("k", encoding="utf-8")
    (inst / "keys").mkdir()
    checker = InstancePreflightChecker(
        instance_root=inst,
        instance_id=1,
        base_server_dir=base,
        mod_paths=(str(mod),),
    )
    result = checker.run()
    assert any(i.rule == "mod-keys-missing" for i in result.issues)
