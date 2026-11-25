# SOVEREIGN INDIVIDUAL LICENSE - Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Tests for version fingerprinting + drift detection (Phase 0.2.2 / 5.1)."""

import os
import time
from pathlib import Path

from dayzconfigmaster.server.version_fingerprint import (
    compute_base_fingerprint,
    compute_pbo_inventory_hash,
    instance_binary_state,
    latest_rpt_version,
    parse_version_from_rpt,
    stale_instance_binaries,
)
from dayzconfigmaster.server.drift_check import check_instance_drift


def _make_base(root: Path) -> Path:
    base = root / "DayZServer"
    (base / "dta").mkdir(parents=True)
    (base / "dta" / "data.pbo").write_bytes(b"x" * 10)
    (base / "DayZServer").write_bytes(b"binary")
    (base / "mpmissions" / "dayzOffline.chernarusplus").mkdir(parents=True)
    (base / "mpmissions" / "dayzOffline.nasdara").mkdir(parents=True)
    (base / "addons").mkdir()
    (base / "battleye").mkdir()
    (base / "dayz.gproj").write_text("g", encoding="utf-8")
    (base / "dayzsetting.xml").write_text("x", encoding="utf-8")
    (base / "steam_appid.txt").write_text("221100", encoding="utf-8")
    (base / "libsteam_api.so").write_bytes(b"l")
    (base / "steamclient.so").write_bytes(b"s")
    return base


def _link_required(inst: Path, base: Path) -> None:
    for name in ("dayz.gproj", "dayzsetting.xml", "steam_appid.txt",
                 "addons", "dta", "battleye", "libsteam_api.so", "steamclient.so"):
        os.symlink(base / name, inst / name)


def test_fingerprint_changes_when_binary_changes(tmp_path: Path) -> None:
    base = _make_base(tmp_path)
    first = compute_base_fingerprint(base)
    assert "chernarusplus" in first.stock_maps
    assert "nasdara" in first.stock_maps
    time.sleep(0.02)
    (base / "DayZServer").write_bytes(b"new binary content")
    second = compute_base_fingerprint(base)
    assert first.token != second.token


def test_pbo_inventory_hash(tmp_path: Path) -> None:
    dta = tmp_path / "dta"
    dta.mkdir()
    (dta / "a.pbo").write_bytes(b"123")
    (dta / "b.pbo").write_bytes(b"45")
    h1 = compute_pbo_inventory_hash(dta)
    assert h1.startswith("2:")
    (dta / "c.pbo").write_bytes(b"6")
    assert compute_pbo_inventory_hash(dta) != h1


def test_parse_and_latest_rpt(tmp_path: Path) -> None:
    rpt = tmp_path / "x.RPT"
    rpt.write_text("Date 2026-11-24 12:00\nVersion 1.30.164289.70\nrest", encoding="utf-8")
    assert parse_version_from_rpt(rpt) == "1.30.164289.70"
    assert latest_rpt_version(tmp_path) == "1.30.164289.70"


def test_stale_binary_detected(tmp_path: Path) -> None:
    base = _make_base(tmp_path)
    inst = tmp_path / "inst"
    inst.mkdir()
    (inst / "DayZServer_instance_1").write_bytes(b"old v1.27 binary different size")
    stale = stale_instance_binaries(inst, base)
    assert [p.name for p in stale] == ["DayZServer_instance_1"]


def test_symlink_binary_not_flagged(tmp_path: Path) -> None:
    base = _make_base(tmp_path)
    inst = tmp_path / "inst"
    inst.mkdir()
    os.symlink(base / "DayZServer", inst / "DayZServer")
    state = instance_binary_state(inst, base)
    assert state["DayZServer"]["kind"] == "symlink"
    assert stale_instance_binaries(inst, base) == []


def test_drift_finds_stale_binary_and_shared_steam(tmp_path: Path) -> None:
    base = _make_base(tmp_path)
    inst = tmp_path / "inst"
    inst.mkdir()
    _link_required(inst, base)
    (inst / "DayZServer_instance_1").write_bytes(b"stale binary bytes here")
    os.symlink(base / "dta", inst / "Steam")  # any base-target symlink named Steam
    report = check_instance_drift(inst, base, manifest_fingerprint_token="")
    fix_ids = {f.fix_id for f in report.findings}
    assert "STALE_BINARY" in fix_ids
    assert "SHARED_RUNTIME_STATE" in fix_ids


def test_drift_base_updated_token_mismatch(tmp_path: Path) -> None:
    base = _make_base(tmp_path)
    inst = tmp_path / "inst"
    inst.mkdir()
    _link_required(inst, base)
    os.symlink(base / "DayZServer", inst / "DayZServer")
    report = check_instance_drift(inst, base, manifest_fingerprint_token="v3:OLDTOKEN")
    assert report.has_errors
    assert any(f.fix_id == "BASE_UPDATED" for f in report.findings)


def test_clean_instance_has_no_errors(tmp_path: Path) -> None:
    base = _make_base(tmp_path)
    inst = tmp_path / "inst"
    inst.mkdir()
    _link_required(inst, base)
    os.symlink(base / "DayZServer", inst / "DayZServer")
    from dayzconfigmaster.server.version_fingerprint import compute_base_fingerprint
    token = compute_base_fingerprint(base).token
    report = check_instance_drift(inst, base, manifest_fingerprint_token=token)
    assert not report.has_errors, report.summary_lines()
