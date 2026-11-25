# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""serverDZ.cfg field-drift detection (audit item 5.3).

When Valve ships a DayZ update that adds a new stock ``serverDZ.cfg`` field,
DCM's generator silently drops it from every generated config. This module
compares the **keys** of a stock base-install ``serverDZ.cfg`` against the
keys the generator is known to emit and reports the difference, so a new
engine setting becomes a visible warning ("add field to generator/UI")
instead of an invisible config regression.

Pure text parsing (no cfg execution), shared by CLI and GUI.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Set

# Matches a top-level cfg assignment: `hostname = "x"; // comment`
_KEY_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")


# Keys the generator in `config/cfg_generator.generate_server_cfg` can emit.
# Kept explicit (not regex-extracted from source) so adding a generator key
# without registering it here fails the golden test loudly.
GENERATOR_KNOWN_KEYS: Set[str] = {
    "hostname",
    "password",
    "passwordAdmin",
    "description",
    "enableWhitelist",
    "maxPlayers",
    "verifySignatures",
    "forceSameBuild",
    "disableVoN",
    "vonCodecQuality",
    "shardId",
    "disable3rdPerson",
    "disableCrosshair",
    "disablePersonalLight",
    "lightingConfig",
    "serverTime",
    "serverTimeAcceleration",
    "serverNightTimeAcceleration",
    "serverTimePersistent",
    "port",
    "queryPort",
    "guaranteedUpdates",
    "loginQueueConcurrentPlayers",
    "loginQueueMaxPlayers",
    "instanceId",
    "storageAutoFix",
    "profiles",
    "adminLog",
    "netLog",
    "logMemory",
    "memoryLimit",
    "threadCount",
    "updateSettings",
    "gameMode",
}

# Mission template block keys (template/class names) — generator handles these
# via _mission_template(); listed so they never show as drift.
MISSION_TEMPLATE_KEYS: Set[str] = {"template", "game"}

# Intentionally-ignored stock keys: cfg entries DCM deliberately does not
# manage (DayZ loads mods via -mod= on the command line; writing `mod =` in
# the cfg is ignored by the server — see cfg_generator comment).
IGNORED_STOCK_KEYS: Set[str] = {"mod"}


@dataclass
class CfgFieldDrift:
    """Result of comparing one stock cfg against the generator's vocabulary."""

    cfg_path: str = ""
    stock_keys: List[str] = field(default_factory=list)
    unknown_keys: List[str] = field(default_factory=list)
    generator_only_keys: List[str] = field(default_factory=list)
    error: str = ""

    @property
    def has_drift(self) -> bool:
        return bool(self.unknown_keys)

    def summary(self) -> str:
        if self.error:
            return f"cfg drift check unavailable: {self.error}"
        if not self.unknown_keys:
            return (
                f"{self.cfg_path}: all {len(self.stock_keys)} stock fields "
                "are known to the generator"
            )
        return (
            f"{self.cfg_path}: NEW stock field(s) not supported by the "
            f"generator: {', '.join(self.unknown_keys)} — add them to the "
            "config generator/UI so generated configs keep them"
        )


def parse_cfg_keys(text: str) -> List[str]:
    """Return assignment keys from cfg text, ignoring comment lines."""
    keys: List[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        m = _KEY_RE.match(line)
        if m:
            keys.append(m.group(1))
    return keys


def check_cfg_field_drift(base_dir: Path) -> CfgFieldDrift:
    """Compare `<base_dir>/serverDZ.cfg` keys with GENERATOR_KNOWN_KEYS.

    Returns a :class:`CfgFieldDrift`; ``error`` is set (never raises) when
    the stock cfg is missing/unreadable so callers can report honestly.
    """
    cfg = Path(base_dir) / "serverDZ.cfg"
    result = CfgFieldDrift(cfg_path=str(cfg))
    try:
        text = cfg.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        result.error = f"{cfg}: {exc}"
        return result

    keys = parse_cfg_keys(text)
    result.stock_keys = sorted(set(keys))
    known = GENERATOR_KNOWN_KEYS | MISSION_TEMPLATE_KEYS | IGNORED_STOCK_KEYS
    result.unknown_keys = [k for k in result.stock_keys if k not in known]
    result.generator_only_keys = sorted(
        GENERATOR_KNOWN_KEYS - MISSION_TEMPLATE_KEYS - set(keys)
    )
    return result
