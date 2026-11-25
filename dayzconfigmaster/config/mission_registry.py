# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Mission folder / map blank registry for stock vs custom DayZ maps.

DayZ ships three stock maps (Chernarus+, Enoch/Livonia, Sakhal). Every other
map is a custom/addon map and requires a map-specific blank mission folder
obtained from the map author. Copying a stock mission folder and renaming it
(e.g. copying ``dayzOffline.chernarusplus`` to ``dayzOffline.deerisle``) causes
loot to spawn under the terrain or at ``0,0,0``.

This module provides:

* Detection of stock vs custom worlds.
* Validation of blank/reference mission folders.
* Validation that an active mission folder still matches its blank source.
* A selective "merge empty" operation that copies map-specific geometry and
  environment files from a blank source into the active mission folder while
  preserving economy/gameplay files that may carry user/mod edits.
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

# DayZ maps that ship with the base dedicated server. These do not need an
# external blank mission folder. This is the *fallback* set only: prefer
# ``detect_stock_worlds`` which reads the live base install, so new stock maps
# (e.g. nasdara, added in DayZ 1.30) are recognized without a code change.
STOCK_WORLD_NAMES = {"chernarusplus", "enoch", "sakhal", "nasdara"}

# World-name prefixes that indicate a stock template even if the world token
# differs by casing or has a ``dayz.`` prefix.
STOCK_TEMPLATE_PREFIXES = ("dayzoffline.", "dayz.")

# Files that must be present in a blank mission folder for it to be considered
# a usable source for a custom map.
REQUIRED_BLANK_FILES = [
    "areaflags.map",
    "mapgrouppos.xml",
    "mapgroupproto.xml",
    "cfgeconomycore.xml",
    "cfgenvironment.xml",
    "cfgplayerspawnpoints.xml",
]

# Map-specific files that should be copied from the blank source into the
# active mission folder. Economy and gameplay files are intentionally omitted
# so that user edits and mod-integration fragments are preserved.
MAP_GEOMETRY_FILES = [
    "areaflags.map",
    "mapclusterproto.xml",
    "mapgroupcluster.xml",
    "mapgroupcluster01.xml",
    "mapgroupcluster02.xml",
    "mapgroupcluster03.xml",
    "mapgroupcluster04.xml",
    "mapgroupdirt.xml",
    "mapgrouppos.xml",
    "mapgroupproto.xml",
    "cfgplayerspawnpoints.xml",
    "cfgenvironment.xml",
    "cfgeffectarea.json",
    "cfgundergroundtriggers.json",
]

# Files that carry economy/gameplay state and must NOT be overwritten by a
# blank merge unless the user explicitly chooses a full wipe.
ECONOMY_GAMEPLAY_FILES = [
    "db/types.xml",
    "db/events.xml",
    "cfgspawnabletypes.xml",
    "cfgeventspawns.xml",
    "cfgrandompresets.xml",
    "cfglimitsdefinition.xml",
    "cfglimitsdefinitionuser.xml",
    "init.c",
]


def normalize_world_name(world_name: str) -> str:
    """Return the lowercase world token without any ``dayzOffline.`` prefix."""
    if not world_name:
        return world_name
    lower = world_name.lower().strip()
    for prefix in STOCK_TEMPLATE_PREFIXES:
        if lower.startswith(prefix):
            return lower[len(prefix) :]
    return lower


def detect_stock_worlds(base_server_dir) -> set:
    """Return the stock world tokens present in a base server install.

    Reads ``<base>/mpmissions/dayzOffline.*`` directly, so a stock map added
    by a DayZ update (the 1.30 ``nasdara`` incident) is recognized without a
    code change. Returns an empty set when the directory is missing.
    """
    from pathlib import Path

    worlds = set()
    mpmissions = Path(base_server_dir) / "mpmissions"
    if not mpmissions.is_dir():
        return worlds
    try:
        for item in mpmissions.iterdir():
            if item.is_dir() and item.name.lower().startswith("dayzoffline."):
                token = item.name.split(".", 1)[1].lower()
                if token:
                    worlds.add(token)
    except OSError:
        pass
    return worlds


def is_stock_world(world_name: str, base_server_dir=None) -> bool:
    """Return True if *world_name* is a base-game stock map.

    When *base_server_dir* is given the live base install decides (auto-sync,
    audit item 5.2); otherwise the built-in ``STOCK_WORLD_NAMES`` fallback set
    is used.
    """
    token = normalize_world_name(world_name)
    if base_server_dir is not None:
        detected = detect_stock_worlds(base_server_dir)
        if detected:
            return token in detected
    return token in STOCK_WORLD_NAMES


def is_custom_world(world_name: str, base_server_dir=None) -> bool:
    """Return True if *world_name* is not a base-game stock map.

    Pass *base_server_dir* to classify against the live base install
    (recommended in deploy paths; audit item 5.2).
    """
    return bool(world_name) and not is_stock_world(world_name, base_server_dir=base_server_dir)


def validate_blank_mission_source(source_path: Path) -> Tuple[bool, List[str]]:
    """Check that a blank mission folder contains the required map files.

    Returns:
        (ok, messages) where *messages* lists missing or invalid files.
    """
    messages: List[str] = []
    if not source_path.exists():
        return False, [f"Blank mission source does not exist: {source_path}"]
    if not source_path.is_dir():
        return False, [f"Blank mission source is not a directory: {source_path}"]

    for fname in REQUIRED_BLANK_FILES:
        candidate = source_path / fname
        if not candidate.exists():
            messages.append(f"Missing required blank file: {fname}")

    ok = not messages
    if ok:
        messages.append(f"Blank mission source is valid: {source_path}")
    return ok, messages


def validate_active_mission_geometry(
    active_mission: Path,
    source_path: Path,
    require_size_match: bool = True,
) -> Tuple[bool, List[str]]:
    """Check that an active mission folder matches its blank source.

    Required files must exist, and critical geometry files must have the same
    size as the source so we can detect accidental stock-map copies or stale
    mission folders.

    Returns:
        (ok, messages) where *messages* describe mismatches or missing files.
    """
    messages: List[str] = []
    if not active_mission.exists():
        return False, [f"Active mission folder does not exist: {active_mission}"]

    source_ok, source_msgs = validate_blank_mission_source(source_path)
    if not source_ok:
        return False, source_msgs

    # Critical geometry files: must exist and match source size.
    critical_geometry = [
        "areaflags.map",
        "mapgrouppos.xml",
        "mapgroupproto.xml",
    ]
    for fname in critical_geometry:
        src = source_path / fname
        dst = active_mission / fname
        if not dst.exists():
            messages.append(f"Missing critical geometry file: {fname}")
            continue
        if require_size_match and src.exists() and src.stat().st_size != dst.stat().st_size:
            messages.append(
                f"Geometry mismatch: {fname} (active={dst.stat().st_size} bytes, "
                f"source={src.stat().st_size} bytes)"
            )

    # Required files: must exist in the active mission.
    for fname in REQUIRED_BLANK_FILES:
        dst = active_mission / fname
        if not dst.exists():
            messages.append(f"Missing required file in active mission: {fname}")

    ok = not messages
    if ok:
        messages.append("Active mission geometry matches blank source.")
    return ok, messages


def merge_blank_mission(
    source_path: Path,
    active_mission: Path,
    backup_dir: Optional[Path] = None,
) -> Tuple[bool, List[str]]:
    """Copy map-specific files from *source_path* into *active_mission*.

    The active mission folder is backed up before any changes are made.
    Economy and gameplay files are intentionally preserved so that prior
    mod-integration edits, spawn loadouts, and hand-tuned configs are not
    destroyed.

    Args:
        source_path: Path to the blank/reference mission folder.
        active_mission: Path to the active mission folder inside the instance.
        backup_dir: Optional explicit backup directory. If omitted, a timestamped
            backup is created next to the active mission folder.

    Returns:
        (ok, messages) describing the operation.
    """
    messages: List[str] = []
    source_ok, source_msgs = validate_blank_mission_source(source_path)
    if not source_ok:
        return False, source_msgs

    active_mission = Path(active_mission)
    active_mission.mkdir(parents=True, exist_ok=True)

    if backup_dir is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = (
            active_mission.parent
            / "backups"
            / "mission"
            / f"{active_mission.name}_before_merge_{timestamp}"
        )

    backup_dir.parent.mkdir(parents=True, exist_ok=True)
    if active_mission.exists() and any(active_mission.iterdir()):
        shutil.copytree(active_mission, backup_dir)
        messages.append(f"Backed up active mission to {backup_dir}")
    else:
        messages.append("Active mission folder is empty; no backup needed.")

    merged_count = 0
    for fname in MAP_GEOMETRY_FILES:
        src = source_path / fname
        dst = active_mission / fname
        if not src.exists():
            continue
        if dst.is_dir():
            from dayzconfigmaster.utils.safe_fs import safe_rmtree

            safe_rmtree(dst, active_mission, label="merge geometry target")
        shutil.copy2(src, dst)
        messages.append(f"Merged {fname}")
        merged_count += 1

    messages.append(f"Merged {merged_count} map-specific file(s) from blank source.")
    return True, messages


def deploy_blank_mission_fresh(
    source_path: Path,
    active_mission: Path,
    backup_dir: Optional[Path] = None,
) -> Tuple[bool, List[str]]:
    """Replace the active mission folder entirely with the blank source.

    This is the full-wipe variant of :func:`merge_blank_mission`. Use it when
    the active mission is known to be corrupt or a stock-map copy and should be
    rebuilt from the blank source.
    """
    messages: List[str] = []
    source_ok, source_msgs = validate_blank_mission_source(source_path)
    if not source_ok:
        return False, source_msgs

    active_mission = Path(active_mission)

    if backup_dir is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = (
            active_mission.parent
            / "backups"
            / "mission"
            / f"{active_mission.name}_before_wipe_{timestamp}"
        )

    backup_dir.parent.mkdir(parents=True, exist_ok=True)
    if active_mission.exists():
        shutil.copytree(active_mission, backup_dir)
        messages.append(f"Backed up old mission to {backup_dir}")
        from dayzconfigmaster.utils.safe_fs import safe_rmtree

        safe_rmtree(
            active_mission,
            active_mission.parent,
            label="mission wipe target",
        )

    shutil.copytree(source_path, active_mission, symlinks=True)
    messages.append(f"Deployed fresh mission from {source_path}")
    return True, messages
