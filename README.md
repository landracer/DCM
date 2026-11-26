# DayZConfigMaster (DCM)

**The all-in-one GUI + CLI for DayZ dedicated servers.** Configure, deploy,
run and *keep alive* multiple server instances — mods, keys, missions,
Central Economy XML, backups, RCon, scheduling — and survive DayZ updates
without mystery-crashed servers.

> **Zero-fuss launch — clone and run:**
>
> | OS | Command |
> |----|---------|
> | **Linux / macOS** | `git clone git@github.com:landracer/DCM.git && cd DCM && ./start.sh` |
> | **Windows** | `git clone git@github.com:landracer/DCM.git`, then run **`start.bat`** (double-click works too) |
>
> The launcher creates its own private Python environment and installs
> everything on first run (~1 minute, one time). Python 3.10+ required
> (tkinter is included in the standard installer).

## Why DCM?

- **Multi-instance control** — run server1..N from one window, each with its
  own mods, mission, ports, and per-instance deployment options.
- **Version currency** — Steam auto-updates your DayZ server; DCM detects the
  drift, shows it on a banner, and heals every instance with one
  **Refresh from base server** click. No more “my server died after the
  DayZ update and there were no logs”.
- **Launch diagnostics** — every start attempt is recorded
  (`logs/dcm_launch_<instance>_<ts>.log`) with a classified cause: port in
  use, version mismatch, BattlEye init, missing keys, wrong mission…
- **Safety first** — every destructive operation is confirmation-gated and
  path-guarded; player data is backed up before anything changes
  ([DEPLOYMENT_SAFETY.md](DEPLOYMENT_SAFETY.md)).
- **Workshop integration** — browse, download and update mods with SteamCMD,
  auto-deploy `.bikey` files, detect mod/map version mismatches.
- **25+ CLI commands** (`dzl`) for headless boxes and cron jobs.

Built in Python (Tkinter GUI — no Electron, no web server) and works on
**Windows, Linux and macOS**. Ported from dayz-labs (.NET/WPF) with feature
parity and enhancements:

- **25+ CLI commands** matching dayz-labs functionality
- **Robust Workshop API** with Steam Web API integration
- **Cross-platform process management** (Windows, Linux, macOS)

## Features

### Configuration Management
- **Complete DayZ Configuration Support**:
  - Economy Core (economycore.xml)
  - Limits Definitions (limitsdefinitions.xml) with Categories/Usages/Values
  - Random Presets (cfgrandompresets.xml)
  - Spawnable Types (cfgspawnabletypes.xml)
  - Trader Configuration (traderconfig.txt)
  - Main Server Configuration (serverDZ.cfg)
  - Gameplay Settings (cfggameplay.json)
  - Environmental Settings (cfgenvironment.xml)

- **Multi-Instance Server Management**:
  - Run multiple server instances on same hardware
  - Configure different maps per instance (chernarusplus, enoch, namalsk, etc.)
  - Automatic port allocation for each instance
  - Isolated storage/database paths per instance

- **House-Cleaning & Scheduling**:
  - Memory leak management guidance
  - Restart scheduling with staggered instances
  - Memory monitoring with logMemory = 1
  - Linux start.sh generation for multi-instance setups

### Modding & Workshop Integration
- **Mod Configuration**:
  - Mod configuration wizard
  - Steam Workshop integration support
  - Popular mod list with requirements
  - Signature verification settings

- **Workshop Cleanup** (`Cleanup Unsubscribed` button):
  - Removes stale workshop folders for mods you no longer use
  - Uses a two-pass detection strategy: first checks Steam's `.acf` subscription file, then falls back to comparing against your GUI's active mod list (handles the case where Steam hasn't synced the ACF file yet)
  - Active/selected mods are always protected from deletion
  - See the [Server Config — Mods Tab](wiki/06-configuration/server-config-mods.md#cleanup-unsubscribed---how-it-works) wiki page for full details and best practices.

- **Workshop API (NEW)**:
  - `SteamWorkshopAPI` - Robust Steam Web API client
  - `WorkshopManager` - Unified download interface using SteamCMD and browser fallback

### Advanced DayZ Features
- **Full Category Support**: weapons, tools, clothes, containers, food, vehiclesparts, explosives
- **Complete Usage Definitions**: Military, Police, Hunting, Town, Village, Farm, Industrial, Medic
- **Tier-based Value System**: Tier1 to Tier4 with proper zone mappings
- **Advanced Trader Configuration** with custom categories
- **Server Performance and Gameplay Settings**
- **Environmental Control Parameters**

### User-Friendly Interface
- Tabbed interface for easy navigation
- Comprehensive treeview displays for structured data
- Text editors for complex configurations
- Form-based input for server settings
- Advanced settings tabs with categorized controls
- Input validation and user guidance

## Server Control (Unified)

The **Server Control** tab is the central hub for all DayZ server management. It is organized into inner tabs:

| Inner Tab | Description |
|-----------|-------------|
| **General Settings** | Single Server and Multi-Instance start/stop/restart controls |
| **Mod Selection** | Per-instance mod path configuration |
| **Ban List & Players** | RCon-based player management and bans |
| **Logs & Diagnostics** | Real-time log viewer and automated issue detection |

**Key Features:**
- 🌐 Automatic map discovery from stock and workshop directories
- 🔍 Real-time log viewer with multiple log types (script, rpt, adm, client)
- 🔍 Diagnostics analysis for common server issues
- 🚀 Start/stop/restart controls for single or multiple instances
- 🗂️ Maps and mods are automatically separated in the Server Config tab

## Command Line Interface

DayZConfigMaster includes a powerful CLI with 25+ subcommands:

```bash
# Server management
dzl server start --instance myserver
dzl server stop --instance myserver
dzl server status --instance myserver
dzl server logs --tail --lines 100

# Build system
dzl build prebuild -m my_mod
dzl build build -m my_mod --clean
dzl build sign -m my_mod

# Workshop management (NEW)
dzl workshop download --id 123456789
dzl workshop search "mod name"
dzl workshop auth

# Instance management
dzl instance create --name production --port 2304
dzl instance list
dzl instance enable --name staging

# Version currency (keeps instances in step with Steam base-server updates)
dzl update check-server            # Steam build probe for app 221100
dzl update update-server           # run steamcmd app_update (asks to confirm)
dzl instance drift -i 1            # compare instance runtime vs base install
dzl instance refresh -i 1          # re-link/re-copy runtime files from base
dzl update check-cfg-fields        # warn about new stock serverDZ.cfg fields

# Configuration
dzl config get --key max_players
dzl config set --key max_players --value 100
```

### Full CLI Command List

| Category | Commands |
|----------|----------|
| **Server** | start, stop, restart, status, logs (5 commands) |
| **Build** | prebuild, build, sign, cache (4 commands) |
| **Config** | get, set, list, validate (4 commands) |
| **Workshop** | download, update, search, auth (4 commands) |
| **Instance** | create, delete, enable, disable, list (5 commands) |
| **Preset** | save, load, list, delete (4 commands) |

## Requirements

- **Python 3.10+** (CI-tested on 3.10 / 3.12 / 3.13)
- Tkinter (included with the standard python.org installer; on Debian/Ubuntu: `sudo apt install python3-tk`)
- `requests` (workshop API), `GitPython` (git integration), `Pillow` (icons) — installed automatically by the launchers / `pip install -e .`

### Installation

Just use the launcher — it creates a private venv and installs everything:

```bash
./start.sh        # Linux/macOS
start.bat         # Windows
```

(Manual: `pip install -e .[dev]` — dependencies are declared in `pyproject.toml`.)

## Installation & Launch (per OS)

The launcher scripts (`start.sh` / `start.bat`) handle **everything**: they
create a private `.venv`, install the package, and launch. Nothing else to
install, nothing to remember.

### Linux

```bash
sudo apt install python3 python3-venv python3-tk   # Debian/Ubuntu (Fedora: python3-tkinter)
git clone git@github.com:landracer/DCM.git
cd DCM
./start.sh                      # first run installs, then opens the GUI
./start.sh cli instance list    # CLI (same commands as dzl)
./start.sh test                 # run the test suite
```

### macOS

```bash
brew install python             # add python-tk if your brew python lacks Tk
git clone git@github.com:landracer/DCM.git
cd DCM
./start.sh
```

> Note: DayZ dedicated servers ship for Windows/Linux only. On macOS, DCM is
> great for building/validating configs, but the server itself should run on
> Linux/Windows.

### Windows

```powershell
git clone git@github.com:landracer/DCM.git
cd DCM
start.bat                       # or just double-click start.bat
start.bat cli instance list
```

If Python 3.10+ is missing, the launcher tells you exactly what to install
(https://www.python.org/downloads/ — the default install already includes
tkinter).

### Manual install (power users, any OS)

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
python main.py                   # GUI
python -m dayzconfigmaster ...   # CLI (also available as `dzl ...`)
```

### Running CLI Without GUI

```bash
# Check for updates
dzl update check

# Workshop download with verbose output
dzl workshop download --id 123456789 --visible

# System info in JSON format
dzl utils info --json
```

## Project Structure

```
DayzConfigMaster/
├── dayzconfigmaster/        # Core package
│   ├── backups/             # Storage, players.db, and map-state backup tools
│   ├── banlist/             # Player ban / VPPAdminTools integration
│   ├── build/               # PBO build cache, preflight rules, build service
│   ├── cli/                 # Command-line interface (dzl command)
│   ├── config/              # Configuration parsing, validation, generation
│   ├── discord/             # Discord bot integration (experimental, not wired into the GUI)
│   ├── economy/             # Central Economy XML parsers (types, events, globals, ...)
│   ├── git/                 # Git repository helpers
│   ├── gui/                 # Tkinter GUI components, tabs, and app shell
│   ├── hooks/               # Server lifecycle hooks
│   ├── integration/         # Server manager integration
│   ├── logs/                # Log tailing and diagnostics
│   ├── mcp/                 # Model Context Protocol server (experimental, standalone)
│   ├── metrics/             # Runtime metrics collection
│   ├── mods/                # Mod discovery, PBO building, integration
│   ├── rcon/                # RCon client
│   ├── scheduler/           # Restart / event scheduling
│   ├── server/              # Process control, deployment, instance preflight
│   ├── setup/               # Setup wizard
│   ├── tools/               # Misc helper tools
│   ├── update/              # Update manager
│   ├── utils/               # Utility functions
│   └── workshop/            # Steam Workshop / SteamCMD integration
├── main.py                  # GUI application entry point
├── start.sh                 # One-click launcher (Linux/macOS): venv + install + run
├── start.bat                # One-click launcher (Windows)
├── tests/                   # pytest test suite
├── wiki/                    # User-facing documentation
├── CHANGELOG.md             # Recent changes
├── DEPLOYMENT_SAFETY.md     # Safety policy + version-currency runbook
├── requirements.txt         # Python dependencies (the launchers use pyproject)
└── README.md                # This file
```

## Recently Added Subsystems

- **Version Currency banner** — base version/update availability + per-instance drift/quick-skip status on Server Control; see [wiki/06-configuration/version-currency.md](wiki/06-configuration/version-currency.md).
- **Launch diagnostics** — per-attempt launch logs with classified failure causes.
- **Base-drift refresh** — `dzl instance drift/refresh`, GUI "Refresh from base server".
- **Cfg-field drift** — flags new stock `serverDZ.cfg` fields the generator doesn't manage (`dzl update check-cfg-fields`).
- **One-click launchers** — `start.sh` / `start.bat` self-install everything.
- **Instance Preflight** — filesystem and database health checks before server start.
- **Deployment Manifest** — skip redundant deploy work when nothing has changed.
- **Per-Instance Config & Backups** — instance-specific overrides plus storage/players.db backup and restore.
- **Mod Presets** — save, load, and apply named ordered mod lists per instance.
- **Aircraft/Helicopter Lifetime** — automatically raise low `types.xml` lifetimes so admin-placed aircraft do not despawn.
- **Core Profiles** — save, load, import, and export the complete Server Config > Core page state, including global defaults and per-instance overrides. See [wiki/06-configuration/core-profiles.md](wiki/06-configuration/core-profiles.md).

See [CHANGELOG.md](CHANGELOG.md) for the full list.

## Testing

Run the test suite with pytest (CI runs this on Python 3.10/3.12/3.13):

```bash
./start.sh test                     # that's it (Linux/macOS)

# or manually:
pip install -e .[dev]
python3 -m pytest tests/ -q                 # ~350 tests, no network/display needed
python3 -m pytest --cov=dayzconfigmaster    # coverage floor enforced (pyproject.toml)
ruff check dayzconfigmaster tests           # lint gate
```

The suite covers configuration parsing, economy XML editing, the deployment
pipeline (headless orchestrator), mod integration, backup/restore safety
guards (path traversal, retention), base-update drift detection and refresh,
version-currency snapshots, launch diagnostics, the CLI (subprocess tests),
steamcmd discovery/command construction, preflight checks, mod presets, and
aircraft lifetime normalization.

## Troubleshooting

### Instance won't start (or behaves oddly) after a DayZ update
Check the version fingerprint first — Steam may have auto-updated the base
install while your instances kept stale runtime files. The **Server Control →
Version Currency** banner shows the base version, update availability, and
per-instance drift; or run `dzl instance drift -i N`. Fix with **Refresh from
base server** (GUI) or `dzl instance refresh -i N`. Launch attempts are
recorded in `logs/dcm_launch_<instance>_<timestamp>.log` inside the instance
with a classified cause (port in use, mission not found, BattlEye init,
version mismatch, …) when the server dies early.

### Server fails to start with "attempt to write a readonly database"
Run **Start Server** after the latest deploy. The preflight engine checks `players.db` writability and filesystem attributes, and offers to repair permissions before the server boots.

### Aircraft or helicopters despawn after logout/login
Use **House Cleaning & Scheduling → Mission XML Maintenance → Fix Aircraft Lifetimes**. This sets `types.xml` `<lifetime>` to 45 days for aircraft/helicopter classes whose lifetime is lower.

### "Text file busy" when replacing the DayZServer binary
The deploy code now reuses the existing instance binary when the running server process blocks replacement.

### GUI freezes during vehicle lookup
Workshop class-name scans are cached with an 8-second timeout to prevent the UI from locking up.

## License

This software is governed by the SOVEREIGN INDIVIDUAL LICENSE (see [LICENSE](LICENSE) for details).
└── requirements.txt    # Python dependencies
```

### New Modules (Ported from dayz-labs)

| Module | Description |
|--------|-------------|
| `server/process_controller.py` | Cross-platform process management for server/client |
| `server/instance_manager.py` | Multi-instance configuration with JSON storage |
| `server/pid_tracker.py` | State file based PID tracking across sessions |
| `workshop/api.py` | Robust Steam Web API + SteamCMD downloads (NEW) |
| `build/cache.py` | Content-hash based build caching for skips |
| `mcp/server.py` | JSON-RPC server with named pipes/Unix sockets (experimental; not launched by the GUI) |

## How to Use

1. Launch the app: `./start.sh` (Linux/macOS) or `start.bat` (Windows)
2. Navigate through the tabs to access different configuration sections:
   - **Workspace**: Overview and quick links to documentation
   - **In-Game Settings**: Economy Core, Limits Definitions, Random Presets, Spawnable Types
   - **Trader Config**: Trader configurations
  - **Server Config**: Main server configuration (serverDZ.cfg), map/mod selection, workshop integration, and per-mod Mod Settings editor
   - **Advanced Settings**: Gameplay and environment settings
   - **Server Control**: Single/multi-instance server management, mod selection, bans, logs
   - **House Cleaning & Scheduling**: Memory management and restart scheduling
   - **Mod Builder**: PBO packing and mod creation tools
   - **Workshop**: Search and download Steam Workshop items

3. Edit settings using the provided controls
4. Use the **Tools** menu for validation and .cfg generation
5. Save your configurations using the **File** menu

## Workshop Integration (NEW)

### Steam Web API Integration

The new workshop module includes:

- **SteamWorkshopAPI**: Uses public endpoints for item details and search
- **SteamCMD integration**: Anonymous workshop downloads
- **WorkshopManager**: Unified interface with browser fallback for manual subscription

```python
from dayzconfigmaster.workshop.api import WorkshopManager, SteamWorkshopAPI

# Initialize manager
manager = WorkshopManager("/path/to/projects")

# Search for items
success, results = manager.search("CUP Units")
for item in results:
    print(f"{item.id}: {item.title}")

# Download an item
success, message = manager.download_item(123456789)
```

## Contributing

This project is designed to be easily extensible for developers. The codebase follows a modular structure that makes it simple to add new features or configuration sections.

### Adding New Configuration Sections

To add support for additional DayZ configuration files:
1. Create a new tab method in `main.py`
2. Add the necessary UI elements and data handling
3. Implement any required validation logic
4. Test thoroughly with existing configurations

## API Reference

### Core Classes

| Class | Description |
|-------|-------------|
| `DzlConfig` | Configuration manager with global + instance precedence |
| `ProcessController` | Cross-platform process start/stop/restart |
| `InstanceManager` | Multi-server instance configuration and management |
| `BuildCache` | Content-hash based build caching |
| `GitManager` | Git operations via GitPython |

### Workshop API Classes

| Class | Description |
|-------|-------------|
| `SteamWorkshopAPI` | Steam Web API client with GetPublishedFileDetails endpoint |
| `WorkshopManager` | Unified workshop interface with SteamCMD and browser fallback |

## License

This project is licensed under the SOVEREIGN INDIVIDUAL LICENSE Version 1.0 - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

This tool is based on extensive documentation from DZconfig.com and other DayZ server references, providing comprehensive support for all major DayZ server configuration options.

### Ported from dayz-labs
This Python port maintains full feature parity with the original .NET application while adding:
- Cross-platform compatibility (Windows, Linux, macOS)
- Enhanced workshop API integration
- Improved build caching with content hashing