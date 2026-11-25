# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Instance deployment pipeline orchestrator (audit item 3.1).

The GUI's ``_prepare_instance_files`` grew into a ~420-line method mixing
filesystem orchestration with Tkinter dialogs. This module owns the
*sequence* of deployment steps; the GUI keeps a thin adapter that supplies
values read from Tk variables and two pure callbacks:

* ``log(message)`` – append one line to the GUI log pane (or any sink), and
* ``confirm(title, body) -> bool`` – the GUI's confirmation dialog. The
  pipeline default denies confirmations (fail-safe for non-interactive use).

Everything else (base-file linking, mod/key deployment, mission deployment
and validation, economy steps, manifest quick-skip) is GUI-agnostic here and
testable with tmp dirs and a fake base install (see
tests/test_deployment_pipeline.py).

The GUI adapter passes bound methods for the per-step helpers; this module
never imports tkinter.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

LogFn = Callable[[str], None]
ConfirmFn = Callable[[str, str], bool]


def _noop_log(_message: str) -> None:
    return None


def _deny_confirm(_title: str, _body: str) -> bool:
    # Fail-safe default: destructive confirmations require explicit approval.
    return False


@dataclass
class InstanceCurrency:
    """Version-currency snapshot for one instance (audit 0.2.8)."""

    instance_id: object
    root: str
    quick_skip_eligible: bool = False
    drifted_items: int = 0
    drift_codes: List[str] = field(default_factory=list)
    missing_keys: int = -1  # -1 = not evaluated (no mod list)
    up_to_date: bool = False

    def label(self) -> str:
        if self.up_to_date:
            status = "up-to-date"
        else:
            codes = ", ".join(self.drift_codes) if self.drift_codes else "drift"
            status = f"DRIFT ({self.drifted_items}: {codes})"
        keys = "" if self.missing_keys < 0 else f" | missing keys: {self.missing_keys}"
        skip = "quick-skip eligible" if self.quick_skip_eligible else "full deploy next start"
        return (
            f"Instance {self.instance_id}: {status} "
            f"({self.drifted_items} drifted){keys} | {skip}"
            if not self.up_to_date
            else f"Instance {self.instance_id}: {status}{keys} | {skip}"
        )


def compute_instance_currency(
    instance_root: Path,
    base_dir: Path,
    mods_str: str = "",
) -> InstanceCurrency:
    """Headless version-currency snapshot for one instance.

    Combines drift report + quick-skip eligibility + bikey sync into one
    cheap read-only check that both the GUI banner and the CLI can render.
    """
    from dayzconfigmaster.server.drift_check import check_instance_drift
    from dayzconfigmaster.server.port_key_check import missing_mod_keys

    instance_root = Path(instance_root)
    base_dir = Path(base_dir)
    instance_id = instance_root.name
    snapshot = InstanceCurrency(instance_id=instance_id, root=str(instance_root))
    if not instance_root.is_dir() or not base_dir.is_dir():
        snapshot.drift_codes = ["MISSING_DIR"]
        return snapshot

    report = check_instance_drift(instance_root, base_dir)
    snapshot.drifted_items = len(report.findings)
    snapshot.drift_codes = sorted({f.fix_id for f in report.findings})
    snapshot.up_to_date = not report.findings

    try:
        from dayzconfigmaster.config.deployment_manifest import (
            DeploymentManifestManager,
            compute_quick_skip_status,
        )

        mgr = DeploymentManifestManager(instance_root)
        manifest = mgr.load()
        if manifest is not None:
            can_skip, _reason = compute_quick_skip_status(instance_root, manifest)
            snapshot.quick_skip_eligible = bool(can_skip)
    except Exception:
        pass

    if mods_str.strip():
        try:
            mod_paths = [m for m in mods_str.split(";") if m.strip()]
            keys = missing_mod_keys(instance_root, mod_paths)
            snapshot.missing_keys = len(keys)
        except Exception:
            pass

    return snapshot



@dataclass
class DeploymentSteps:
    """Bound per-step helpers supplied by the GUI adapter.

    Each mirrors the former ``DayzConfigMasterApp._*`` method signature. They
    are plain callables here so tests can pass stubs and future CLI callers
    can pass the non-GUI implementations.
    """

    sanitize_instance_root: Callable[[str, int], str]
    link_base_server_files: Callable[[Path, Path, str], None]
    sanitize_ban_file: Callable[..., None]
    build_instance_cfgs: Callable[[], Dict[str, str]]
    resolve_world_name: Callable[[str, str], str]
    backup_storage_before_start: Callable[[Path, str], Tuple[bool, str, Any]]
    validate_mission_against_sandbox: Callable[[Path, str, Path], Tuple[bool, List[str]]]
    deploy_mods_and_keys: Callable[[Path, str], str]
    deploy_mission_folder: Callable[..., Tuple[str, str]]
    sanitize_mission_economy_files: Callable[[Path, str], str]
    normalize_aircraft_lifetimes: Callable[[Path, str], str]
    repair_nominal_values: Callable[[Path, str], str]
    apply_mod_integration: Callable[[Path], None]
    validate_final_mission_xml: Callable[[Path, str], Tuple[bool, List[str]]]
    resolve_mod_source_for_manifest: Callable[..., Any]


@dataclass
class DeploymentOutcome:
    """Result of a pipeline run (mirrors the former 4-tuple return)."""

    instance_root: Optional[Path]
    config_filename: Optional[str]
    deployed_mods_str: Optional[str]
    profile_dir: Optional[Path]
    error: Optional[str] = None
    steps_logged: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.error is None and self.instance_root is not None

    def as_tuple(self) -> Tuple[Optional[Path], Optional[str], Optional[str], Optional[str]]:
        if not self.ok:
            return None, self.error, None, None
        return (
            self.instance_root,
            self.config_filename,
            self.deployed_mods_str,
            str(self.profile_dir),
        )


def run_deployment_pipeline(
    *,
    instance: Dict[str, Any],
    dayz_path: str,
    steps: "DeploymentSteps",
    cfg_content: Optional[str] = None,
    log: LogFn = _noop_log,
    confirm: ConfirmFn = _deny_confirm,
) -> DeploymentOutcome:
    """Execute the instance preparation sequence.

    Args:
        instance: Instance variable dict; values are zero-arg callables
            (the GUI's ``{"id": StringVar, ...}`` convention — plain lambdas
            work for non-GUI callers).
        dayz_path: Base DayZ server install path (GUI: ``dayz_path_var``).
        steps: Bound per-step helper callables (see :class:`DeploymentSteps`).
        cfg_content: Optional pre-generated serverDZ.cfg content.
        log: Sink for human-readable progress lines.
        confirm: Destructive-step confirmation dialog; default denies.

    Returns:
        :class:`DeploymentOutcome` whose ``as_tuple()`` reproduces the legacy
        ``_prepare_instance_files`` return contract.
    """
    from dayzconfigmaster.config.deployment_manifest import (
        DeploymentManifestManager,
        compute_quick_skip_status,
    )
    from dayzconfigmaster.config.mission_registry import (
        is_custom_world,
        merge_blank_mission,
        validate_active_mission_geometry,
        validate_blank_mission_source,
    )
    from dayzconfigmaster.config.per_instance_config import PerInstanceConfigManager
    from dayzconfigmaster.mods.integration import ModIntegrationManager

    def fail(message: str) -> DeploymentOutcome:
        return DeploymentOutcome(None, None, None, None, error=message)

    instance_id = int(instance["id"].get() or 1)
    instance_id_str = instance["id"].get()
    config_filename = instance["config_file"].get() or f"serverDZ_{instance_id}.cfg"
    force_redeploy = False

    if not dayz_path:
        return fail("DayZ Server Path is not set. Configure it in Server Control > General Settings.")
    if not Path(dayz_path).exists():
        return fail(f"DayZ Server Path does not exist: {dayz_path}")

    root_folder = instance.get("root_folder", {}).get() or ""
    root_folder = steps.sanitize_instance_root(root_folder, instance_id)
    instance_root = Path(root_folder) if root_folder else Path(dayz_path)

    try:
        instance_root.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        return fail(f"Cannot create instance directory {instance_root}: {exc}")
    if not os.access(instance_root, os.W_OK):
        return fail(f"Instance directory is not writable: {instance_root}")

    profile_path = instance.get("profile", {}).get() or "profiles"
    profile_dir = Path(profile_path)
    if not profile_dir.is_absolute():
        profile_dir = instance_root / profile_dir
    try:
        profile_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        return fail(f"Cannot create profile directory {profile_dir}: {exc}")

    try:
        steps.link_base_server_files(Path(dayz_path), instance_root, config_filename)
    except Exception as exc:
        return fail(f"Failed to link base server files into {instance_root}: {exc}")

    try:
        steps.sanitize_ban_file(Path(dayz_path) / "ban.txt", instance_root / "ban.txt")
        steps.sanitize_ban_file(Path(dayz_path) / "ban.txt", instance_root / "profiles" / "ban.txt")
        steps.sanitize_ban_file(
            Path(dayz_path) / "whitelist.txt", instance_root / "whitelist.txt", whitelist=True
        )
        steps.sanitize_ban_file(
            Path(dayz_path) / "whitelist.txt",
            instance_root / "profiles" / "whitelist.txt",
            whitelist=True,
        )
    except Exception as exc:
        return fail(f"Failed to sanitize ban/whitelist files: {exc}")

    mods_str = instance.get("mods_str_fn", lambda: "")()
    map_display_name = instance.get("map", {}).get() or ""
    workshop_dir = instance.get("workshop_dir", lambda: "")()
    mission_source = instance.get("mission_path")
    mission_source_str = mission_source.get() if mission_source is not None else ""
    mission_source_path = Path(mission_source_str) if mission_source_str.strip() else None

    if not cfg_content:
        all_configs = steps.build_instance_cfgs()
        cfg_content = all_configs.get(config_filename, "")
    cfg_content = cfg_content or ""

    per_instance_mgr = PerInstanceConfigManager(instance_root)
    options = per_instance_mgr.load_deployment_options()
    spawn_loadout = per_instance_mgr.load_spawn_loadout()
    mod_settings_overrides = per_instance_mgr.load_mod_settings_overrides()

    world_name = steps.resolve_world_name(map_display_name, workshop_dir) or map_display_name
    if world_name.lower().startswith("dayzoffline.") or world_name.lower().startswith("dayz."):
        mission_target_name = world_name
        world_token = world_name.split(".", 1)[1]
    else:
        mission_target_name = f"dayzOffline.{world_name}"
        world_token = world_name
    active_mission_path = instance_root / "mpmissions" / mission_target_name

    # Custom map mission-source locking.
    if is_custom_world(world_token, base_server_dir=Path(dayz_path)):
        source_ok = False
        source_msgs: List[str] = []
        if mission_source_path is not None:
            source_ok, source_msgs = validate_blank_mission_source(mission_source_path)
            for msg in source_msgs:
                log(f"Instance {instance_id} blank source: {msg}")

        if options.require_mission_source_for_custom_maps and not source_ok:
            return fail(
                f"Instance {instance_id} is configured for custom map "
                f"'{map_display_name}' but has no valid blank mission source. "
                f"Set Mission Path in the instance editor to the map's blank "
                f"mission folder, or disable 'Require blank mission source for "
                f"custom maps'."
            )

        if options.validate_mission_geometry and source_ok and active_mission_path.exists():
            geom_ok, geom_msgs = validate_active_mission_geometry(
                active_mission_path, mission_source_path
            )
            for msg in geom_msgs:
                log(f"Instance {instance_id} geometry: {msg}")
            if not geom_ok and not options.merge_blank_mission:
                return fail(
                    f"Instance {instance_id} active mission geometry does not "
                    f"match the blank source for '{map_display_name}'. Enable "
                    f"'Merge blank mission files into active mission' to repair, "
                    f"or fix the mission folder manually."
                )

    if options.backup_storage_before_start:
        backup_ok, backup_msg, _backup_path = steps.backup_storage_before_start(
            instance_root, instance_id_str
        )
        log(f"Instance {instance_id}: {backup_msg}")
        if not backup_ok:
            return fail(backup_msg)

    if options.validate_against_sandbox and mission_target_name:
        valid, validation_msgs = steps.validate_mission_against_sandbox(
            instance_root, mission_target_name, Path(dayz_path)
        )
        for msg in validation_msgs:
            log(f"Instance {instance_id} sandbox: {msg}")
        if not valid and options.any_xml_modification_enabled():
            if not confirm(
                "Sandbox Mismatch",
                f"Instance {instance_id} mission XML differs from factory files.\n\n"
                "XML-modifying steps are enabled. Continuing will overwrite those "
                "differences.\n\n"
                "A backup of players.db and storage_1/data was already created.\n\n"
                "Do you want to continue?",
            ):
                return fail("Aborted by user due to sandbox mismatch.")

    if options.require_confirmation_for_xml_changes and options.any_xml_modification_enabled():
        enabled_steps = []
        if options.sanitize_mission_economy:
            enabled_steps.append("sanitize mission economy")
        if options.normalize_aircraft_lifetimes:
            enabled_steps.append("normalize aircraft lifetimes")
        if options.repair_nominal_values:
            enabled_steps.append("repair nominal values")
        if options.apply_mod_integration:
            enabled_steps.append("apply mod integration")
        if options.apply_spawn_loadout:
            enabled_steps.append("apply spawn loadout")
        if options.apply_mod_settings_overrides:
            enabled_steps.append("apply mod settings overrides")
        if not confirm(
            "Confirm XML Modifications",
            f"Instance {instance_id} has the following XML-modifying steps enabled:\n\n"
            + "\n".join(f"  \u2022 {s}" for s in enabled_steps)
            + "\n\nA backup was already created. Continue?",
        ):
            return fail("Aborted by user: XML modifications not confirmed.")


    mod_integration_state = ModIntegrationManager(instance_root).load_state()

    manifest_mgr = DeploymentManifestManager(instance_root)
    current_manifest = manifest_mgr.compute(
        instance=instance,
        dayz_server_path=Path(dayz_path),
        instance_root=instance_root,
        mods_str=mods_str,
        mission_source_path=mission_source_path,
        spawn_loadout=spawn_loadout.to_dict(),
        mod_settings_overrides={k: v.to_dict() for k, v in mod_settings_overrides.items()},
        mod_integration_state=mod_integration_state,
        cfg_content=cfg_content,
        resolve_mod_source=steps.resolve_mod_source_for_manifest,
    )

    can_skip, skip_reason = compute_quick_skip_status(instance_root, current_manifest)
    mission_target = ""
    deployed_mods_str = mods_str
    if can_skip and not force_redeploy and not options.deploy_mission_folder:
        log(
            f"Instance {instance_id}: deployment manifest matches ({skip_reason}); "
            "skipping slow deployment steps."
        )
        mission_target = mission_target_name
    else:
        log(f"Instance {instance_id}: full deployment required ({skip_reason}).")
        try:
            deployed_mods_str = steps.deploy_mods_and_keys(instance_root, mods_str)
        except Exception as exc:
            return fail(f"Failed to deploy mods/keys: {exc}")

        try:
            mission_msg, mission_target = steps.deploy_mission_folder(
                instance_root=instance_root,
                dayz_path=Path(dayz_path),
                map_display_name=map_display_name,
                workshop_dir=workshop_dir,
                mission_source_path=mission_source_path,
                force_fresh=options.deploy_mission_folder,
                require_source_for_custom_maps=options.require_mission_source_for_custom_maps,
            )
            log(f"Instance {instance_id} mission: {mission_msg}")
            if mission_msg.startswith("ERROR"):
                return fail(mission_msg)
        except Exception as exc:
            return fail(f"Failed to deploy mission folder: {exc}")

        manifest_mgr.save(current_manifest)

    # --- Checkbox-driven maintenance steps (run on every start if enabled) ---

    if (
        options.merge_blank_mission
        and mission_source_path is not None
        and mission_source_path.exists()
        and is_custom_world(world_token)
        and mission_target
    ):
        active_mission = instance_root / "mpmissions" / mission_target
        merge_ok, merge_msgs = merge_blank_mission(mission_source_path, active_mission)
        for msg in merge_msgs:
            log(f"Instance {instance_id} merge: {msg}")
        if not merge_ok:
            return fail(f"Failed to merge blank mission: {merge_msgs[-1]}")

    if mission_target:
        if options.sanitize_mission_economy:
            sanitize_msg = steps.sanitize_mission_economy_files(instance_root, mission_target)
            log(f"Instance {instance_id} economy sanitize: {sanitize_msg}")
        if options.normalize_aircraft_lifetimes:
            lifetime_msg = steps.normalize_aircraft_lifetimes(instance_root, mission_target)
            log(f"Instance {instance_id} aircraft lifetime: {lifetime_msg}")
        if options.repair_nominal_values:
            nominal_msg = steps.repair_nominal_values(instance_root, mission_target)
            log(f"Instance {instance_id} nominal repair: {nominal_msg}")

    if options.apply_mod_integration:
        try:
            steps.apply_mod_integration(instance_root)
        except Exception as exc:
            return fail(f"Failed to apply mod integration: {exc}")

    if options.apply_spawn_loadout or options.apply_mod_settings_overrides:
        try:
            mission_dir = ModIntegrationManager(instance_root)._find_mission_dir()
            workshop_path = Path(workshop_dir) if workshop_dir else None

            if options.apply_spawn_loadout and mission_dir is not None:
                log(f"Applying spawn loadout to {mission_dir.name}...")
                ok, messages = per_instance_mgr.apply_spawn_loadout(mission_dir, workshop_path)
                for msg in messages:
                    log(f"Spawn loadout: {msg}")
                if not ok:
                    return fail("One or more spawn loadout entries failed.")

            if options.apply_mod_settings_overrides:
                ok, messages = per_instance_mgr.apply_mod_settings_overrides(
                    instance_root, mission_dir
                )
                for msg in messages:
                    log(f"Mod settings: {msg}")
                if not ok:
                    return fail("One or more mod-settings overrides failed.")
        except Exception as exc:
            return fail(f"Failed to apply per-instance configuration: {exc}")

    if not cfg_content:
        all_configs = steps.build_instance_cfgs()
        cfg_content = all_configs.get(config_filename, "")
        if not cfg_content:
            return fail(f"Could not generate config content for {config_filename}")

        for filename, content in all_configs.items():
            if filename == config_filename or not filename.endswith((".xml", ".json")):
                continue
            if f"_{instance_id}" in filename:
                try:
                    (instance_root / filename).write_text(content, encoding="utf-8")
                except Exception as exc:
                    return fail(f"Failed to write {instance_root / filename}: {exc}")

    cfg_path = instance_root / config_filename
    try:
        cfg_path.write_text(cfg_content, encoding="utf-8")
    except Exception as exc:
        return fail(f"Failed to write {cfg_path}: {exc}")

    if mission_target_name:
        final_ok, final_msgs = steps.validate_final_mission_xml(instance_root, mission_target_name)
        for msg in final_msgs:
            log(f"Instance {instance_id} final validation: {msg}")
        if not final_ok:
            return fail(
                f"Instance {instance_id} final mission XML validation failed. "
                f"See log for details."
            )

    return DeploymentOutcome(
        instance_root=instance_root,
        config_filename=config_filename,
        deployed_mods_str=deployed_mods_str,
        profile_dir=profile_dir,
    )




