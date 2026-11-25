# SOVEREIGN INDIVIDUAL LICENSE - Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Tests for stock-map auto-detection + base update workflow (Phase 5.2/5.4)."""

from pathlib import Path

from dayzconfigmaster.config.mission_registry import (
    detect_stock_worlds,
    is_custom_world,
    is_stock_world,
)
from dayzconfigmaster.server.base_update import (
    BaseUpdateStatus,
    installed_buildid,
    read_local_buildid,
    write_local_buildid,
)


def _base_with_maps(tmp_path: Path, maps):
    base = tmp_path / "base"
    for world in maps:
        (base / "mpmissions" / f"dayzOffline.{world}").mkdir(parents=True)
    return base


def test_detect_stock_worlds(tmp_path: Path) -> None:
    base = _base_with_maps(tmp_path, ["chernarusplus", "enoch", "nasdara"])
    assert detect_stock_worlds(base) == {"chernarusplus", "enoch", "nasdara"}
    assert detect_stock_worlds(tmp_path / "missing") == set()


def test_is_stock_world_prefers_live_base(tmp_path: Path) -> None:
    base = _base_with_maps(tmp_path, ["futuremap"])
    # Live base has only "futuremap": it is stock, chernarusplus is not.
    assert is_stock_world("futuremap", base_server_dir=base)
    assert not is_stock_world("ChernarusPlus", base_server_dir=base)
    assert is_custom_world("ChernarusPlus", base_server_dir=base)
    # Without the live base the hardcoded fallback applies.
    assert is_stock_world("chernarusplus")
    assert is_stock_world("nasdara")


def test_buildid_marker_roundtrip(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    assert read_local_buildid(base) == ""
    write_local_buildid(base, "12345678")
    assert read_local_buildid(base) == "12345678"
    # installed_buildid finds Steam's appmanifest when present.
    library = tmp_path / "steamapps"
    library.mkdir()
    (library / "appmanifest_221100.acf").write_text(
        '"AppState"\n\t\t"buildid"\t\t"99999999"\n', encoding="utf-8"
    )
    nested = library / "common" / "DayZServer"
    nested.mkdir(parents=True)
    assert installed_buildid(nested) == "99999999"


def test_base_update_status_summary() -> None:
    status = BaseUpdateStatus(local_buildid="1", remote_buildid="2", probe_ok=True, update_available=True)
    assert "update available" in status.summary()
    unknown = BaseUpdateStatus(detail="no key")
    assert "unavailable" in unknown.summary()
