# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayzConfigMaster/LICENSE

"""Tests for launch failure telemetry (Phase 0.2.1)."""

from pathlib import Path

from dayzconfigmaster.server.launch_diagnostics import (
    LaunchRecorder,
    classify_failure,
    collect_rpt_tail,
)


def test_classify_port_in_use() -> None:
    diag = classify_failure(
        "Mon Nov 24 2024 12:00:00 Server initialized\n"
        "Error: Main: Could not bind to port 2302\n"
    )
    assert diag.cause == "PORT_IN_USE"
    assert "port" in diag.remedy.lower()
    assert diag.evidence


def test_classify_steam_init() -> None:
    diag = classify_failure("SteamAPI::Failed to init interface SteamApps\n")
    assert diag.cause == "STEAM_INIT_FAILED"


def test_classify_signature_and_world() -> None:
    assert classify_failure("Signature verification failed for mod X").cause == "SIGNATURE_VERIFICATION"
    assert classify_failure("No world with name 'livonia'").cause == "MISSING_WORLD"


def test_classify_battleye_and_version() -> None:
    be = classify_failure("BE service: cannot init BE, BEpath is invalid")
    assert be.cause == "BATTLEYE_INIT_FAILED"
    ver = classify_failure("Mismatched version, server refused connection")
    assert ver.cause == "VERSION_MISMATCH"
    ver2 = classify_failure("Game version do not match the server version")
    assert ver2.cause == "VERSION_MISMATCH"


def test_classify_unknown() -> None:
    diag = classify_failure("totally unrelated output")
    assert diag.cause == "UNKNOWN"


def test_collect_rpt_tail_picks_newest(tmp_path: Path) -> None:
    old = tmp_path / "old.RPT"
    new = tmp_path / "new.RPT"
    old.write_text("old content\n", encoding="utf-8")
    new.write_text("Version 1.30.1.2\nFatal: boom\n", encoding="utf-8")
    import os
    os.utime(old, (1000, 1000))
    os.utime(new, (9999999999, 9999999999))
    path, text = collect_rpt_tail(tmp_path)
    assert path == new
    assert "Fatal" in text


def test_recorder_writes_command_and_diagnosis(tmp_path: Path) -> None:
    recorder = LaunchRecorder(tmp_path, 1)
    recorder.record_launch(["./DayZServer", "-port=2302"], tmp_path, {"XDG_RUNTIME_DIR": "/tmp/x"})
    content = recorder.log_path.read_text(encoding="utf-8")
    assert "./DayZServer" in content
    assert "XDG_RUNTIME_DIR=/tmp/x" in content

    class DeadProcess:
        def poll(self):
            return 1

    (tmp_path / "profiles").mkdir()
    (tmp_path / "profiles" / "server.RPT").write_text(
        "Version 1.30.1.2\nMain: Could not bind to port 2302\n", encoding="utf-8"
    )
    diag = recorder.finalize_from_process(DeadProcess(), tmp_path / "profiles", wait_seconds=0.1)
    assert diag is not None
    assert diag.cause == "PORT_IN_USE"
    final = recorder.log_path.read_text(encoding="utf-8")
    assert "Cause: PORT_IN_USE" in final
PYEOF_MARKER_UNUSED=1
