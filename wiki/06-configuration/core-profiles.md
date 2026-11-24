# Core Profiles — Save, Load, Import & Export

The **Server Config → Core** tab now supports **Core Profiles**. A Core Profile is a single JSON file that captures:

- The **global defaults** shown in the Core tab (hostname, ports, players, security, voice/view, time/weather, network, logging, etc.).
- Every configured **instance's overrides** (the per-instance values stored in `<instance_root>/dcm_config/server_config.json`).

This lets you set up one instance, save the profile, and later load it to restore the exact same Core configuration — or move the same setup between projects and machines.

## Buttons on the Core Tab

At the top of the Core tab, next to the instance selector, you will find:

| Button | What it does |
|--------|--------------|
| **💾 Save Core Profile** | Saves the current global defaults + all instance overrides to the default profile file (`<projects_root>/dcm_config/core_profile.json`). |
| **📂 Load Core Profile** | Loads the default profile file and applies it to the Core tab and each instance's override storage. |
| **⬆ Export Core Profile** | Same as Save, but lets you choose a custom `.json` file (useful for sharing or backups). |
| **⬇ Import Core Profile** | Same as Load, but lets you choose a custom `.json` file. |
| **Clear Instance Overrides** | Removes the override file for the currently selected instance so it falls back to global defaults. |

## Default Save Location

The default profile is stored under your configured projects root:

```
<projects_root>/dcm_config/core_profile.json
```

The projects root is set during first-run setup (default: `~/Documents/DayZProjects` on Linux/macOS, `C:\Users\<you>\Documents\DayZProjects` on Windows).

## How It Works

1. **Global Defaults** — When you edit a field while "Global Defaults" is selected, you are changing the baseline that every instance inherits.
2. **Instance Overrides** — Select an instance from the dropdown and edit only the fields that need to differ. Those differences are saved automatically to the instance's `dcm_config/server_config.json`.
3. **Save / Export** — Captures both the global defaults and every instance's override file into one JSON snapshot.
4. **Load / Import** — Restores the global defaults and writes each instance's overrides back to its `dcm_config/server_config.json`. If the profile contains more instances than are currently configured, the Instance Count is increased automatically.

## Profile File Format

```json
{
  "version": 1,
  "global": {
    "Server Name": "My DayZ Server",
    "Server Port": "2302",
    "Max Players": "60",
    "...": "..."
  },
  "instances": {
    "1": {
      "hostname": "Instance One",
      "max_players": 40
    },
    "2": {
      "password": "secret"
    }
  }
}
```

- `global` stores the exact values shown in the Core tab fields.
- `instances` stores only the **overrides** for each instance ID, using the same keys as `server_config.json`. If an instance has no overrides, its entry is empty (`{}`) or omitted.

## Typical Workflow

1. Open DayzConfigMaster and configure your global defaults on the Core tab.
2. Add instances on the **Multi-Instance** tab.
3. Select each instance in the Core tab dropdown and change only what needs to differ (e.g., password, max players, hostname).
4. Click **Save Core Profile**.
5. Later, or on another machine, click **Load Core Profile** to restore everything.
6. Start the instance(s) from the **Server Control** tab.

## Notes

- Blank optional fields (Description, Shard ID, Admin Logs, Network Logs, etc.) are preserved as blank if they are blank in the profile.
- Loading a profile does **not** change Multi-Instance settings such as map selection, mod paths, or mission paths — only Core serverDZ.cfg values and their per-instance overrides.
- Import/Export uses standard file dialogs, so you can share profiles between team members or keep dated backups.
