# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayZConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Pre-launch port and mod-key checks for DayZ server instances.

Two silent launch killers are covered here:

* A port (game/query/steam) already taken by another process — e.g. a
  manually started "virgin control" server squatting 2302 — previously
  produced no usable error. We probe by binding and, via ``ss``/``netstat``
  where available, name the PID holding the port.
* Missing ``.bikey`` files while ``verifySignatures = 2`` — the server drops
  or rejects mods with no clear GUI feedback. We diff each deployed mod's
  keys against the instance ``keys/`` folder and can copy the missing ones.
"""

from __future__ import annotations

import re
import shutil
import socket
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence

_EADDR_IN_USE = {98, 10048, 48, 99}


@dataclass
class PortStatus:
    """Result of probing one port."""

    port: int
    protocol: str = "udp"
    in_use: bool = False
    holder: str = ""

    def describe(self) -> str:
        if not self.in_use:
            return f"port {self.port}/{self.protocol.upper()} free"
        return (
            f"port {self.port}/{self.protocol.upper()} IN USE "
            f"({self.holder or 'holder unknown'})"
        )


def _pid_holder_linux(port: int) -> str:
    """Best-effort ``PID/name`` string for the process holding *port* (Linux).

    DayZ binds ``0.0.0.0:2302`` as an *unconnected* UDP socket, which only
    shows up in ``ss`` when *all* processes are queried (``-p`` alone). The
    ``-u``/``-t`` filters are applied afterwards by matching ``<proto>`` rows.
    """
    ss = shutil.which("ss")
    if ss:
        out = ""
        for flags in (["-Hapun"], ["-Hupun"], ["-Haptn"], ["-Huptn"]):
            try:
                out = subprocess.run(
                    [ss] + flags, capture_output=True, text=True, timeout=5
                ).stdout
            except (subprocess.SubprocessError, OSError):
                out = ""
            if any(f":{port} " in line or line.rstrip().endswith(f":{port}") for line in out.splitlines()):
                break
        for line in out.splitlines():
            if f":{port} " not in line and not line.rstrip().endswith(f":{port}"):
                continue
            pid_match = re.search(r"pid=(\d+)", line)
            name_match = re.search(r'\("([^"]+)"', line)
            if pid_match:
                name = name_match.group(1) if name_match else "?"
                return f"PID {pid_match.group(1)} ({name})"
            return "port held by another user/process (details need root)"
    netstat = shutil.which("netstat")
    if netstat:
        try:
            out = subprocess.run(
                [netstat, "-tulnp"], capture_output=True, text=True, timeout=5
            ).stdout
        except (subprocess.SubprocessError, OSError):
            out = ""
        for line in out.splitlines():
            if f":{port} " not in line and not line.rstrip().endswith(f":{port}"):
                continue
            parts = line.split()
            if len(parts) >= 7 and "/" in parts[-1]:
                pid, _, name = parts[-1].partition("/")
                return f"PID {pid} ({name})"
            return "port held by another user/process (details need root)"
    return ""


def check_port(port: int, protocol: str = "udp") -> PortStatus:
    """Probe one local port; report whether something already binds it."""
    status = PortStatus(port=port, protocol=protocol)
    kind = socket.SOCK_DGRAM if protocol == "udp" else socket.SOCK_STREAM
    sock = socket.socket(socket.AF_INET, kind)
    try:
        try:
            sock.bind(("0.0.0.0", port))
        except OSError as exc:
            if exc.errno in _EADDR_IN_USE:
                status.in_use = True
            # Any other error is inconclusive: do not block a launch on it.
    finally:
        sock.close()
    if status.in_use:
        status.holder = _pid_holder_linux(port)
    return status


def check_ports(ports: Sequence[int], protocol: str = "udp") -> List[PortStatus]:
    """Probe several ports; return only the occupied ones."""
    busy: List[PortStatus] = []
    for port in ports:
        status = check_port(int(port), protocol=protocol)
        if status.in_use:
            busy.append(status)
    return busy


def collect_mod_keys(mod_paths: Sequence[str]) -> Dict[str, Path]:
    """Map ``.bikey`` stem -> source path across all given mod directories.

    Handles both layouts: ``<mod>/keys/*.bikey`` and ``<mod>/@<name>/keys/*.bikey``.
    """
    found: Dict[str, Path] = {}
    for raw in mod_paths:
        mod_path = Path(raw)
        if not mod_path.is_dir():
            continue
        key_dirs = [mod_path / "keys"]
        try:
            key_dirs.extend(
                child / "keys"
                for child in mod_path.iterdir()
                if child.is_dir() and child.name.startswith("@")
            )
        except OSError:
            pass
        for key_dir in key_dirs:
            if not key_dir.is_dir():
                continue
            try:
                for key_file in key_dir.glob("*.bikey"):
                    found.setdefault(key_file.stem.lower(), key_file)
            except OSError:
                continue
    return found


def missing_mod_keys(instance_root: Path, mod_paths: Sequence[str]) -> Dict[str, Path]:
    """Return ``{key_stem: source_path}`` for keys the instance lacks."""
    instance_keys = Path(instance_root) / "keys"
    mod_keys = collect_mod_keys(mod_paths)
    if not mod_keys:
        return {}
    try:
        existing = {p.stem.lower() for p in instance_keys.glob("*.bikey")}
    except OSError:
        existing = set()
    return {stem: src for stem, src in mod_keys.items() if stem not in existing}


def sync_mod_keys(
    instance_root: Path,
    mod_paths: Sequence[str],
    dry_run: bool = False,
) -> Dict[str, List[str]]:
    """Copy any missing ``.bikey`` files from mods into ``<instance>/keys``.

    Returns ``{"copied": [...], "missing": [...], "skipped": [...]}`` using
    lower-cased key stems. Existing keys are never overwritten.
    """
    result: Dict[str, List[str]] = {"copied": [], "missing": [], "skipped": []}
    instance_keys = Path(instance_root) / "keys"
    mod_keys = collect_mod_keys(mod_paths)
    if not mod_keys:
        return result

    try:
        existing = {p.stem.lower() for p in instance_keys.glob("*.bikey")}
    except OSError:
        existing = set()

    for stem, source in sorted(mod_keys.items()):
        if stem in existing:
            result["skipped"].append(stem)
            continue
        if dry_run:
            result["missing"].append(stem)
            continue
        try:
            instance_keys.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, instance_keys / source.name)
            result["copied"].append(stem)
        except OSError:
            result["missing"].append(stem)
    return result

