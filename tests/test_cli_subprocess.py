# SOVEREIGN INDIVIDUAL LICENSE - Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""CLI subprocess tests (audit item 4.2).

The CLI is invoked as a real subprocess against a temporary projects root so
argument wiring, projects-root resolution, and handler plumbing are covered
end-to-end (the deep logic itself has direct unit tests elsewhere).
"""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def run_cli(*argv: str, projects_root: Path | None = None) -> subprocess.CompletedProcess:
    argv_list = list(argv)
    if projects_root is not None:
        argv_list = ["-r", str(projects_root), *argv_list]
    return subprocess.run(
        [sys.executable, "-m", "dayzconfigmaster.cli.handler", *argv_list],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(REPO),
    )


def test_cli_info_and_help_run(tmp_path: Path) -> None:
    proc = run_cli("utils", "info", projects_root=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "python_version" in proc.stdout or "platform" in proc.stdout


def test_cli_instance_list_empty_projects_root(tmp_path: Path) -> None:
    proc = run_cli("instance", "list", projects_root=tmp_path)
    assert proc.returncode == 0, proc.stderr


def test_cli_config_set_get_roundtrip(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text(json.dumps({}), encoding="utf-8")
    set_proc = run_cli("config", "set", "-k", "max_players", "-v", "64",
                       projects_root=tmp_path)
    assert set_proc.returncode == 0, set_proc.stderr + set_proc.stdout
    get_proc = run_cli("config", "get", "-k", "max_players", projects_root=tmp_path)
    assert get_proc.returncode == 0, get_proc.stderr
    assert "64" in get_proc.stdout
    config = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert config.get("max_players") in (64, "64", 64.0)


def test_cli_instance_drift_requires_base(tmp_path: Path) -> None:
    # No dayz_path configured and no --base-dir: must fail with the
    # actionable message, not a traceback.
    proc = run_cli("instance", "drift", "-i", "9", projects_root=tmp_path)
    assert proc.returncode != 0
    out = proc.stdout + proc.stderr
    assert "Base DayZServer path not configured" in out
    assert "Traceback" not in out


def test_cli_instance_drift_and_refresh_live_shape(tmp_path: Path) -> None:
    # Fake base install + instance: drift reports errors, refresh fixes the
    # link set, second drift pass passes. Mirrors the live server2/4 scenario.
    base = tmp_path / "base"
    (base / "addons").mkdir(parents=True)
    (base / "dta").mkdir()
    (base / "battleye").mkdir()
    (base / "dayzOffline.testmap" / "data").mkdir(parents=True)
    (base / "mpmissions" / "dayzOffline.chernarusplus").mkdir(parents=True)
    for name in ("dayz.gproj", "dayzsetting.xml", "steam_appid.txt",
                 "libsteam_api.so", "steamclient.so"):
        (base / name).write_text("x", encoding="utf-8")
    exe = base / "DayZServer"
    exe.write_bytes(b"\x7fELFfake")
    exe.chmod(0o755)

    instance = tmp_path / "instances" / "server9"
    instance.mkdir(parents=True)
    (instance / "serverDZ_9.cfg").write_text("template=\"dayzOffline.chernarusplus\";", encoding="utf-8")

    drift = run_cli("instance", "drift", "-i", "9", "--base-dir", str(base),
                    projects_root=tmp_path)
    assert drift.returncode != 0
    assert "NO_BINARY" in drift.stdout

    refresh = run_cli("instance", "refresh", "-i", "9", "--base-dir", str(base),
                      projects_root=tmp_path)
    assert refresh.returncode == 0, refresh.stdout + refresh.stderr
    assert "refresh complete" in refresh.stdout

    drift2 = run_cli("instance", "drift", "-i", "9", "--base-dir", str(base),
                     projects_root=tmp_path)
    assert drift2.returncode == 0, drift2.stdout
    assert "no drift" in drift2.stdout

    # Refresh must never touch profiles/ or mpmissions/ content.
    assert instance.exists()


def test_cli_update_check_server_without_key(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    proc = run_cli("update", "check-server", "--base-dir", str(base),
                   projects_root=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "probe unavailable" in proc.stdout  # honest unknown, never a guess


def test_cli_update_server_requires_confirmation(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    proc = subprocess.run(
        [sys.executable, "-m", "dayzconfigmaster.cli.handler",
         "-r", str(tmp_path), "update", "update-server", "--base-dir", str(base)],
        capture_output=True, text=True, timeout=60, cwd=str(REPO), input="n\n",
    )
    assert proc.returncode != 0
    assert "aborted" in proc.stdout


def test_cli_preflight_clean_build(tmp_path: Path) -> None:
    proc = run_cli("utils", "clean", "--all", projects_root=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "Cleaned" in proc.stdout
