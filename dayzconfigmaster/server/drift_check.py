# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayZConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Base-install drift detection for DayZ server instances.

After a Steam update the base install changes underneath existing instances.
Symlinked instance files follow the update silently, while *copied* files
(instance binary copies) and instance runtime state (e.g. a symlinked
``Steam/`` folder shared with the base install) do not.  This module inspects
one instance and reports every drift finding with a machine-readable fix id
and a human remedy, so the preflight, the drift dashboard, and the "Refresh
from base server" action all consume the same results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from dayzconfigmaster.server.version_fingerprint import (
    EXECUTABLE_NAMES,
    ServerFingerprint,
    instance_binary_state,
)

# Directories that hold per-process runtime state. A symlink to the base
# install (or any other instance) makes servers collide on Steam IPC state
# and breaks multi-instance startup.
RUNTIME_STATE_DIRS = ("Steam",)

# Names the GUI deployment linker deliberately skips; drift checks keep the
# same exclusions so the two never fight.
SKIPPED_NAMES = ("CrashReporter",)

# Mission folders that must exist in the base but may legitimately be absent
# from an instance (the instance keeps only its own mission).
MISSION_DIR_PREFIX = "dayzOffline."


@dataclass
class DriftFinding:
    """One drift problem discovered while comparing an instance to its base."""

    fix_id: str
    severity: str  # "error" should block launch, "warning" is informational
    message: str
    paths: List[str] = field(default_factory=list)


@dataclass
class DriftReport:
    """All drift findings for one instance plus the fingerprints used."""

    findings: List[DriftFinding] = field(default_factory=list)
    base_fingerprint_token: str = ""
    manifest_fingerprint_token: str = ""

    @property
    def has_errors(self) -> bool:
        return any(f.severity == "error" for f in self.findings)

    @property
    def has_drift(self) -> bool:
        return bool(self.findings)

    def error_findings(self) -> List[DriftFinding]:
        return [f for f in self.findings if f.severity == "error"]

    def summary_lines(self) -> List[str]:
        if not self.findings:
            return ["no drift detected between instance and base server"]
        return [f"[{f.severity.upper()}] {f.fix_id}: {f.message}" for f in self.findings]


def check_instance_drift(
    instance_root: Path,
    base_dir: Path,
    base_fingerprint: Optional[ServerFingerprint] = None,
    manifest_fingerprint_token: str = "",
) -> DriftReport:
    """Compare one instance directory against its base DayZ server install.

    Args:
        instance_root: The instance directory (contains serverDZ_<id>.cfg).
        base_dir: The Steam DayZServer install directory.
        base_fingerprint: Pre-computed fingerprint of *base_dir* (optional).
        manifest_fingerprint_token: The fingerprint token recorded at the last
            successful deployment (may be empty for legacy manifests).
    """
    instance_root = Path(instance_root)
    base_dir = Path(base_dir)
    report = DriftReport()

    if base_fingerprint is None:
        from dayzconfigmaster.server.version_fingerprint import compute_base_fingerprint

        base_fingerprint = compute_base_fingerprint(base_dir)
    report.base_fingerprint_token = base_fingerprint.token
    report.manifest_fingerprint_token = manifest_fingerprint_token

    if not instance_root.is_dir():
        report.findings.append(
            DriftFinding(
                fix_id="INSTANCE_MISSING",
                severity="error",
                message=f"Instance directory does not exist: {instance_root}",
            )
        )
        return report
    if not base_dir.is_dir():
        report.findings.append(
            DriftFinding(
                fix_id="BASE_MISSING",
                severity="error",
                message=f"Base server directory does not exist: {base_dir}",
            )
        )
        return report

    # 1) Fingerprint recorded at last deploy vs the current base install.
    if manifest_fingerprint_token and manifest_fingerprint_token != base_fingerprint.token:
        report.findings.append(
            DriftFinding(
                fix_id="BASE_UPDATED",
                severity="error",
                message=(
                    "Base server install changed since this instance was last "
                    "deployed (Steam update). Run 'Refresh from base server'."
                ),
                paths=[str(base_dir)],
            )
        )

    # 2) Stale local copies of server executables.
    binary_state = instance_binary_state(instance_root, base_dir)
    stale_copies = [
        name for name, info in binary_state.items()
        if info["kind"] == "copy" and info["match"] == "no"
    ]
    for name in sorted(stale_copies):
        report.findings.append(
            DriftFinding(
                fix_id="STALE_BINARY",
                severity="error",
                message=(
                    f"Instance binary '{name}' is a copy from an older base "
                    "server version and no longer matches the base install."
                ),
                paths=[str(instance_root / name)],
            )
        )
    if stale_copies and not any(f.fix_id == "BASE_UPDATED" for f in report.findings):
        # Instance launches a copy that does not match the base-linked files.
        pass

    # 3) Launchable binary present at all?
    has_launchable = any(
        (instance_root / name).exists() for name in EXECUTABLE_NAMES
    ) or any(name.startswith("DayZServer_instance_") for name in binary_state)
    if not has_launchable:
        report.findings.append(
            DriftFinding(
                fix_id="NO_BINARY",
                severity="error",
                message="Instance has no server executable; run deployment.",
            )
        )

    # 4) Shared runtime-state symlinks (Steam/) break multi-instance startup.
    base_resolved = set()
    try:
        for item in base_dir.iterdir():
            try:
                base_resolved.add(item.resolve())
            except OSError:
                continue
    except OSError:
        pass
    base_resolved.add(base_dir.resolve())
    for dir_name in RUNTIME_STATE_DIRS:
        candidate = instance_root / dir_name
        if candidate.is_symlink():
            try:
                target = candidate.resolve()
            except OSError:
                target = None
            if target is not None and (target == base_dir.resolve() or target in base_resolved):
                report.findings.append(
                    DriftFinding(
                        fix_id="SHARED_RUNTIME_STATE",
                        severity="error",
                        message=(
                            f"Instance '{dir_name}' is a symlink into the base "
                            "install; every instance sharing it collides on "
                            "Steam IPC state. Run 'Refresh from base server' "
                            "to replace it with a private folder."
                        ),
                        paths=[str(candidate)],
                    )
                )

    # 5) Required base runtime entries missing/unlinked in the instance.
    required = {
        "dayz.gproj", "dayzsetting.xml", "steam_appid.txt",
        "addons", "dta", "battleye", "libsteam_api.so", "steamclient.so",
    }
    for name in sorted(required):
        base_item = base_dir / name
        if not base_item.exists():
            continue  # base does not ship it; nothing to link
        inst_item = instance_root / name
        if inst_item.is_symlink() and not inst_item.exists():
            report.findings.append(
                DriftFinding(
                    fix_id="BROKEN_SYMLINK",
                    severity="error",
                    message=f"Instance link '{name}' is broken (dangling symlink).",
                    paths=[str(inst_item)],
                )
            )
        elif not inst_item.exists():
            report.findings.append(
                DriftFinding(
                    fix_id="MISSING_RUNTIME_FILE",
                    severity="error",
                    message=f"Required base file '{name}' is not present in the instance.",
                    paths=[str(inst_item)],
                )
            )

    # 6) New stock maps in the base that the instance never linked.
    try:
        base_entries = [item for item in base_dir.iterdir() if item.is_dir()]
    except OSError:
        base_entries = []
    map_data_dirs = {
        item.name for item in base_entries
        if not item.name.startswith(".")
        and item.name not in SKIPPED_NAMES
        and item.name not in required
        and not item.name.startswith("@")
        and not item.name.startswith(MISSION_DIR_PREFIX)
        and item.name not in {"mpmissions", "profiles", "keys", "server_manager", "docs"}
        and (item / "data").is_dir()
    }
    for map_name in sorted(map_data_dirs):
        if not (instance_root / map_name).exists():
            report.findings.append(
                DriftFinding(
                    fix_id="NEW_BASE_MAP",
                    severity="warning",
                    message=(
                        f"Base install contains map data folder '{map_name}' "
                        "that is not linked into this instance (new stock map?)."
                    ),
                    paths=[str(instance_root / map_name)],
                )
            )

    # 7) Dangling links of any kind inside the instance root (drift debris).
    try:
        for item in sorted(instance_root.iterdir()):
            if item.is_symlink() and not item.exists() and item.name not in required:
                report.findings.append(
                    DriftFinding(
                        fix_id="BROKEN_SYMLINK",
                        severity="warning",
                        message=f"Dangling symlink '{item.name}' in the instance root.",
                        paths=[str(item)],
                    )
                )
    except OSError:
        pass

    return report
