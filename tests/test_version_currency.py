# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Version-currency snapshot tests (audit 0.2.8 / 5.4 banner backend)."""

from pathlib import Path

import pytest

from dayzconfigmaster.server.deployment_pipeline import (
    InstanceCurrency,
    compute_instance_currency,
)


@pytest.fixture()
def fake_base(tmp_path: Path) -> Path:
    base = tmp_path / "base"
    (base / "mpmissions" / "dayzOffline.chernarusplus").mkdir(parents=True)
    (base / "addons").mkdir()
    (base / "dta").mkdir()
    for name in ("dayz.gproj", "dayzsetting.xml", "steam_appid.txt",
                 "libsteam_api.so", "steamclient.so"):
        (base / name).write_text("x", encoding="utf-8")
    exe = base / "DayZServer"
    exe.write_bytes(b"\x7fELFfake")
    exe.chmod(0o755)
    return base


def _link_instance(root: Path, base: Path) -> None:
    root.mkdir(parents=True)
    for name in ("dayz.gproj", "dayzsetting.xml", "steam_appid.txt",
                 "libsteam_api.so", "steamclient.so"):
        (root / name).symlink_to(base / name)
    for name in ("addons", "dta", "mpmissions", "battleye"):
        (root / name).symlink_to(base / name)
    (root / "profiles").mkdir()
    # Fresh instance binary (no stale copy) — matches drift 'no binary' OR copy fresh
    exe = root / "DayZServer"
    exe.write_bytes((base / "DayZServer").read_bytes())
    exe.chmod(0o755)


def test_currency_up_to_date(tmp_path: Path, fake_base: Path) -> None:
    inst = tmp_path / "instances" / "server9"
    _link_instance(inst, fake_base)
    snap = compute_instance_currency(inst, fake_base)
    assert snap.up_to_date, snap.drift_codes
    assert snap.drifted_items == 0
    assert "up-to-date" in snap.label()
    # No manifest yet -> not quick-skip eligible.
    assert snap.quick_skip_eligible is False
    assert snap.missing_keys == -1  # not evaluated without mod list


def test_currency_detects_stale_binary(tmp_path: Path, fake_base: Path) -> None:
    inst = tmp_path / "instances" / "server8"
    _link_instance(inst, fake_base)
    # A *stale* (non-matching) instance binary copy triggers STALE_BINARY —
    # an identical fresh copy is tolerated by the drift checker.
    stale = inst / "DayZServer_instance_8"
    stale.write_bytes(b"\x7fELF" + b"0" * 64)
    stale.chmod(0o755)
    snap = compute_instance_currency(inst, fake_base)
    assert not snap.up_to_date
    assert "STALE_BINARY" in snap.drift_codes
    assert "DRIFT" in snap.label()


def test_currency_missing_dirs(tmp_path: Path) -> None:
    snap = compute_instance_currency(tmp_path / "nope", tmp_path / "also-nope")
    assert snap.drift_codes == ["MISSING_DIR"]
    assert not snap.up_to_date


def test_label_formatting() -> None:
    snap = InstanceCurrency(
        instance_id=3,
        root="/x",
        quick_skip_eligible=True,
        drifted_items=0,
        missing_keys=2,
        up_to_date=True,
    )
    label = snap.label()
    assert "up-to-date" in label
    assert "missing keys: 2" in label
    assert "quick-skip eligible" in label
