---
name: dayz-mod-debug
description: "Use when diagnosing DayZ server mod conflicts, missing world loot, broken weapon spawns, Central Economy (CE) issues, stale storage_1/data cache, or interpreting a DayZ RPT log. Automates detection of base-class overrides, ignored weapon types, and stale CE cache restores."
---

# DayZ Mod Debug Skill

## When to Use

Invoke this skill whenever the user reports:

- No weapons, gear, or vehicles spawning in the world
- AI/loadouts have items but world loot does not
- Suspected mod conflict after adding/updating mods
- Need to interpret a DayZ `.RPT` log
- Stale `storage_1/data/*.bin` cache concerns
- Wrong mission folder being edited by mod integration

## Diagnostic Process

1. **Identify the active mission folder.**
   - Read `serverDZ_*.cfg` for `template="..."`.
   - Verify `mpmissions/<template>/db/types.xml` exists and is the file being
     modified.
   - If multiple `dayzOffline.*` folders exist, do not guess — use the config
     template or an explicit target name.

2. **Validate the merged economy XML.**
   - Confirm `types.xml` parses and has thousands of entries.
   - Check for duplicate `type/@name` values.
   - Ensure `cfgeconomycore.xml` references the correct `db/types.xml` and
     `db/events.xml` if the mission uses `<ce>` sections.

3. **Inspect the newest RPT log.**
   - Find the newest `DayZServer_instance_*.RPT` in the instance `profiles/`
     directory.
   - Run `tools/mod_debug_analyzer.py` on it.
   - If the analyzer is unavailable, manually grep for:
     - `[CE][TypeSetup]` and `[CE][RegisterConfig]` counts
     - `Restoring file` (stale cache)
     - `Updating base class` + `Pistol_Base|Rifle_Base|Weapon_Base`
     - `will be ignored` + weapon names

4. **Interpret and act.**
   - **Base-class override from a mod:** remove or patch that mod. Vehicle mods
     are frequent offenders.
   - **Stale cache restore:** stop server, backup/delete `storage_1/data/*`,
     restart.
   - **XML syntax errors:** repair the offending mod fragment using the XML
     repair helpers.
   - **Many ignored vehicle parts:** the mod's `types.xml` entries are missing;
     verify mod XML integration ran and the fragment was not rejected.

## Key Commands

```bash
# Run the analyzer (preferred)
python3 tools/mod_debug_analyzer.py <path-to.RPT>

# Manual fallback searches
grep -E "TypeSetup|RegisterConfig|Hive\] :: Init" <RPT>
grep "Restoring file" <RPT>
grep "Updating base class" <RPT> | grep -iE "Pistol_Base|Rifle_Base|Weapon_Base"
grep -c "will be ignored" <RPT>
grep "will be ignored" <RPT> | grep -iE "ak|m4|mosin|sks|mp5|izh|ump|mkii"
```

## Key Files

- [wiki/06-configuration/mod-debug-diagnosis.md](../../../wiki/06-configuration/mod-debug-diagnosis.md)
- [tools/mod_debug_analyzer.py](../../../tools/mod_debug_analyzer.py)
- [dayzconfigmaster/mods/integration.py](../../../dayzconfigmaster/mods/integration.py)
- [dayzconfigmaster/economy/ce_storage.py](../../../dayzconfigmaster/economy/ce_storage.py)

## Addon Maps: Spawns Clustered Under the Map / No Loot

For custom maps (e.g. Deer Isle, Alteria, Namalsk, Sakhal) the mission folder
must contain map-specific geometry files. A common mistake is copying the
stock `dayzOffline.chernarusplus` mission folder and renaming it without
replacing the map files.

DayzConfigMaster now treats anything outside the three stock maps
(Chernarus+, Enoch, Sakhal) as a custom map and can enforce a "blank mission
source" lock: the instance editor's **Mission Path** must point to the
author's blank/reference mission folder, and the **Merge blank mission files**
option can overlay the correct map geometry while preserving your economy and
mod-integration edits.

Detect this by comparing `mapgrouppos.xml` coordinate ranges and file sizes:

```bash
# Coordinate range sanity check
python3 - <<'PY'
import xml.etree.ElementTree as ET
from pathlib import Path
p = Path("mpmissions/dayzOffline.deerisle/mapgrouppos.xml")
root = ET.parse(p).getroot()
xs, zs = [], []
for g in root.iter("group"):
    x, y, z = map(float, g.attrib["pos"].split())
    xs.append(x); zs.append(z)
print(f"groups={len(xs)}, x={min(xs):.0f}-{max(xs):.0f}, z={min(zs):.0f}-{max(zs):.0f}")
PY
```

If two different maps have identical `mapgrouppos.xml` byte sizes and
coordinate ranges, the folders were copied from the same base map and will
spawn loot under the terrain or at `0,0,0`.

Files that must be map-specific:

- `areaflags.map`
- `mapgrouppos.xml`
- `mapgroupproto.xml`
- `mapgroupcluster*.xml`
- `mapclusterproto.xml`
- `cfgplayerspawnpoints.xml`
- `cfgenvironment.xml`
- `cfgeffectarea.json` / `cfgundergroundtriggers.json`

Action:

1. Obtain the blank/reference mission folder for the map
   (e.g. `empty.alteria`, `empty.deerisle`, `dayzOffline.banov`).
2. Set the instance **Mission Path** in DayzConfigMaster to that folder.
3. Enable **Merge blank mission files into active mission** in Deployment
   Options to overlay map geometry while keeping your `db/types.xml`,
   `cfgspawnabletypes.xml`, `init.c`, etc.
4. Enable **Require blank mission source for custom maps** to block startup
   if the source is missing or invalid.
5. Clear `storage_1/data/*.bin`.
6. Re-run mod integration with an explicit `target_name`.
7. Verify with the RPT analyzer.

## Common False Trails to Avoid

- The startup message "542 classes loaded" refers to script classes, not CE
  setup classes. Look for `[CE][TypeSetup]` instead.
- A valid `types.xml` does not guarantee loot spawns; the CE cache, a broken
  base class, or wrong map geometry files can still suppress everything.
- Never test mod changes without clearing `storage_1/data/*` between runs.

## Example Verdicts

| Analyzer Output | Meaning |
|---|---|
| Weapon base-class overrides detected | Remove the mod shown in the override line. |
| Weapon types ignored | Usually caused by a base-class override. |
| Stale cache restores detected | Clear `storage_1/data/` and restart. |
| Some types ignored, weapons OK | Vehicle mod parts missing from `types.xml`; usually harmless to loot. |
