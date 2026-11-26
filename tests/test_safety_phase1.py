# SOVEREIGN INDIVIDUAL LICENSE - Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DCM/LICENSE

"""Regression tests for Phase 1 safety hardening.

Covers the guarded destructive helpers (path traversal, file-as-backup),
name-timestamp retention, RCon password defaults, and source-hygiene checks.
"""

from datetime import datetime
from pathlib import Path

import pytest

from dayzconfigmaster.backups.manager import BackupManager
from dayzconfigmaster.rcon.client import RConClient, RConError
from dayzconfigmaster.utils.safe_fs import (
    UnsafePathError,
    assert_within,
    backup_age_reference,
    backup_name_timestamp,
    safe_restore,
    safe_rmtree,
)


# --------------------------------------------------------------------------
# safe_fs primitives
# --------------------------------------------------------------------------

def test_assert_within_blocks_traversal(tmp_path: Path) -> None:
    allowed = tmp_path / "backups"
    allowed.mkdir()
    with pytest.raises(UnsafePathError):
        assert_within(allowed / "../../etc", allowed)
    with pytest.raises(UnsafePathError):
        assert_within("/etc/passwd", allowed)
    with pytest.raises(UnsafePathError):
        assert_within(allowed, allowed)  # root itself refused
    inside = allowed / "ok"
    assert assert_within(inside, allowed) == inside.resolve()


def test_safe_rmtree_guards(tmp_path: Path) -> None:
    root = tmp_path / "root"
    (root / "keep").mkdir(parents=True)
    victim = root / "gone"
    victim.mkdir()
    (victim / "f.txt").write_text("x", encoding="utf-8")

    safe_rmtree(victim, root)  # allowed
    assert not victim.exists()
    assert (root / "keep").exists()

    with pytest.raises(UnsafePathError):
        safe_rmtree(root, root)
    outside = tmp_path / "outside"
    outside.mkdir()
    with pytest.raises(UnsafePathError):
        safe_rmtree(outside, root)
    assert outside.exists()


def test_safe_rmtree_unlinks_symlink_without_following(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    precious = tmp_path / "precious"
    precious.mkdir()
    (precious / "data.txt").write_text("keep me", encoding="utf-8")
    link = root / "evil_link"
    link.symlink_to(precious, target_is_directory=True)

    safe_rmtree(link, root)
    assert not link.exists()
    assert (precious / "data.txt").read_text() == "keep me"


def test_safe_restore_traversal_attacks(tmp_path: Path) -> None:
    projects = tmp_path / "projects"
    install = projects / "DayZServer"
    (install / "cfg").mkdir(parents=True)
    (install / "cfg" / "serverDZ.cfg").write_text("live", encoding="utf-8")
    backups = projects / "backups"
    backups.mkdir(parents=True)

    with pytest.raises(UnsafePathError):
        safe_restore(backups / "../../DayZServer", install, backups)
    assert (install / "cfg" / "serverDZ.cfg").read_text() == "live"

    fake = backups / "not_a_dir"
    fake.write_text("x", encoding="utf-8")
    with pytest.raises(UnsafePathError):
        safe_restore(fake, install, backups)
    assert install.exists()

    elsewhere = tmp_path / "somewhere_else"
    elsewhere.mkdir()
    with pytest.raises(UnsafePathError):
        safe_restore(elsewhere, install, backups)
    assert install.exists()


def test_safe_restore_happy_path(tmp_path: Path) -> None:
    projects = tmp_path / "projects"
    install = projects / "DayZServer"
    install.mkdir(parents=True)
    (install / "old.txt").write_text("old", encoding="utf-8")
    backups = projects / "backups"
    real = backups / "backup_20261124_101010"
    real.mkdir(parents=True)
    (real / "new.txt").write_text("new", encoding="utf-8")



# --------------------------------------------------------------------------
# BackupManager.restore_backup: the original incident scenario
# --------------------------------------------------------------------------

def _make_manager(tmp_path: Path) -> BackupManager:
    projects = tmp_path / "projects"
    (projects / "DayZServer" / "cfg").mkdir(parents=True)
    (projects / "DayZServer" / "cfg" / "serverDZ.cfg").write_text("live", encoding="utf-8")
    (projects / "backups").mkdir(parents=True)
    return BackupManager(str(projects))


def test_manager_restore_refuses_traversal(tmp_path: Path) -> None:
    mgr = _make_manager(tmp_path)
    install = mgr.projects_root / "DayZServer"

    ok, msg = mgr.restore_backup("../../DayZServer")
    assert ok is False
    assert "safety guard" in msg
    assert install.exists()
    assert (install / "cfg" / "serverDZ.cfg").exists()

    ok, msg = mgr.restore_backup("../..")
    assert ok is False
    assert install.exists()


def test_manager_restore_refuses_file_backup(tmp_path: Path) -> None:
    mgr = _make_manager(tmp_path)
    install = mgr.projects_root / "DayZServer"
    (mgr.backup_dir / "evil").write_text("not a dir", encoding="utf-8")

    ok, msg = mgr.restore_backup("evil")
    assert ok is False
    assert "safety guard" in msg
    assert install.exists()


def test_manager_restore_valid_backup(tmp_path: Path) -> None:
    mgr = _make_manager(tmp_path)
    backup = mgr.backup_dir / "backup_20261124_101010"
    backup.mkdir()
    (backup / "marker.txt").write_text("restored", encoding="utf-8")

    ok, msg = mgr.restore_backup("backup_20261124_101010")
    assert ok is True, msg
    assert (mgr.projects_root / "DayZServer" / "marker.txt").exists()


# --------------------------------------------------------------------------
# Name-timestamp retention (1.3)
# --------------------------------------------------------------------------

def test_backup_name_timestamp() -> None:
    stamp = backup_name_timestamp("storage_1_enoch_20261124_210431")
    assert stamp == datetime(2026, 11, 24, 21, 4, 31)
    assert backup_name_timestamp("no_timestamp_here") is None
    assert backup_name_timestamp("backup_20261332_999999") is None  # invalid date


def test_backup_age_reference_prefers_name(tmp_path: Path) -> None:
    import os

    ancient_name = tmp_path / "backup_20200101_000000"
    ancient_name.mkdir()
    # Fresh mtime (as after a copy/rsync) must NOT mask the old name stamp.
    os.utime(ancient_name, (9999999999, 9999999999))
    assert backup_age_reference(ancient_name) == datetime(2020, 1, 1, 0, 0, 0)

    plain = tmp_path / "manual_backup"
    plain.mkdir()
    ref = backup_age_reference(plain)
    assert abs((datetime.now() - ref).total_seconds()) < 60


# --------------------------------------------------------------------------
# RCon: no silent default password (1.5)
# --------------------------------------------------------------------------

def test_rcon_requires_password() -> None:
    with pytest.raises(RConError):
        RConClient("localhost", 2306)
    with pytest.raises(RConError):
        RConClient("localhost", 2306, password="")
    client = RConClient("localhost", 2306, password="secret")
    assert client.password == "secret"


# --------------------------------------------------------------------------
# Source hygiene: no hardcoded machine paths, no unguarded rmtree (1.2/1.4)
# --------------------------------------------------------------------------

def _grep_sources(pattern: str, extra_paths: tuple = ()) -> list:
    import subprocess

    out = subprocess.run(
        ["grep", "-rn", pattern, "dayzconfigmaster", *extra_paths,
         "--include=*.py", "--include=*.md", "--include=*.cfg", "--include=*.toml"],
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parents[1]),
    ).stdout
    return [line for line in out.splitlines() if line.strip()]


def test_no_hardcoded_home_paths_in_sources() -> None:
    # Scan the *shipped* surface: package, tools/, main.py, root docs.
    # AUDIT-REMEDIATION-PLAN.md documents the historical incident (with
    # /home/sysadmin paths) and is deliberately excluded.
    offenders = [
        line
        for line in _grep_sources(
            "/home/sysadmin", extra_paths=("tools", "wiki", "README.md")
        )
        if "AUDIT-REMEDIATION-PLAN.md" not in line
    ]
    assert offenders == [], "hardcoded home paths found:\n" + "\n".join(offenders)


def test_no_raw_shutil_rmtree_outside_safe_fs() -> None:
    offenders = [
        line
        for line in _grep_sources("shutil.rmtree")
        if "utils/safe_fs.py" not in line
    ]
    assert offenders == [], "unguarded shutil.rmtree call sites:\n" + "\n".join(offenders)


def test_no_os_system_calls() -> None:
    offenders = [
        line for line in _grep_sources("os.system(")
        if "test_" not in line
    ]
    assert offenders == [], "os.system call sites remain:\n" + "\n".join(offenders)
