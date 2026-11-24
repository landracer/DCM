# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Tests for the mission registry / blank-mission helpers."""

from pathlib import Path

import pytest

from dayzconfigmaster.config.mission_registry import (
    ECONOMY_GAMEPLAY_FILES,
    MAP_GEOMETRY_FILES,
    REQUIRED_BLANK_FILES,
    deploy_blank_mission_fresh,
    is_custom_world,
    is_stock_world,
    merge_blank_mission,
    normalize_world_name,
    validate_active_mission_geometry,
    validate_blank_mission_source,
)


@pytest.fixture
def blank_mission(tmp_path: Path) -> Path:
    """Return a valid blank mission folder."""
    mission = tmp_path / "blank.alteria"
    mission.mkdir(parents=True)
    for fname in REQUIRED_BLANK_FILES:
        (mission / fname).write_text(f'<blank name="{fname}"/>')
    # Add extra geometry files that may be present in real blanks.
    for fname in ("mapgroupcluster.xml", "mapgroupdirt.xml", "cfgeffectarea.json"):
        (mission / fname).write_text(f'<blank name="{fname}"/>')
    # Add an economy file so we can prove full-wipe variants replace it.
    (mission / "db").mkdir()
    (mission / "db" / "types.xml").write_text("<types><type name='blank_default'/></types>")
    return mission


@pytest.fixture
def active_mission(tmp_path: Path, blank_mission: Path) -> Path:
    """Return an active mission folder that matches the blank source."""
    active = tmp_path / "instance" / "mpmissions" / "dayzOffline.alteria"
    active.mkdir(parents=True)
    # Copy critical geometry and required files so validation passes.
    for fname in REQUIRED_BLANK_FILES:
        (active / fname).write_bytes((blank_mission / fname).read_bytes())
    # Add economy files that should be preserved by merge.
    (active / "db").mkdir()
    (active / "db" / "types.xml").write_text("<types><type name='modded_gun'/></types>")
    (active / "init.c").write_text("void main() {}")
    return active


def test_normalize_world_name() -> None:
    assert normalize_world_name("dayzOffline.deerisle") == "deerisle"
    assert normalize_world_name("dayz.deerisle") == "deerisle"
    assert normalize_world_name("DeerIsle") == "deerisle"
    assert normalize_world_name("ChernarusPlus") == "chernarusplus"


def test_stock_world_detection() -> None:
    assert is_stock_world("chernarusplus")
    assert is_stock_world("dayzOffline.enoch")
    assert is_stock_world("ENOCH")
    assert not is_stock_world("deerisle")
    assert not is_stock_world("alteria")
    assert is_custom_world("deerisle")
    assert not is_custom_world("enoch")


def test_validate_blank_mission_source_valid(blank_mission: Path) -> None:
    ok, msgs = validate_blank_mission_source(blank_mission)
    assert ok is True
    assert any("valid" in m.lower() for m in msgs)


def test_validate_blank_mission_source_missing_files(tmp_path: Path) -> None:
    mission = tmp_path / "bad_blank"
    mission.mkdir()
    (mission / "mapgrouppos.xml").write_text("<map/>")
    ok, msgs = validate_blank_mission_source(mission)
    assert ok is False
    assert any("Missing required blank file" in m for m in msgs)


def test_validate_blank_mission_source_nonexistent(tmp_path: Path) -> None:
    ok, msgs = validate_blank_mission_source(tmp_path / "does_not_exist")
    assert ok is False
    assert any("does not exist" in m for m in msgs)


def test_validate_active_mission_geometry_matches(active_mission: Path, blank_mission: Path) -> None:
    ok, msgs = validate_active_mission_geometry(active_mission, blank_mission)
    assert ok is True
    assert any("matches blank source" in m.lower() for m in msgs)


def test_validate_active_mission_geometry_missing_file(active_mission: Path, blank_mission: Path) -> None:
    (active_mission / "mapgrouppos.xml").unlink()
    ok, msgs = validate_active_mission_geometry(active_mission, blank_mission)
    assert ok is False
    assert any("Missing critical geometry file: mapgrouppos.xml" in m for m in msgs)


def test_validate_active_mission_geometry_size_mismatch(active_mission: Path, blank_mission: Path) -> None:
    (active_mission / "mapgrouppos.xml").write_text("<map><group name='x'/></map>")
    ok, msgs = validate_active_mission_geometry(active_mission, blank_mission)
    assert ok is False
    assert any("Geometry mismatch: mapgrouppos.xml" in m for m in msgs)


def test_merge_blank_mission_creates_backup_and_preserves_economy(
    active_mission: Path, blank_mission: Path
) -> None:
    original_types = (active_mission / "db" / "types.xml").read_text()
    original_init = (active_mission / "init.c").read_text()

    ok, msgs = merge_blank_mission(blank_mission, active_mission)
    assert ok is True
    assert any("Backed up active mission" in m for m in msgs)

    # Economy/gameplay files are preserved.
    assert (active_mission / "db" / "types.xml").read_text() == original_types
    assert (active_mission / "init.c").read_text() == original_init

    # Geometry files are overwritten with blank source content.
    for fname in MAP_GEOMETRY_FILES:
        if (blank_mission / fname).exists():
            assert (active_mission / fname).exists()
            assert f'name="{fname}"' in (active_mission / fname).read_text()


def test_merge_blank_mission_creates_active_when_missing(
    tmp_path: Path, blank_mission: Path
) -> None:
    active = tmp_path / "instance" / "mpmissions" / "dayzOffline.deerisle"
    ok, msgs = merge_blank_mission(blank_mission, active)
    assert ok is True
    assert any("empty" in m.lower() for m in msgs)
    assert (active / "mapgrouppos.xml").exists()


def test_deploy_blank_mission_fresh_replaces(active_mission: Path, blank_mission: Path) -> None:
    original_types = (active_mission / "db" / "types.xml").read_text()
    ok, msgs = deploy_blank_mission_fresh(blank_mission, active_mission)
    assert ok is True
    assert any("Deployed fresh mission" in m for m in msgs)
    # Full wipe replaced economy files too.
    assert (active_mission / "db" / "types.xml").read_text() != original_types
    assert (active_mission / "mapgrouppos.xml").exists()
