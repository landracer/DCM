# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayZConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Launch failure telemetry for DayZ server instances.

Historically a DCM instance launch could fail leaving *zero* evidence: no RPT,
no captured stdout, just a GUI log line "started" followed by nothing.  This
module:

* records the exact launch command line and environment deltas per attempt
  into ``<instance>/logs/dcm_launch_<instance>_<timestamp>.log``,
* watches for early process death and collects the newest RPT content, and
* classifies the failure into a named cause with a concrete remedy, using the
  known signatures collected in the mod-debug skill.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# (cause id, human remedy, lower-cased substrings that indicate the cause).
# Ordered: first match wins, so put the more specific signatures first.
FAILURE_SIGNATURES: List[Tuple[str, str, List[str]]] = [
    (
        "TEXT_FILE_BUSY",
        "The old instance binary is still running. Stop the server, wait a "
        "few seconds, then start again (or use Kill orphans).",
        ["text file busy"],
    ),
    (
        "PORT_IN_USE",
        "Another process already uses one of this instance's ports. Stop the "
        "other server (the DCM preflight port check shows the holder PID) or "
        "change this instance's ports.",
        [
            "could not bind",
            "failed to bind",
            "address already in use",
            "bind failed",
            "port is already allocated",
        ],
    ),
    (
        "STEAM_INIT_FAILED",
        "Steam initialization failed. Usually another DayZ server shares this "
        "instance's Steam/ state directory. Ensure per-instance Steam "
        "isolation (DCM refresh removes shared Steam/ links).",
        [
            "steamapi::failed to init",
            "steamapi: failed to init",
            "failed to init steam",
            "steam initialization failed",
            "steam_pipe",
        ],
    ),
    (
        "SIGNATURE_VERIFICATION",
        "Signature verification rejected a mod. Copy the missing .bikey files "
        "into the instance keys/ folder (DCM: Redeploy mods and keys), or "
        "fix/remove the offending mod.",
        [
            "signature verification failed",
            "unsigned pbo",
            "missing signature",
        ],
    ),
    (
        "MISSING_WORLD",
        "The mission template's world is unknown to this server build. Check "
        "that the map mod is deployed and the template name matches the world "
        "folder exactly.",
        [
            "no world with name",
            "world not found",
            "unknown world",
        ],
    ),
    (
        "MISSION_NOT_FOUND",
        "The mission folder for the configured template is missing from "
        "mpmissions/. Redeploy the mission folder or fix the template name.",
        [
            "mission not found",
            "could not find mission",
        ],
    ),
    (
        "MISSING_RUNTIME_FILES",
        "Core runtime files (addons/, dta/, dayz.gproj) are missing or broken "
        "symlinks in the instance directory. Use 'Refresh from base server'.",
        [
            "cannot open 'dta",
            "cannot open 'addons",
            "failed to load gproj",
            "dayz.gproj",
        ],
    ),
    (
        "VERSION_MISMATCH",
        "The server binary does not match the game build (forceSameBuild). "
        "Refresh the instance from the updated base server.",
        [
            "wrong version",
            "version mismatch",
            "different version",
            "mismatched version",
            "version do not match",
            "versions do not match",
            "incompatible version",
        ],
    ),
    (
        "BATTLEYE_INIT_FAILED",
        "BattlEye failed to initialize (bad -BEpath or missing battleye/ "
        "folder). Ensure the instance has a battleye/ link to the base "
        "install ('Refresh from base server' restores it) and that launches "
        "pass -BEpath=battleye.",
        [
            "be service",
            "battleye",
            "becore",
            "bepath",
        ],
    ),
    (
        "MISSING_MOD",
        "A mod listed in -mod= does not exist on disk. Re-deploy mods or "
        "remove the stale entry from the instance's mod list.",
        [
            "missing mod",
            "cannot find mod",
            "failed to load mod",
        ],
    ),
    (
        "PERMISSIONS",
        "Permission denied reading server or instance files. Check ownership "
        "and immutable attributes (preflight auto-repair clears these).",
        [
            "permission denied",
            "read-only file system",
            "attempt to write a readonly database",
        ],
    ),
]


@dataclass
class LaunchDiagnosis:
    """Classification result for one failed launch attempt."""

    cause: str
    remedy: str
    evidence: List[str] = field(default_factory=list)

    def summary(self) -> str:
        lines = [f"Cause: {self.cause}", f"Remedy: {self.remedy}"]
        for item in self.evidence:
            lines.append(f"  evidence: {item}")
        return "\n".join(lines)


def classify_failure(text: str) -> LaunchDiagnosis:
    """Classify captured launch/server output into a known failure cause."""
    for cause, remedy, needles in FAILURE_SIGNATURES:
        hits = [
            line.strip()
            for line in text.splitlines()
            if any(needle in line.lower() for needle in needles)
        ]
        if hits:
            return LaunchDiagnosis(cause=cause, remedy=remedy, evidence=hits[:10])
    return LaunchDiagnosis(
        cause="UNKNOWN",
        remedy=(
            "No known failure signature matched. Inspect the launch log and "
            "the newest RPT in profiles/ for the first ERROR/CRIT line."
        ),
        evidence=[],
    )


def collect_rpt_tail(profile_dir: Path, max_bytes: int = 65536) -> Tuple[Optional[Path], str]:
    """Return (newest RPT path, its tail text) from a profiles directory."""
    profile_dir = Path(profile_dir)
    if not profile_dir.is_dir():
        return None, ""
    try:
        rpts = sorted(
            profile_dir.rglob("*.RPT"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return None, ""
    if not rpts:
        return None, ""
    newest = rpts[0]
    try:
        size = newest.stat().st_size
        with newest.open("r", encoding="utf-8", errors="replace") as handle:
            if size > max_bytes:
                handle.seek(size - max_bytes)
                handle.readline()  # drop the partial first line
            return newest, handle.read()
    except OSError:
        return newest, ""


class LaunchRecorder:
    """Writes a self-describing launch log for one instance start attempt."""

    def __init__(self, instance_root: Path, instance_id: object):
        self.instance_root = Path(instance_root)
        self.instance_id = str(instance_id)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_dir = self.instance_root / "logs"
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            log_dir = self.instance_root
        self.log_path = log_dir / f"dcm_launch_{self.instance_id}_{stamp}.log"
        self.started_at = time.time()

    def _write(self, text: str) -> None:
        try:
            with self.log_path.open("a", encoding="utf-8") as handle:
                handle.write(text)
        except OSError:
            pass

    def record_launch(self, cmd: List[str], cwd: Path, env: Optional[Dict[str, str]]) -> None:
        """Persist the launch command, cwd, and the isolated environment."""
        lines = [
            f"=== DCM launch log (instance {self.instance_id}) "
            f"{datetime.now().isoformat(timespec='seconds')} ===",
            f"cwd: {cwd}",
            f"cmd: {' '.join(shlex.quote(str(c)) for c in cmd)}",
        ]
        if env is not None:
            for key in ("XDG_RUNTIME_DIR", "TMPDIR", "STEAM_RUNTIME_DIR", "HOME"):
                if key in env:
                    lines.append(f"env {key}={env[key]}")
        self._write("\n".join(lines) + "\n")

    def record_result(self, message: str) -> None:
        self._write(f"[{datetime.now().isoformat(timespec='seconds')}] {message}\n")

    def finalize_from_process(
        self,
        process: Optional[subprocess.Popen],
        profile_dir: Path,
        wait_seconds: float = 6.0,
    ) -> Optional[LaunchDiagnosis]:
        """Wait briefly for early death; capture RPT + diagnose.

        Returns a diagnosis when the process died early; returns None when the
        server looks alive at check time.
        """
        if process is None:
            self._write("=== no process handle; nothing to watch ===\n")
            return None
        deadline = time.time() + wait_seconds
        while time.time() < deadline:
            if process.poll() is not None:
                break
            time.sleep(0.25)
        exit_code = process.poll()
        if exit_code is None:
            self._write("=== process still running at check time ===\n")
            return None
        self._write(f"process exited early with code {exit_code}\n")
        rpt_path, rpt_text = collect_rpt_tail(profile_dir)
        if rpt_path is not None:
            self._write(f"--- newest RPT tail: {rpt_path} ---\n{rpt_text}\n")
        diagnosis = classify_failure(rpt_text)
        if diagnosis.cause == "UNKNOWN":
            diagnosis = LaunchDiagnosis(
                cause="EARLY_EXIT",
                remedy=(
                    f"Server exited with code {exit_code} without a "
                    "recognizable RPT error. Check the launch log and run "
                    "'Start in Terminal' to see console output."
                ),
                evidence=[f"exit_code={exit_code}"],
            )
        self._write(diagnosis.summary() + "\n=== end ===\n")
        return diagnosis
