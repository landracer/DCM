# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Cfg-field drift tests (audit item 5.3)."""

import subprocess
import sys
from pathlib import Path

from dayzconfigmaster.config.cfg_drift import (
    GENERATOR_KNOWN_KEYS,
    check_cfg_field_drift,
    parse_cfg_keys,
)

REPO = Path(__file__).resolve().parents[1]


def write_cfg(base: Path, keys: list) -> None:
    base.mkdir(parents=True, exist_ok=True)
    body = "\n".join(f'{k} = "x";  // comment' for k in keys)
    (base / "serverDZ.cfg").write_text(
        "// DayZ Config\n" + body + "\n// commented = 1;\n", encoding="utf-8"
    )


def test_parse_ignores_comments_and_picks_keys() -> None:
    text = 'hostname = "a";\n// port = 1;\n  maxPlayers = 60; // c\nrandom text\n'
    assert parse_cfg_keys(text) == ["hostname", "maxPlayers"]


def test_no_drift_for_known_keys(tmp_path: Path) -> None:
    base = tmp_path / "base"
    write_cfg(base, ["hostname", "maxPlayers", "verifySignatures", "template"])
    r = check_cfg_field_drift(base)
    assert not r.has_drift
    assert "all 4 stock fields are known" in r.summary()


def test_new_stock_field_flagged(tmp_path: Path) -> None:
    base = tmp_path / "base"
    write_cfg(base, ["hostname", "totallyNewEngineTweak"])
    r = check_cfg_field_drift(base)
    assert r.has_drift
    assert r.unknown_keys == ["totallyNewEngineTweak"]
    assert "add them to the config generator/UI" in r.summary()


def test_mod_key_intentionally_ignored(tmp_path: Path) -> None:
    base = tmp_path / "base"
    write_cfg(base, ["hostname", "mod"])
    r = check_cfg_field_drift(base)
    assert not r.has_drift


def test_missing_cfg_reports_error(tmp_path: Path) -> None:
    r = check_cfg_field_drift(tmp_path / "nope")
    assert r.error
    assert "unavailable" in r.summary()


def test_generator_golden_key_sync() -> None:
    """The explicit GENERATOR_KNOWN_KEYS list must stay in sync with the
    generator source: every `key = ...;` line it emits is registered.

    Extraction targets only output lines — `lines.append(...)` calls — and
    pulls the cfg key that immediately precedes ` = ` inside the (f-)string.
    Python-side `result = ...` assignments are never inspected.
    """
    import re

    src = (REPO / "dayzconfigmaster" / "config" / "cfg_generator.py").read_text(
        encoding="utf-8"
    )
    key_in_string = re.compile(
        r"""^\s*lines\.append\(\s*f?['"]\s*//?\s*([A-Za-z_][A-Za-z0-9_]*)\s*="""
    )
    emitted = set()
    for line in src.splitlines():
        m = key_in_string.match(line)
        if m:
            emitted.add(m.group(1))

    assert emitted, "extraction pattern matched nothing — generator format changed?"
    # mod: handled via -mod= CLI flag on purpose; timeSettings/weather: legacy
    # commented-out lines. None of these are real emitted cfg keys.
    deliberate_nonkeys = {"mod", "timeSettings", "weather", "mapSize"}
    unregistered = emitted - GENERATOR_KNOWN_KEYS - deliberate_nonkeys
    assert not unregistered, f"generator emits unregistered keys: {unregistered}"



def test_cli_check_cfg_fields(tmp_path: Path) -> None:
    base = tmp_path / "base"
    write_cfg(base, ["hostname", "brandNewField9000"])
    proc = subprocess.run(
        [sys.executable, "-m", "dayzconfigmaster.cli.handler",
         "-r", str(tmp_path), "update", "check-cfg-fields",
         "--base-dir", str(base)],
        capture_output=True, text=True, timeout=60, cwd=str(REPO),
    )
    assert proc.returncode != 0  # drift -> non-zero
    assert "brandNewField9000" in proc.stdout
