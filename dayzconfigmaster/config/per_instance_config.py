# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""Per-instance configuration storage for DayZConfigMaster.

Each server instance can have its own:
- Spawn loadout (enabled mod spawnables with counts)
- Mod settings overrides (per-instance copies of workshop/mission config files)

This module is headless and can be used by both the GUI and the deployment
pipeline.  All paths are absolute and resolved before storage.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_SPAWN_COUNT = 10


@dataclass
class DeploymentOptions:
    """Runtime-toggleable deployment steps for one instance.

    All XML-modifying steps default to False so a fresh checkout cannot
    silently alter factory mission files.  Backup and validation default to
    True because they are read-only safety measures.
    """

    deploy_mission_folder: bool = False
    merge_blank_mission: bool = False
    require_mission_source_for_custom_maps: bool = True
    validate_mission_geometry: bool = True
    sanitize_mission_economy: bool = False
    normalize_aircraft_lifetimes: bool = False
    repair_nominal_values: bool = False
    apply_mod_integration: bool = False
    apply_spawn_loadout: bool = False
    apply_mod_settings_overrides: bool = False
    backup_storage_before_start: bool = True
    validate_against_sandbox: bool = True
    require_confirmation_for_xml_changes: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "deploy_mission_folder": self.deploy_mission_folder,
            "merge_blank_mission": self.merge_blank_mission,
            "require_mission_source_for_custom_maps": self.require_mission_source_for_custom_maps,
            "validate_mission_geometry": self.validate_mission_geometry,
            "sanitize_mission_economy": self.sanitize_mission_economy,
            "normalize_aircraft_lifetimes": self.normalize_aircraft_lifetimes,
            "repair_nominal_values": self.repair_nominal_values,
            "apply_mod_integration": self.apply_mod_integration,
            "apply_spawn_loadout": self.apply_spawn_loadout,
            "apply_mod_settings_overrides": self.apply_mod_settings_overrides,
            "backup_storage_before_start": self.backup_storage_before_start,
            "validate_against_sandbox": self.validate_against_sandbox,
            "require_confirmation_for_xml_changes": self.require_confirmation_for_xml_changes,
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "DeploymentOptions":
        if data is None:
            return cls()
        return cls(
            deploy_mission_folder=data.get("deploy_mission_folder", False),
            merge_blank_mission=data.get("merge_blank_mission", False),
            require_mission_source_for_custom_maps=data.get(
                "require_mission_source_for_custom_maps", True
            ),
            validate_mission_geometry=data.get("validate_mission_geometry", True),
            sanitize_mission_economy=data.get("sanitize_mission_economy", False),
            normalize_aircraft_lifetimes=data.get("normalize_aircraft_lifetimes", False),
            repair_nominal_values=data.get("repair_nominal_values", False),
            apply_mod_integration=data.get("apply_mod_integration", False),
            apply_spawn_loadout=data.get("apply_spawn_loadout", False),
            apply_mod_settings_overrides=data.get("apply_mod_settings_overrides", False),
            backup_storage_before_start=data.get("backup_storage_before_start", True),
            validate_against_sandbox=data.get("validate_against_sandbox", True),
            require_confirmation_for_xml_changes=data.get(
                "require_confirmation_for_xml_changes", True
            ),
        )

    def any_xml_modification_enabled(self) -> bool:
        """Return True if any step that can alter XML is enabled."""
        return any(
            (
                self.sanitize_mission_economy,
                self.normalize_aircraft_lifetimes,
                self.repair_nominal_values,
                self.apply_mod_integration,
                self.apply_spawn_loadout,
                self.apply_mod_settings_overrides,
            )
        )


@dataclass
class InstanceServerConfig:
    """Per-instance overrides for serverDZ.cfg values.

    ``None`` means "inherit from the global Server Config (Core tab)".
    Any non-None value overrides the global default when generating the
    instance's serverDZ.cfg file.
    """

    hostname: Optional[str] = None
    max_players: Optional[int] = None
    password: Optional[str] = None
    password_admin: Optional[str] = None
    description: Optional[str] = None
    enable_whitelist: Optional[str] = None
    verify_signatures: Optional[str] = None
    force_same_build: Optional[str] = None
    disable_von: Optional[str] = None
    von_codec_quality: Optional[int] = None
    disable_3rd_person: Optional[str] = None
    disable_crosshair: Optional[str] = None
    disable_personal_light: Optional[str] = None
    lighting_config: Optional[str] = None
    server_time: Optional[str] = None
    server_time_acceleration: Optional[float] = None
    server_night_time_acceleration: Optional[float] = None
    server_time_persistent: Optional[str] = None
    guaranteed_updates: Optional[int] = None
    login_queue_concurrent_players: Optional[int] = None
    login_queue_max_players: Optional[int] = None
    storage_auto_fix: Optional[str] = None
    shard_id: Optional[str] = None
    admin_logs: Optional[str] = None
    network_logs: Optional[str] = None
    log_memory: Optional[str] = None
    memory_limit: Optional[str] = None
    thread_count: Optional[str] = None
    update_settings: Optional[str] = None
    game_mode: Optional[str] = None
    map_size: Optional[int] = None
    port: Optional[int] = None
    query_port: Optional[int] = None
    instance_id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to a dict, omitting None values."""
        return {
            key: value
            for key, value in {
                "hostname": self.hostname,
                "max_players": self.max_players,
                "password": self.password,
                "password_admin": self.password_admin,
                "description": self.description,
                "enable_whitelist": self.enable_whitelist,
                "verify_signatures": self.verify_signatures,
                "force_same_build": self.force_same_build,
                "disable_von": self.disable_von,
                "von_codec_quality": self.von_codec_quality,
                "disable_3rd_person": self.disable_3rd_person,
                "disable_crosshair": self.disable_crosshair,
                "disable_personal_light": self.disable_personal_light,
                "lighting_config": self.lighting_config,
                "server_time": self.server_time,
                "server_time_acceleration": self.server_time_acceleration,
                "server_night_time_acceleration": self.server_night_time_acceleration,
                "server_time_persistent": self.server_time_persistent,
                "guaranteed_updates": self.guaranteed_updates,
                "login_queue_concurrent_players": self.login_queue_concurrent_players,
                "login_queue_max_players": self.login_queue_max_players,
                "storage_auto_fix": self.storage_auto_fix,
                "shard_id": self.shard_id,
                "admin_logs": self.admin_logs,
                "network_logs": self.network_logs,
                "log_memory": self.log_memory,
                "memory_limit": self.memory_limit,
                "thread_count": self.thread_count,
                "update_settings": self.update_settings,
                "game_mode": self.game_mode,
                "map_size": self.map_size,
                "port": self.port,
                "query_port": self.query_port,
                "instance_id": self.instance_id,
            }.items()
            if value is not None
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "InstanceServerConfig":
        if data is None:
            return cls()
        return cls(
            hostname=data.get("hostname"),
            max_players=data.get("max_players"),
            password=data.get("password"),
            password_admin=data.get("password_admin"),
            description=data.get("description"),
            enable_whitelist=data.get("enable_whitelist"),
            verify_signatures=data.get("verify_signatures"),
            force_same_build=data.get("force_same_build"),
            disable_von=data.get("disable_von"),
            von_codec_quality=data.get("von_codec_quality"),
            disable_3rd_person=data.get("disable_3rd_person"),
            disable_crosshair=data.get("disable_crosshair"),
            disable_personal_light=data.get("disable_personal_light"),
            lighting_config=data.get("lighting_config"),
            server_time=data.get("server_time"),
            server_time_acceleration=data.get("server_time_acceleration"),
            server_night_time_acceleration=data.get("server_night_time_acceleration"),
            server_time_persistent=data.get("server_time_persistent"),
            guaranteed_updates=data.get("guaranteed_updates"),
            login_queue_concurrent_players=data.get("login_queue_concurrent_players"),
            login_queue_max_players=data.get("login_queue_max_players"),
            storage_auto_fix=data.get("storage_auto_fix"),
            shard_id=data.get("shard_id"),
            admin_logs=data.get("admin_logs"),
            network_logs=data.get("network_logs"),
            log_memory=data.get("log_memory"),
            memory_limit=data.get("memory_limit"),
            thread_count=data.get("thread_count"),
            update_settings=data.get("update_settings"),
            game_mode=data.get("game_mode"),
            map_size=data.get("map_size"),
            port=data.get("port"),
            query_port=data.get("query_port"),
            instance_id=data.get("instance_id"),
        )

    def apply_overrides(self, base_config: Dict[str, Any]) -> Dict[str, Any]:
        """Return a copy of *base_config* with non-None overrides applied."""
        merged = dict(base_config)
        mapping = {
            "hostname": "name",
            "max_players": "max_players",
            "password": "password",
            "password_admin": "password_admin",
            "description": "description",
            "enable_whitelist": "enable_whitelist",
            "verify_signatures": "verify_signatures",
            "force_same_build": "force_same_build",
            "disable_von": "disable_von",
            "von_codec_quality": "von_codec_quality",
            "disable_3rd_person": "disable_3rd_person",
            "disable_crosshair": "disable_crosshair",
            "disable_personal_light": "disable_personal_light",
            "lighting_config": "lighting_config",
            "server_time": "server_time",
            "server_time_acceleration": "server_time_acceleration",
            "server_night_time_acceleration": "server_night_time_acceleration",
            "server_time_persistent": "server_time_persistent",
            "guaranteed_updates": "guaranteed_updates",
            "login_queue_concurrent_players": "login_queue_concurrent_players",
            "login_queue_max_players": "login_queue_max_players",
            "storage_auto_fix": "storage_auto_fix",
            "shard_id": "shard_id",
            "admin_logs": "admin_logs",
            "network_logs": "network_logs",
            "log_memory": "log_memory",
            "memory_limit": "memory_limit",
            "thread_count": "thread_count",
            "update_settings": "update_settings",
            "game_mode": "game_mode",
            "map_size": "map_size",
            "port": "port",
            "query_port": "query_port",
            "instance_id": "instance_id",
        }
        for our_key, base_key in mapping.items():
            value = getattr(self, our_key)
            if value is not None:
                merged[base_key] = value
        return merged


@dataclass
class SpawnableEntry:
    """A single spawnable selected for an instance."""
    name: str
    category: str
    source: str
    spawn_count: int = DEFAULT_SPAWN_COUNT
    min_count: int = 0
    lifetime: int = 7200
    restock: int = 0
    quantmin: int = 30
    quantmax: int = 80
    usage: str = "Town"
    value: str = "Tier12"
    tier: int = 1
    locations: List[Dict[str, float]] = field(default_factory=list)
    event_min: int = 1
    event_max: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category,
            "source": self.source,
            "spawn_count": self.spawn_count,
            "min_count": self.min_count,
            "lifetime": self.lifetime,
            "restock": self.restock,
            "quantmin": self.quantmin,
            "quantmax": self.quantmax,
            "usage": self.usage,
            "value": self.value,
            "tier": self.tier,
            "locations": self.locations,
            "event_min": self.event_min,
            "event_max": self.event_max,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SpawnableEntry":
        return cls(
            name=data.get("name", ""),
            category=data.get("category", "generic"),
            source=data.get("source", ""),
            spawn_count=data.get("spawn_count", DEFAULT_SPAWN_COUNT),
            min_count=data.get("min_count", 0),
            lifetime=data.get("lifetime", 7200),
            restock=data.get("restock", 0),
            quantmin=data.get("quantmin", 30),
            quantmax=data.get("quantmax", 80),
            usage=data.get("usage", "Town"),
            value=data.get("value", "Tier12"),
            tier=data.get("tier", 1),
            locations=list(data.get("locations", [])),
            event_min=data.get("event_min", 1),
            event_max=data.get("event_max", 1),
        )


@dataclass
class InstanceSpawnLoadout:
    """Persisted spawn loadout state for one instance."""
    enabled: List[SpawnableEntry] = field(default_factory=list)
    random_remix_percentage: int = 25
    random_remix_count: int = DEFAULT_SPAWN_COUNT
    last_updated: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "enabled": [e.to_dict() for e in self.enabled],
            "random_remix_percentage": self.random_remix_percentage,
            "random_remix_count": self.random_remix_count,
            "last_updated": self.last_updated,
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "InstanceSpawnLoadout":
        if data is None:
            return cls()
        return cls(
            enabled=[SpawnableEntry.from_dict(e) for e in data.get("enabled", [])],
            random_remix_percentage=data.get("random_remix_percentage", 25),
            random_remix_count=data.get("random_remix_count", DEFAULT_SPAWN_COUNT),
            last_updated=data.get("last_updated"),
        )


@dataclass
class ModSettingsOverride:
    """A per-instance override of a mod settings file."""
    source_path: Path
    relative_target: str
    content: str
    last_updated: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_path": str(self.source_path),
            "relative_target": self.relative_target,
            "content": self.content,
            "last_updated": self.last_updated,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ModSettingsOverride":
        return cls(
            source_path=Path(data.get("source_path", "")),
            relative_target=data.get("relative_target", ""),
            content=data.get("content", ""),
            last_updated=data.get("last_updated"),
        )


class PerInstanceConfigManager:
    """Read and write per-instance configuration.

    Layout under projects_root/instances/<instance_name>/:
        dcm_config/
            spawn_loadout.json
            mod_settings_overrides.json
    """

    def __init__(self, instance_root: Path):
        self.instance_root = Path(instance_root)
        self.config_dir = self.instance_root / "dcm_config"
        self.spawn_loadout_path = self.config_dir / "spawn_loadout.json"
        self.mod_settings_path = self.config_dir / "mod_settings_overrides.json"
        self.deployment_options_path = self.config_dir / "deployment_options.json"
        self.server_config_path = self.config_dir / "server_config.json"

    def _ensure_dir(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def load_spawn_loadout(self) -> InstanceSpawnLoadout:
        """Load the saved spawn loadout, or an empty one if none exists."""
        if not self.spawn_loadout_path.exists():
            return InstanceSpawnLoadout()
        try:
            data = json.loads(self.spawn_loadout_path.read_text(encoding="utf-8"))
            return InstanceSpawnLoadout.from_dict(data)
        except (json.JSONDecodeError, OSError):
            return InstanceSpawnLoadout()

    def save_spawn_loadout(self, loadout: InstanceSpawnLoadout) -> None:
        """Persist *loadout* to the instance's spawn_loadout.json file."""
        self._ensure_dir()
        loadout.last_updated = datetime.now(timezone.utc).isoformat()
        self.spawn_loadout_path.write_text(
            json.dumps(loadout.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def load_deployment_options(self) -> DeploymentOptions:
        """Load saved deployment options, or conservative defaults."""
        if not self.deployment_options_path.exists():
            return DeploymentOptions()
        try:
            data = json.loads(self.deployment_options_path.read_text(encoding="utf-8"))
            return DeploymentOptions.from_dict(data)
        except (json.JSONDecodeError, OSError):
            return DeploymentOptions()

    def save_deployment_options(self, options: DeploymentOptions) -> None:
        """Persist *options* to the instance's deployment_options.json file."""
        self._ensure_dir()
        self.deployment_options_path.write_text(
            json.dumps(options.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def load_server_config(self) -> InstanceServerConfig:
        """Load per-instance serverDZ.cfg overrides, or an empty config."""
        if not self.server_config_path.exists():
            return InstanceServerConfig()
        try:
            data = json.loads(self.server_config_path.read_text(encoding="utf-8"))
            return InstanceServerConfig.from_dict(data)
        except (json.JSONDecodeError, OSError):
            return InstanceServerConfig()

    def save_server_config(self, config: InstanceServerConfig) -> None:
        """Persist per-instance serverDZ.cfg overrides."""
        self._ensure_dir()
        self.server_config_path.write_text(
            json.dumps(config.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def load_mod_settings_overrides(self) -> Dict[str, ModSettingsOverride]:
        """Load saved mod-settings overrides keyed by source path."""
        if not self.mod_settings_path.exists():
            return {}
        try:
            data = json.loads(self.mod_settings_path.read_text(encoding="utf-8"))
            return {
                key: ModSettingsOverride.from_dict(value)
                for key, value in data.items()
            }
        except (json.JSONDecodeError, OSError):
            return {}

    def save_mod_settings_overrides(
        self, overrides: Dict[str, ModSettingsOverride]
    ) -> None:
        """Persist *overrides* to the instance's mod_settings_overrides.json file."""
        self._ensure_dir()
        now = datetime.now(timezone.utc).isoformat()
        for override in overrides.values():
            override.last_updated = now
        self.mod_settings_path.write_text(
            json.dumps(
                {key: value.to_dict() for key, value in overrides.items()},
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def apply_spawn_loadout(
        self,
        mission_root: Path,
        workshop_dir: Optional[Path] = None,
    ) -> Tuple[bool, List[str]]:
        """Apply the saved spawn loadout to a mission folder.

        Returns (success, messages).
        """
        from dayzconfigmaster.config.mod_integration import ModIntegrationWorkflow

        loadout = self.load_spawn_loadout()
        if not loadout.enabled:
            return True, ["No spawn loadout configured for this instance."]

        workflow = ModIntegrationWorkflow(mission_root, workshop_dir)
        messages: List[str] = []
        ok = True

        for entry in loadout.enabled:
            is_vehicle = entry.category in ("vehicle", "air", "water")
            # Vehicles/air/water are spawned by events.xml and must never be
            # tagged with loot usage/value.  Pass None so the integration
            # workflow uses safe empty defaults for those categories.
            result = workflow.integrate_spawnable_mod(
                entry.name,
                spawn_count=entry.spawn_count,
                category=entry.category,
                usage=None if is_vehicle else entry.usage,
                value=None if is_vehicle else entry.value,
                locations=entry.locations,
                event_min=entry.event_min if is_vehicle else 1,
                event_max=entry.event_max if is_vehicle else 1,
                min_count=0 if is_vehicle else entry.min_count,
                lifetime=3888000 if is_vehicle else entry.lifetime,
                restock=1800 if is_vehicle else entry.restock,
                quantmin=-1 if is_vehicle else entry.quantmin,
                quantmax=-1 if is_vehicle else entry.quantmax,
            )
            if result.ok:
                messages.append(f"Enabled {entry.name} ({entry.category}) x{entry.spawn_count}")
            else:
                ok = False
                messages.append(f"Failed to enable {entry.name}: {result.actions[-1].error if result.actions else 'unknown'}")

        return ok, messages

    def apply_mod_settings_overrides(
        self,
        instance_root: Path,
        mission_root: Optional[Path] = None,
    ) -> Tuple[bool, List[str]]:
        """Copy saved mod-settings overrides into the instance.

        Expansion/VPP/ZomBerry and similar mods read settings from the server
        profile directory.  We write overrides there so each instance gets its
        own configuration.  Mission-scoped overrides (paths starting with
        ``mpmissions/``) are written into the instance's mission folder.
        """
        overrides = self.load_mod_settings_overrides()
        if not overrides:
            return True, ["No mod settings overrides for this instance."]

        messages: List[str] = []
        ok = True

        profile_dir = instance_root / "profiles"
        for key, override in overrides.items():
            rel = override.relative_target
            if rel.lower().startswith("mpmissions/"):
                if mission_root is None:
                    messages.append(
                        f"Skipped mission override {rel}: mission root not available"
                    )
                    continue
                # rel is mpmissions/<mission>/<rest>; mission_root is already
                # the specific mission folder, so drop both leading parts.
                rel_after_mission = Path(*Path(rel).parts[2:])
                target = mission_root / rel_after_mission
            else:
                target = profile_dir / rel

            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(override.content, encoding="utf-8")
                messages.append(f"Applied override: {rel}")
            except OSError as exc:
                ok = False
                messages.append(f"Failed to write {rel}: {exc}")

        return ok, messages

    def export_mod_settings_override(
        self,
        source_path: Path,
        relative_target: str,
        content: str,
    ) -> None:
        """Store an edited mod-settings file as a per-instance override."""
        overrides = self.load_mod_settings_overrides()
        key = str(source_path)
        overrides[key] = ModSettingsOverride(
            source_path=source_path,
            relative_target=relative_target,
            content=content,
        )
        self.save_mod_settings_overrides(overrides)
