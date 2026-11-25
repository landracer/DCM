# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayZConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Version fingerprinting for the base DayZ server install.

DayZ updates arrive silently through Steam.  Instances built from an older
base install keep stale local copies (instance binary copies, runtime state
folders) while symlinked items quietly follow the new version underneath, and
the server then crashes (or worse, runs mixed files) with no obvious cause.

This module computes a cheap, stable fingerprint of the base install so the
deployment manifest can *never* quick-skip across a base-server update, and so
drift between the base install and an instance's local copies is detectable.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

# Executables we care about, in priority order.
EXECUTABLE_NAMES = ("DayZServer", "DayZServer_x64", "DayZDiag", "DayZDiag_x64")

# Instance-unique binary name pattern used by the GUI deployer:
# DayZServer_instance_<id> / DayZDiag_instance_<id>.
INSTANCE_BINARY_PREFIXES = (
    "DayZServer_instance_",
    "DayZDiag_instance_",
    "DayZServer_x64_instance_",
    "DayZDiag_x64_instance_",
)


def is_instance_binary_name(name: str) -> bool:
    """True for instance-unique server executables created by the deployer."""
    return name.startswith(INSTANCE_BINARY_PREFIXES)

# Version line in a DayZ RPT header, e.g. "Version 1.30.164289.70"
_RPT_VERSION_RE = re.compile(r"Version\s+(\d+\.\d+(?:\.\d+)*)")


def _file_stat_token(path: Path) -> str:
    """Return ``mtime:size`` for *path*, or ``missing`` if it does not exist."""
    try:
        st = path.stat()
        return f"{int(st.st_mtime)}:{st.st_size}"
    except OSError:
        return "missing"


def compute_pbo_inventory_hash(dta_dir: Path) -> str:
    """Hash the sorted ``name:mtime:size`` list of ``*.pbo`` files in *dta_dir*."""
    if not dta_dir.is_dir():
        return "no-dta"
    entries: List[str] = []
    try:
        for item in dta_dir.iterdir():
            if item.is_file() and item.suffix.lower() == ".pbo":
                entries.append(f"{item.name}:{_file_stat_token(item)}")
    except OSError:
        return "dta-unreadable"
    entries.sort()
    digest = hashlib.sha256("\n".join(entries).encode("utf-8")).hexdigest()[:16]
    return f"{len(entries)}:{digest}"


def parse_version_from_rpt(rpt_path: Path) -> Optional[str]:
    """Extract the server version string from the header of an RPT file."""
    try:
        with rpt_path.open("r", encoding="utf-8", errors="replace") as handle:
            for _ in range(20):
                line = handle.readline()
                if not line:
                    break
                match = _RPT_VERSION_RE.search(line)
                if match:
                    return match.group(1)
    except OSError:
        return None
    return None


def latest_rpt_version(profile_dir: Path) -> Optional[str]:
    """Return the version from the most recent ``*.RPT`` in *profile_dir*."""
    profile_dir = Path(profile_dir)
    if not profile_dir.is_dir():
        return None
    try:
        rpt_files = sorted(
            profile_dir.glob("*.RPT"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return None
    for rpt in rpt_files[:3]:
        version = parse_version_from_rpt(rpt)
        if version:
            return version
    return None


@dataclass
class ServerFingerprint:
    """Cheap fingerprint describing one base DayZ server installation."""

    base_path: str
    executables: Dict[str, str] = field(default_factory=dict)
    pbo_inventory: str = ""
    stock_maps: List[str] = field(default_factory=list)
    version: str = ""

    @property
    def token(self) -> str:
        """Stable short token; changes whenever any fingerprinted input changes."""
        payload_parts = [f"exe={self.base_path}"]
        for name in sorted(self.executables):
            payload_parts.append(f"{name}:{self.executables[name]}")
        payload_parts.append(f"pbo={self.pbo_inventory}")
        payload_parts.append("maps=" + ",".join(sorted(self.stock_maps)))
        digest = hashlib.sha256("\n".join(payload_parts).encode("utf-8")).hexdigest()[:24]
        return f"v3:{digest}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "base_path": self.base_path,
            "executables": dict(self.executables),
            "pbo_inventory": self.pbo_inventory,
            "stock_maps": sorted(self.stock_maps),
            "version": self.version,
            "token": self.token,
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> Optional["ServerFingerprint"]:
        if not data:
            return None
        return cls(
            base_path=str(data.get("base_path", "")),
            executables=dict(data.get("executables", {})),
            pbo_inventory=str(data.get("pbo_inventory", "")),
            stock_maps=list(data.get("stock_maps", [])),
            version=str(data.get("version", "")),
        )


def compute_base_fingerprint(base_dir: Path, version: str = "") -> ServerFingerprint:
    """Compute the fingerprint for a base DayZ server directory.

    Args:
        base_dir: The DayZServer install directory (Steam content folder).
        version: Optional known version string (e.g. parsed from an RPT);
            stored for display only. The token does not depend on it so log
            churn cannot flip the fingerprint.
    """
    base_dir = Path(base_dir)
    executables: Dict[str, str] = {}
    for name in EXECUTABLE_NAMES:
        candidate = base_dir / name
        if candidate.is_file():
            executables[name] = _file_stat_token(candidate)

    stock_maps: List[str] = []
    mpmissions = base_dir / "mpmissions"
    if mpmissions.is_dir():
        try:
            for item in mpmissions.iterdir():
                if item.is_dir() and item.name.lower().startswith("dayzoffline."):
                    stock_maps.append(item.name.split(".", 1)[1].lower())
        except OSError:
            pass

    return ServerFingerprint(
        base_path=str(base_dir),
        executables=executables,
        pbo_inventory=compute_pbo_inventory_hash(base_dir / "dta"),
        stock_maps=sorted(set(stock_maps)),
        version=version,
    )


def instance_binary_state(instance_root: Path, base_dir: Path) -> Dict[str, Dict[str, str]]:
    """Describe each server-executable file present in an instance vs the base.

    Returns a mapping ``name -> {"kind": ..., "match": ...}`` where kind is
    ``symlink`` or ``copy`` and match is ``yes``/``no``/``n/a`` (mtime+size
    compared against the base file of the same name, or the primary base
    executable for instance-unique copies).
    """
    instance_root = Path(instance_root)
    base_dir = Path(base_dir)
    base_primary: Optional[Path] = None
    for name in EXECUTABLE_NAMES:
        if (base_dir / name).is_file():
            base_primary = base_dir / name
            break

    state: Dict[str, Dict[str, str]] = {}
    if not instance_root.is_dir():
        return state
    try:
        entries = sorted(instance_root.iterdir())
    except OSError:
        return state

    for item in entries:
        name = item.name
        is_server_exe = name in EXECUTABLE_NAMES or is_instance_binary_name(name)
        if not is_server_exe:
            continue
        if not item.is_file() and not item.is_symlink():
            continue
        kind = "symlink" if item.is_symlink() else "copy"
        compare_target: Optional[Path] = None
        if (base_dir / name).is_file():
            compare_target = base_dir / name
        elif is_instance_binary_name(name) and base_primary is not None:
            compare_target = base_primary
        elif name in EXECUTABLE_NAMES and base_primary is not None:
            compare_target = base_primary
        match = "n/a"
        if compare_target is not None and kind == "copy":
            match = "yes" if _file_stat_token(item) == _file_stat_token(compare_target) else "no"
        state[name] = {"kind": kind, "match": match}
    return state


def stale_instance_binaries(instance_root: Path, base_dir: Path) -> List[Path]:
    """Return instance-local *copies* of server executables that no longer match the base."""
    stale: List[Path] = []
    state = instance_binary_state(instance_root, base_dir)
    root = Path(instance_root)
    for name, info in state.items():
        if info["kind"] == "copy" and info["match"] == "no":
            stale.append(root / name)
    return stale

