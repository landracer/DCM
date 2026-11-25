# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Deployment pipeline extraction tests (audit item 3.1).

The orchestration formerly embedded in the GUI's 423-line
``_prepare_instance_files`` now lives in
``dayzconfigmaster.server.deployment_pipeline`` and is fully headless — these
tests exercise it with stub step handlers.
"""

from pathlib import Path

import pytest

from dayzconfigmaster.server.deployment_pipeline import (
    DeploymentSteps,
    run_deployment_pipeline,
)


def make_steps(tmp_path: Path, calls: list, inst_root: Path | None = None, **overrides) -> DeploymentSteps:
    def rec(name, ret=None, fn=None):
        def _f(*a, **k):
            calls.append(name)
            if fn:
                return fn(*a, **k)
            return ret
        return _f

    defaults = dict(
        sanitize_instance_root=rec(
            "sanitize_root",
            fn=lambda rf, n: rf or str(inst_root) if inst_root else rf,
        ),
        link_base_server_files=rec("link"),
        sanitize_ban_file=rec("ban"),
        build_instance_cfgs=rec("cfgs", ret={"serverDZ_1.cfg": "hostname=test;"}),
        resolve_world_name=rec("world", ret="ChernarusPlus"),
        backup_storage_before_start=rec("backup", ret=(True, "backup ok", None)),
        validate_mission_against_sandbox=rec("sandbox", ret=(True, [])),
        deploy_mods_and_keys=rec("mods", ret=""),
        deploy_mission_folder=rec(
            "mission", ret=("Mission deployed", "dayzOffline.livonia")
        ),
        sanitize_mission_economy_files=rec("economy", ret="no changes"),
        normalize_aircraft_lifetimes=rec("aircraft", ret="no changes"),
        repair_nominal_values=rec("nominal", ret="no changes"),
        apply_mod_integration=rec("integration"),
        validate_final_mission_xml=rec("final", ret=(True, [])),
        resolve_mod_source_for_manifest=rec("modsrc", ret=None),
    )
    defaults.update(overrides)
    return DeploymentSteps(**defaults)


class Var:
    """Minimal StringVar stand-in (zero-arg .get())."""

    def __init__(self, value: str) -> None:
        self._value = value

    def get(self) -> str:
        return self._value


def make_instance(root: Path) -> dict:
    return {
        "id": Var("1"),
        "config_file": Var("serverDZ_1.cfg"),
        "root_folder": Var(str(root)),
        "profile": Var("profiles"),
        "map": Var("ChernarusPlus"),
        "mission_path": Var(""),
    }


@pytest.fixture()
def base(tmp_path: Path) -> Path:
    """Fake base install; map used in tests is a built-in stock world."""
    dayz = tmp_path / "base"
    (dayz / "mpmissions" / "dayzOffline.chernarusplus").mkdir(parents=True)
    return dayz


def test_happy_path_order_and_outcome(tmp_path: Path, base: Path) -> None:
    calls: list = []
    inst_root = tmp_path / "inst"
    inst = make_instance(inst_root)
    inst["mods_str_fn"] = lambda: ""
    inst["workshop_dir"] = lambda: ""

    logs: list = []
    outcome = run_deployment_pipeline(
        instance=inst,
        dayz_path=str(base),
        steps=make_steps(tmp_path, calls, inst_root=inst_root),
        log=logs.append,
    )
    assert outcome.ok
    root, cfg_file, mods_str, profile_dir = outcome.as_tuple()
    assert root == inst_root
    assert cfg_file == "serverDZ_1.cfg"
    assert profile_dir == str(inst_root / "profiles")

    # Ordering: link before mods deployment, final validation last.
    assert calls.index("link") < calls.index("mods")
    assert calls[-1] == "final"
    # Config written to instance root.
    assert (inst_root / "serverDZ_1.cfg").read_text() == "hostname=test;"


def test_missing_dayz_path_fails_early(tmp_path: Path) -> None:
    calls: list = []
    inst = make_instance(tmp_path / "inst")
    outcome = run_deployment_pipeline(
        instance=inst, dayz_path="", steps=make_steps(tmp_path, calls)
    )
    assert not outcome.ok
    assert "DayZ Server Path is not set" in outcome.error
    assert calls == []


def test_nonexistent_dayz_path_fails(tmp_path: Path, base: Path) -> None:
    calls: list = []
    inst = make_instance(tmp_path / "inst")
    outcome = run_deployment_pipeline(
        instance=inst, dayz_path=str(base / "nope"), steps=make_steps(tmp_path, calls)
    )
    assert not outcome.ok
    assert "does not exist" in outcome.error


def test_link_failure_propagates(tmp_path: Path, base: Path) -> None:
    calls: list = []

    def boom(*a, **k):
        raise RuntimeError("symlinks broke")

    inst = make_instance(tmp_path / "inst")
    outcome = run_deployment_pipeline(
        instance=inst,
        dayz_path=str(base),
        steps=make_steps(tmp_path, calls, link_base_server_files=boom),
    )
    assert not outcome.ok
    assert "Failed to link base server files" in outcome.error


def test_sandbox_mismatch_denied_abort(tmp_path: Path, base: Path) -> None:
    calls: list = []
    inst = make_instance(tmp_path / "inst")
    # Enable XML modifications + sandbox mismatch so a confirmation is needed.
    inst_root = tmp_path / "inst"
    inst_root.mkdir(parents=True, exist_ok=True)
    from dayzconfigmaster.config.per_instance_config import (
        PerInstanceConfigManager,
        DeploymentOptions,
    )

    mgr = PerInstanceConfigManager(inst_root)
    opts = DeploymentOptions()
    opts.sanitize_mission_economy = True
    opts.require_confirmation_for_xml_changes = True
    mgr.save_deployment_options(opts)

    outcome = run_deployment_pipeline(
        instance=inst,
        dayz_path=str(base),
        steps=make_steps(tmp_path, calls),
        confirm=lambda t, b: False,
    )
    # Default options do not enable sandbox validation, so only the XML
    # modification confirmation can trigger; denying it must abort cleanly.
    assert not outcome.ok
    assert "XML modifications not confirmed" in outcome.error


def test_mission_error_blocks(tmp_path: Path, base: Path) -> None:
    calls: list = []
    inst = make_instance(tmp_path / "inst")
    outcome = run_deployment_pipeline(
        instance=inst,
        dayz_path=str(base),
        steps=make_steps(
            tmp_path,
            calls,
            deploy_mission_folder=lambda **k: ("ERROR: no mission source", ""),
        ),
    )
    assert not outcome.ok
    assert "no mission source" in outcome.error

def test_empty_root_folder_falls_back_to_sanitizer_default(tmp_path: Path, base: Path) -> None:
    """GUI semantics: empty root_folder var -> sanitizer returns default root."""
    calls: list = []
    inst_root = tmp_path / "projects" / "server1"
    inst = make_instance(inst_root)
    inst["root_folder"] = Var("")  # user never set an explicit root

    outcome = run_deployment_pipeline(
        instance=inst,
        dayz_path=str(base),
        steps=make_steps(tmp_path, calls, inst_root=inst_root),
    )
    assert outcome.ok
    assert outcome.instance_root == inst_root
    assert "sanitize_root" in calls


def test_cfg_write_failure_propagates(tmp_path: Path, base: Path) -> None:
    calls: list = []
    inst = make_instance(tmp_path / "inst")

    def bad_cfgs():
        return {}  # no entry for serverDZ_1.cfg -> generation failure path

    steps = make_steps(tmp_path, calls, build_instance_cfgs=bad_cfgs)
    # cfg_content stays empty through the pipeline; final generation fails.
    inst["root_folder"] = Var(str(tmp_path / "inst"))
    outcome = run_deployment_pipeline(
        instance=inst, dayz_path=str(base), steps=steps
    )
    assert not outcome.ok
    assert "Could not generate config content" in outcome.error


def test_confirm_default_denies(tmp_path: Path, base: Path) -> None:
    """Without a confirm callback, XML-modification runs must abort (fail-safe)."""
    calls: list = []
    inst_root = tmp_path / "inst"
    inst_root.mkdir(parents=True, exist_ok=True)
    from dayzconfigmaster.config.per_instance_config import (
        DeploymentOptions,
        PerInstanceConfigManager,
    )

    mgr = PerInstanceConfigManager(inst_root)
    opts = DeploymentOptions()
    opts.sanitize_mission_economy = True
    opts.require_confirmation_for_xml_changes = True
    mgr.save_deployment_options(opts)

    inst = make_instance(inst_root)
    outcome = run_deployment_pipeline(
        instance=inst, dayz_path=str(base), steps=make_steps(tmp_path, calls)
    )
    assert not outcome.ok
    assert "XML modifications not confirmed" in outcome.error
    # The abort happens before any deployment step runs.
    assert "mods" not in calls
