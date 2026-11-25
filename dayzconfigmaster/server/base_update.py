# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayZConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""DayZ *base server* update workflow (Steam app 221100).

Two capabilities, deliberately user-triggered (audit item 5.4):

* :func:`check_base_update` — probe the current Steam depot build id and
  compare it with the locally installed build (recorded in
  ``<base>/.dcm_buildid.json`` after each successful DCM-run update, or read
  live from Steam's ``appmanifest_221100.acf``).
* :func:`update_base_server` — run ``steamcmd +app_update 221100`` against
  the configured base install, then report per-instance drift so the operator
  knows exactly which instances need the (separate, confirmable) refresh.

DCM never auto-updates the base install and never auto-refreshes instances.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

DAYZ_SERVER_APP_ID = 221100
_BUILDID_FILE = ".dcm_buildid.json"
_PACKAGE_INFO_URL = (
    "https://api.steampowered.com/ISteamApps/GetPackageList/v1/?package=560571&key={key}"
)


@dataclass
class BaseUpdateStatus:
    """Result of comparing the local base install with the live Steam build."""

    local_buildid: str = ""
    remote_buildid: str = ""
    base_path: str = ""
    probe_ok: bool = False
    update_available: bool = False
    detail: str = ""

    def summary(self) -> str:
        if not self.probe_ok:
            return f"base update probe unavailable ({self.detail})"
        if self.update_available:
            return (
                f"DayZ server update available: local build {self.local_buildid or 'unknown'}"
                f" -> Steam build {self.remote_buildid}"
            )
        return f"base server is current (build {self.local_buildid})"


def read_local_buildid(base_dir: Path) -> str:
    """Return the build id recorded after the last successful DCM update."""
    marker = Path(base_dir) / _BUILDID_FILE
    if marker.is_file():
        try:
            return str(json.loads(marker.read_text(encoding="utf-8")).get("buildid", ""))
        except (json.JSONDecodeError, OSError):
            pass
    return ""


def write_local_buildid(base_dir: Path, buildid: str) -> None:
    """Persist the installed build id next to the base server."""
    try:
        (Path(base_dir) / _BUILDID_FILE).write_text(
            json.dumps({"app_id": DAYZ_SERVER_APP_ID, "buildid": buildid}, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


def installed_buildid(base_dir: Path) -> str:
    """Best-effort live build id from Steam's appmanifest, else our marker."""
    base_dir = Path(base_dir)
    for parent in [base_dir, *base_dir.parents]:
        acf = parent / "appmanifest_221100.acf"
        if acf.is_file():
            try:
                text = acf.read_text(encoding="utf-8", errors="replace")
                marker = '"buildid"'
                idx = text.find(marker)
                if idx != -1:
                    rest = text[idx + len(marker):]
                    start = rest.find('"')
                    end = rest.find('"', start + 1)
                    if start != -1 and end != -1:
                        return rest[start + 1 : end]
            except OSError:
                pass
    return read_local_buildid(base_dir)



def check_base_update(base_dir: Path, steam_api_key: str = "") -> BaseUpdateStatus:
    """Probe the live DayZ server build and compare with the local install.

    The exact depot build requires a Steam Web API key; without one we report
    ``probe_ok=False`` (unknown) rather than guessing. Network or parsing
    failures also yield ``probe_ok=False`` — callers must treat unknown as
    "cannot tell", never as "up to date".
    """
    base_dir = Path(base_dir)
    local = installed_buildid(base_dir)
    if not steam_api_key:
        return BaseUpdateStatus(
            base_path=str(base_dir),
            local_buildid=local,
            detail="remote build probe requires a configured Steam API key",
        )
    try:
        import requests

        resp = requests.get(_PACKAGE_INFO_URL.format(key=steam_api_key), timeout=10)
        resp.raise_for_status()
        payload = resp.json()
        remote = ""
        stack: List[object] = [payload]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                for key, value in node.items():
                    if (
                        key.lower() in ("buildid", "build_id", "depotbuildid")
                        and str(value).isdigit()
                    ):
                        remote = str(value)
                        stack.clear()
                        break
                    stack.append(value)
            elif isinstance(node, list):
                stack.extend(node)
        if not remote:
            return BaseUpdateStatus(
                base_path=str(base_dir),
                local_buildid=local,
                detail="steam package API returned no build id",
            )
        return BaseUpdateStatus(
            base_path=str(base_dir),
            local_buildid=local,
            remote_buildid=remote,
            probe_ok=True,
            update_available=remote != local,
        )
    except Exception as exc:
        return BaseUpdateStatus(
            base_path=str(base_dir), local_buildid=local, detail=str(exc)
        )


def find_steamcmd() -> Optional[Path]:
    """Locate a usable steamcmd directory (env override → PATH → known spots)."""
    import os
    import shutil as _shutil

    candidates: List[Path] = []
    env_override = (os.environ.get("DCM_STEAMCMD_PATH") or "").strip()
    if env_override:
        candidates.append(Path(env_override))
    which = _shutil.which("steamcmd")
    if which:
        candidates.append(Path(which).parent)
    candidates.extend([
        Path.home() / ".steamcmd",
        Path.home() / "Steam" / "steamcmd",
        Path("/usr/share/steam/steamcmd"),
        Path("/opt/steam/steamcmd"),
        Path("/usr/local/steamcmd"),
    ])
    for candidate in candidates:
        for launcher in ("steamcmd.sh", "steamcmd"):
            if (candidate / launcher).is_file():
                return candidate
    return None


@dataclass
class BaseUpdateResult:
    """Outcome of a steamcmd base-server update run."""

    success: bool
    message: str
    buildid: str = ""
    output_tail: str = ""


def update_base_server(
    base_dir: Path,
    steamcmd_dir: Optional[Path] = None,
    timeout_seconds: int = 3600,
) -> BaseUpdateResult:
    """Run ``steamcmd +app_update 221100 validate`` against *base_dir*.

    Explicitly user-triggered: this changes files running instances symlink
    against, which is why the per-instance refresh is a *separate* confirmed
    step (GUI drift dialog / ``refresh_instance_from_base``).
    """
    base_dir = Path(base_dir)
    steamcmd_dir = Path(steamcmd_dir) if steamcmd_dir else find_steamcmd()
    if steamcmd_dir is None:
        return BaseUpdateResult(
            False,
            "steamcmd not found (set DCM_STEAMCMD_PATH or install steamcmd)",
        )
    launcher = steamcmd_dir / (
        "steamcmd.sh" if (steamcmd_dir / "steamcmd.sh").is_file() else "steamcmd"
    )

    cmd = [
        str(launcher),
        "+login", "anonymous",
        "+force_install_dir", str(base_dir),
        "+app_update", str(DAYZ_SERVER_APP_ID), "validate",
        "+quit",
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout_seconds
        )
    except (subprocess.SubprocessError, OSError) as exc:
        return BaseUpdateResult(False, f"steamcmd failed to run: {exc}")

    output = ((proc.stdout or "") + (proc.stderr or "")).replace("\r", "")
    success = proc.returncode == 0 and "Success! App '221100'" in output
    buildid = ""
    for line in reversed(output.splitlines()):
        match = re.search(r"AppID 221100 .*?(\d{6,})", line)
        if match:
            buildid = match.group(1)
            break
    if success:
        # Steam's manifest is authoritative after a successful update.
        buildid = installed_buildid(base_dir) or buildid
        if buildid:
            write_local_buildid(base_dir, buildid)
    return BaseUpdateResult(
        success=success,
        message="base server updated" if success else f"steamcmd exited {proc.returncode}",
        buildid=buildid,
        output_tail="\n".join(output.splitlines()[-15:]),
    )


def drifted_instances_after_update(
    instances_root: Path,
    base_dir: Path,
) -> List[dict]:
    """Return ``[{instance_root, findings:[fix_id,...]}]`` for drifted instances.

    For the post-update workflow: after the base install changes, list every
    instance that must go through the confirmed refresh.
    """
    from dayzconfigmaster.config.deployment_manifest import DeploymentManifestManager
    from dayzconfigmaster.server.drift_check import check_instance_drift

    drifted: List[dict] = []
    instances_root = Path(instances_root)
    if not instances_root.is_dir():
        return drifted
    for candidate in sorted(instances_root.iterdir()):
        if not candidate.is_dir():
            continue
        has_instance_files = any(candidate.glob("serverDZ_*.cfg")) or (
            candidate / "dcm_deployed_manifest.json"
        ).exists()
        if not has_instance_files:
            continue
        saved = DeploymentManifestManager(candidate).load()
        token = saved.base_fingerprint_token if saved else ""
        report = check_instance_drift(
            candidate, base_dir, manifest_fingerprint_token=token
        )
        if report.has_errors:
            drifted.append(
                {
                    "instance_root": str(candidate),
                    "findings": [f.fix_id for f in report.error_findings()],
                }
            )
    return drifted

