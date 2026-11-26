# DayZConfigMaster — Path to A-Grade: Remediation Plan

> Created 2026-11-24 after full repo audit (grade C+). This file is the single
> source of truth for remediation. Work phases **in order**. Do not mark an
> item `[x]` until its verification steps pass. Update the **Status log** at
> the bottom with date + what was done + test results.

---

## Grading rubric (what "A" means here)

| Dimension | Now | A-grade bar |
|---|---|---|
| Survival of DayZ/Steam updates | F | Version-aware deployment: app detects base-install changes, refreshes instances safely, refuses to launch with a stale runtime, and self-diagnoses launch failures with RPT evidence |
| Safety of destructive ops | C | Every delete/overwrite goes through one path-guarded helper; no backup/restore path traversal; approval + backup policy everywhere (not just the new GUI path) |
| Architecture | D+ | No file > ~1,500 lines; one integration engine; one backup manager; no triple-import fallbacks; no orphaned subsystems |
| Testing | C− | CI green on every push; coverage measured; destructive + deploy paths covered; e2e "instance starts" test |
| Release engineering | D | CI, lint, type-check baseline; no machine-specific paths; clean git tree habits |

---
## PHASE 0 — Version-currency & launch failure (the tasked issue) — P0

### 0.1 Forensic findings (verified 2026-11-24)

Base install (virgin control), `/home/sysadmin/.steam/steam/steamapps/common/DayZServer`:
- **Version 1.30** (exe 2026-11-12), stock maps now: `chernarusplus`, `enoch`, **`nasdara` (NEW)**, `sakhal`.
- The virgin control server currently **occupies ports 2302/27016** (running since Nov 23) — instances 1+ cannot bind those ports while it runs.

Instances (`~/Documents/DayZProjects/instances/server1..4`):
- Last successful DCM launch: **2026-08-15**. **Zero RPT files since then** → failures happen before the server writes anything, or logs land elsewhere.
- Instance layout is a **hybrid of Aug 15 symlinks + stale local copies**:
  - `DayZServer` is a **symlink** to the (now v1.30) base binary, but the app launches `DayZServer_instance_1` — a **v1.27 binary copy from Aug 12** (35,684,088 B vs base 32,206,792 B).
  - `Steam/` (runtime state dir) is a **symlink to the base install** → shared across all 4 instances + virgin server.
  - `CrashReporter` deliberately never linked. `nasdara` never linked (didn't exist in Aug).
- `dcm_deployed_manifest.json` says "deployed 2026-08-15, nothing changed" → **quick-skip logic suppresses re-linking forever** unless inputs change. Steam auto-updates the base install invisibly → **silent drift, no detection, no refresh path. This is the root architectural gap.**
- `mod_integration.json` active mods reference `@1646187754`, `@3419019141`, `@3737385977` **not present** in the instance's workshop-path mod list → stale integration state.
- `server1/keys/` missing `PwwN_GLOBAL.bikey` present in subscribed workshop mods (verifySignatures=2 will reject that mod).
- No `-BEpath=battleye` in DCM launch args (virgin start.sh has it).
- SteamCMD discovery broken: repo `steamcmd` symlink → `/home/sysadmin/steamcmd` is an **empty dir**; `workshop/api.py:239` checks the repo path only.

**Conclusion:** no single-line cause is provable from logs alone (none exist), but the instance runtime is a stale-diverged shadow of the v1.30 base, with quick-skip preventing healing, plus a port conflict with the running virgin server. Phase 0 fixes diagnosis first, then the structural drift problem.

### 0.2 Items

- [x] **0.2.1 Launch-failure telemetry** — wrap instance start in DCM: capture stdout/stderr + exit code + `profiles/` RPT creation into `logs/dcm_launch_<instance>_<ts>.log`; classify known signatures (Text file busy, port in use, signature fail, missing dta/addons, Steam init fail). *(No more failing with zero evidence.)*
- [x] **0.2.2 Version fingerprint in deployment manifest** — store base-install fingerprint (DayZServer size+mtime, `dta/*.pbo` hash list, exe version line if parseable) in `dcm_deployed_manifest.json`. `compute_quick_skip_status()` must **never** quick-skip when the fingerprint changed; preflight warns "instance runtime is from v1.27, base is v1.30 — refresh".
- [x] **0.2.3 Base-drift refresh action** *(GUI + preflight dialog done; `dzl instance refresh` CLI deferred to Phase 2 CLI work)* — per-instance + "all instances" *Refresh from base server*: re-run `_link_base_server_files` unconditionally, replace stale local copies (old instance binaries, `Steam/` state symlinks), re-copy keys, update manifest. GUI button + CLI (`dzl instance refresh <id>|--all`). Respects the Deployment Options approval model.
- [x] **0.2.4 Fix known drift defects found in forensics**:
  - [x] Do not symlink instance `Steam/` runtime-state dir (exclude like CrashReporter); it must be per-instance.
  - [x] Remove/quarantine stale non-symlink runtime copies (old `DayZServer_instance_*`) when base fingerprint changed.
  - [x] Add `nasdara` to `STOCK_WORLD_NAMES` (`config/mission_registry.py:32`) + audit all other hardcoded stock-map lists (`map_parser.py`, preflight, wiki).
  - [x] Add `-BEpath=battleye` to launch args (parity with working virgin start.sh).
  - [x] Key-sync check at preflight: every mod key must exist in instance `keys/` when `verifySignatures=2` (currently silent — found `PwwN_GLOBAL.bikey` missing).
  - [x] Auto-refresh stale `mod_integration.json` active-mod list against actual deployed mods; warn on orphans (`@1646187754` etc.).
- [x] **0.2.5 Port-conflict detection at preflight** — probe game/query/steam ports before launch; if occupied (e.g. virgin control server on 2302), report exactly which PID holds it instead of failing silently.
- [x] **0.2.6 SteamCMD discovery** — replace `workshop/api.py:239` hardcoded repo path with: config value → PATH lookup → known locations; validate the found `steamcmd.sh` is executable.
- [ ] **0.2.7 Live verification with user present** *(2026-11-24: automated live boot PASSED — see status log; interactive GUI confirmation pending user)* — stop virgin control (or use spare ports), run DCM "Start in Terminal" on server1, capture the new launch log + RPT, confirm boot to "Mission loaded", then server2/3/4. Record result in Status log.
- [x] **0.2.8 Version-currency dashboard (small)** — *Implemented 2026-11-25 as the Server Control 'Version Currency' banner:* base version + stock maps, Steam update availability, cfg-field-drift warning, per-instance drift/missing-keys/quick-skip lines via headless `compute_instance_currency()`. Live-verified: v1.30 base + all 4 instances up-to-date.

---
## PHASE 1 — Safety hardening (audit §1) — P1

- [x] **1.1** Fix `restore_backup` in `backups/manager.py:172-181` and `scheduler/cron_scheduler.py:600-617`: require backup path to be an existing **directory contained in `backup_dir`** (copy guard pattern from `backups/instance_storage.py:150-154`) **before** `shutil.rmtree(dayz_server)`.
- [x] **1.2** One guarded destructive helper (`utils/safe_fs.py`): `safe_rmtree(path, must_be_under=...)`, `safe_restore(src, dst, backup_root=...)`; convert all 18 `shutil.rmtree` call sites; regression tests incl. traversal (`../../`) and file-as-backup cases.
- [x] **1.3** Retention purge: use backup **name timestamp**, not mtime (`cron_scheduler.py:549-563`, `manager.py` twin).
- [x] **1.4** Remove `/home/sysadmin` hardcoded paths: `gui/app.py:10927` (+ its `os.system` — use `subprocess.run(["xdg-open", ...])`), `workshop/api.py:239`; read from preferences.
- [x] **1.5** RCON: never default to `"rcon"` (`rcon/client.py:47`, `banlist/manager.py:303`); explicit error "RConPassword not set" instead.
- [x] **1.6** MCP server: marked experimental + Unix socket 0600 + startup warning *(fate still decided in 3.6)* + Unix socket `0600` perms + loud startup warning; **or** delete (decide in 3.6).
- [x] **1.7** Commit the uncommitted ~1,900-line working set (incl. `mission_registry.py` + 2 new test files) as a coherent commit before any refactor touches `app.py`.

---

## PHASE 2 — Engineering baseline (audit §4) — P1 (enables everything else)

- [x] **2.1** GitHub Actions CI: `pip install -e .[dev]` → `pytest` → `ruff check` → compileall; on push + PR.
- [x] **2.2** Dev extras in pyproject: `pytest`, `ruff`, `coverage`; `[tool.ruff]` with lenient starter rules (E,F,W; ignore long lines initially) so CI can go green day one, tightened later.
- [x] **2.3** Coverage tracking *(floor 28%, measured 29.61%)*: `pytest --cov=dayzconfigmaster --cov-report=term-missing`; record baseline % and fail only if it drops below the floor (ratchet upward).
- [x] **2.4** Git hygiene: `git rm --cached dayzconfigmaster.egg-info/*`; move `TINKER-DEBUG.MD.txt`, `aduit.md` to `references/` (already gitignored); decide fate of `wiki/extracted_code_output.txt` (28k lines) — likely `references/`.
- [x] **2.5** Correct `requires-python` *(now >=3.10, CI matrix 3.10/3.12/3.13)*: either test on 3.8 in CI or raise honestly to `>=3.10` (dev box is 3.13). Recommend `>=3.10`.
- [x] **2.6** `AGENTS.md` at repo root: architecture map, safety policy (from DEPLOYMENT_SAFETY.md), test commands, "never do X" list — so any agent/future-you follows the rules.

---



## PHASE 3 — Architecture decompression (audit §2) — P2

> Golden rule: **extract with tests, behavior unchanged, one extraction per commit.** GUI keeps thin handlers only.

- [x] **3.1** Extracted `_prepare_instance_files` (423 lines) → `server/deployment_pipeline.run_deployment_pipeline` orchestrator (steps injected via `DeploymentSteps`, `log`/`confirm` callbacks; no tkinter import). GUI keeps a 58-line adapter preserving the 4-tuple contract. 9 direct pipeline tests + real-adapter smoke verified end-to-end.
- [ ] **3.2** Extract launch orchestration (`_start_server_impl`, `_start_multi_instance_servers_impl`, orphan-kill, env isolation, instance-binary naming) → `server/launch_service.py`; test with fake exe.
- [ ] **3.3** Split `app.py` tab builders into `gui/dayztabs/*` (pattern already exists — extend it). Target: `app.py` < 1,500 lines (window setup, tab host, shared helpers only).
- [ ] **3.4** Merge mod-integration engines: single `mods/integration/` package; `config/mod_integration.py` classification/heuristics become `mods/integration/classify.py`; keep public import shims for one release, then remove.
- [ ] **3.5** Merge backup stacks: `backups/manager.py` + `cron_scheduler.BackupManager` + `backups/storage_backup.py` + `backups/instance_storage.py` → one `backups/` package, one restore implementation (Phase 1 guards), one retention implementation (name-based).
- [ ] **3.6** Orphan subsystems — decide & execute each: `integration/manager.py`, `discord/`, `metrics/`, `hooks/`, `mcp/`, `gui/system_tray*.py`, `economy/ce_num.py`, `banlist/manager.py`. Options: wire into GUI/CLI, move to `labs/` with README, or delete. Default: delete unless wired by end of Phase 4.
- [ ] **3.7** Kill triple-import fallbacks *(2026-11-25 sweep: 63 `except ImportError` blocks remain, 18 in gui/app.py)*: package-relative imports only; support `python -m dayzconfigmaster` + `dzl` entry point; single `main.py` shim *(entry points already work: `dzl` console script + `python -m dayzconfigmaster.cli.handler`; what remains is deleting the 2nd/3rd fallback branches)*.
- [ ] **3.8** *(partial, 2026-11-25)* 57 prints → module loggers across 17 library modules (server, backups, workshop, mods, config, scheduler, hooks, git, metrics, discord, build). Remaining: cli/handler (154) and setup/wizard (36) — these are stdout UIs where print is correct; decide whether to reclassify or convert.

---

## PHASE 4 — Test & confidence layer (audit §3) — P2 (interleaved with 1–3)

- [x] **4.1** Tests for every Phase 1 fix (restore guards, retention, rcon error, port probe, key-sync, steamcmd discovery).
- [x] **4.2** CLI tests via subprocess *(8 subprocess tests: drift/refresh round-trip on fake base, config set/get, update check/update-server guards)* with tmp projects root — minimum: `instance list`, `config get/set`, `preflight`, `backups list/restore`, `economy list`.
- [x] **4.3** `test_deployment_pipeline.py` *(lands with 3.1 — 9 headless tests)* + fingerprint-forces-refresh covered by test_version_fingerprint/test_deployment_manifest + CLI subprocess drift→refresh→clean round-trip in test_cli_subprocess.py.
- [x] **4.4** Workshop/steamcmd tests *(test_steamcmd_workshop.py, 9 tests)*: discovery extracted to `discover_steamcmd_dir()` (env→PATH→known dirs, launcher-file required); mocked-subprocess tests for discovery order, empty-dir rejection, honest not-found, `+workshop_download_item 221100` command shape, failure/timeout messages.
- [ ] **4.5** Golden-file tests: `cfg_generator` output vs checked-in expected `serverDZ.cfg` per known-good version; refresh per DayZ bump → config-field drift alarm.
- [ ] **4.6** Optional-but-valuable e2e smoke: with a real `DayZServer` binary, launch in terminal mode, 15s timeout, assert RPT reaches "Mission loaded", then kill. Skip in CI; run locally as `make smoke`.

---



## PHASE 5 — Version-currency automation (the "never again" layer) — P3

- [x] **5.1** `DayZVersionFingerprint` module *(delivered as `server/version_fingerprint.py` in Phase 0)*: exe stat + version string from RPT header, `dta/*.pbo` inventory hash, stock-map set detected in `mpmissions/`. Recorded on every successful deploy.
- [x] **5.2** Stock-map registry auto-sync (`detect_stock_worlds`; deploy gate uses live base): detect new/removed `dayzOffline.*` folders in the base install → auto-register as stock world (kills the `nasdara`-class bug permanently; `mission_registry.py` reads base install, falls back to hardcoded set).
- [x] **5.3** cfg-field drift: `config/cfg_drift.py` parses the stock base cfg vs an explicit GENERATOR_KNOWN_KEYS registry (golden test keeps them in sync); unknown stock fields warn in the CLI (`dzl update check-cfg-fields`) and in the GUI Version Currency banner. ('One-click add to generator' intentionally not built — adding a field is a code change anyway.)
- [x] **5.4** `dzl update check-server` + `dzl update update-server` + `dzl instance drift/refresh` (SteamCMD app 221100 probe) + GUI "NEW SERVER VERSION AVAILABLE" line in the Version Currency banner (2026-11-25) pointing at the CLI update flow. Scope note: the update run itself is deliberately CLI-only (steamcmd + explicit confirmation); the GUI surfaces availability + per-instance drift and the existing per-instance 'Refresh from base server' closes the loop.
- [x] **5.5** Docs *(SKILL.md does not exist in this repo; its intent landed in README + AGENTS.md)*: new wiki page `06-configuration/version-currency.md` (+wiki index entry), Server Control wiki section for the banner, DEPLOYMENT_SAFETY.md "Version currency" + safe_fs sections, README troubleshooting ("instance won't start → check version fingerprint first") + new CLI commands + testing section, CHANGELOG audit-remediation block, AGENTS.md architecture map.

---

## Definition of Done (per item)

1. Code + tests committed, CI green.
2. Checkbox ticked + one-line note in Status log.
3. If user-facing: wiki/CHANGELOG updated in the same commit.

## Status log

- **2026-11-24** — Audit completed (C+). Plan file created. Phase 0 forensics done (findings in §0.1). No code changes yet.
- **2026-11-24 (later)** — Pending work committed (51c424d9). **Phase 0 implemented** (items 0.2.1–0.2.6 + 0.2.4 sub-items):
  - New modules: `server/version_fingerprint.py` (base fingerprint + RPT version parse + stale-copy detection), `server/launch_diagnostics.py` (launch recorder + failure-signature classifier), `server/drift_check.py` (DriftReport with fix ids: BASE_UPDATED / STALE_BINARY / SHARED_RUNTIME_STATE / BROKEN_SYMLINK / MISSING_RUNTIME_FILE / NEW_BASE_MAP / NO_BINARY), `server/port_key_check.py` (UDP port probe with PID attribution via `ss`/`netstat`; bikey collect/missing/sync).
  - `dcm_deployed_manifest.json` bumped to **version 3** with `base_fingerprint_token`; `compute_quick_skip_status` never quick-skips across a base update (or for legacy v2 manifests).
  - Preflight extended with drift + port + bikey checks; any drift finding force-invalidates quick-skip; pre-start hook offers one-click "Refresh from base server" (refresh removes stale binaries + shared `Steam/` symlinks, re-links base files incl. new stock maps, redeploys mods/keys, reconciles `mod_integration.json`, re-saves manifest with new fingerprint). Verified live on server1: detected BASE_UPDATED + STALE_BINARY(DayZServer_instance_1) + SHARED_RUNTIME_STATE, refreshed to zero findings.
  - `Steam/` excluded from base symlinking (GUI linker); stale instance binary copies quarantined on fingerprint change; `nasdara` in `STOCK_WORLD_NAMES`; stock-map data folders auto-linked by content, not hardcoded name; `-BEpath=battleye` added to process-controller and generated start.sh launches; SteamCMD discovery = env `DCM_STEAMCMD_PATH` → PATH → known locations (hardcoded repo path removed).
  - **0.2.7 automated portion**: real v1.30 boot of `DayZServer_instance_1` via ProcessController on spare ports (2302 held by foreign enfMain PID 3686775): launch telemetry log written (`logs/dcm_launch_1_*.log` incl. exact cmd + isolated env), fresh RPT `profiles/DayZServer_instance_1_2026-11-24_21-04-31.RPT` shows **Version 1.30.164289.70**, world loading, no fatal errors, no early exit. Test suite: 300+ passing.
- **TODO next**: 0.2.7 interactive GUI pass with user; 0.2.8 version-currency dashboard; then PHASE 1.

- **2026-11-24 (Phase 1)** — Safety hardening complete (1.1–1.7):
  - New `utils/safe_fs.py`: `assert_within` / `safe_rmtree` / `safe_restore` (resolved-path containment, symlink-safe, file-as-backup + self-nesting refusal) and `backup_name_timestamp` / `backup_age_reference`.
  - All 18 `shutil.rmtree` call sites converted to guarded helpers (backups/manager, cron_scheduler, instance_storage, storage_backup, deployment, mission_registry, cli handler, 5 GUI sites). Repo-wide tests assert no raw rmtree, no hardcoded `/home/sysadmin`, no `os.system` remain.
  - Both `restore_backup` twins + `restore_instance_storage` refuse traversal (`../../DayZServer`), file-as-backup and out-of-tree sources **before** touching the live install (live-fire checked against the real classes; install survives every attack).
  - Retention purge (manager + cron_scheduler + storage_backup) keys off backup **name timestamp**, falling back to mtime only for non-timestamped names.
  - Preferences window: backup-comparison path became a saved `DzlConfig` preference with an editor field; `os.system(xdg-open)` → `subprocess.Popen(["xdg-open", path])`. SteamCMD hardcoded path was already removed in Phase 0.
  - RCon: `RConClient` raises `RConError` without a password; banlist reads RConPassword from cfg and skips kick when unset; GUI warns instead of silently using "rcon".
  - MCP: package + Unix socket transport marked EXPERIMENTAL, socket chmod 0600, loud startup warning (fate decision remains in 3.6).
  - 1.7 done as commit 51c424d9. Tests: +14 (`tests/test_safety_phase1.py`). Suite: 310 passing.
- **2026-11-24 (Phase 2)** — Engineering baseline in place (2.1–2.6):
  - `.github/workflows/ci.yml`: pip install -e .[dev] → compileall → ruff → pytest+coverage on 3.10/3.12/3.13.
  - pyproject: dev extras (pytest, pytest-cov, ruff), `[tool.ruff]` starter ruleset (E,F,W with documented ignores), coverage `fail_under=28` (measured 29.61%), `requires-python >=3.10`.
  - Git hygiene: egg-info, `wiki/extracted_code_output.txt`, `TINKER-DEBUG.MD.txt` untracked; scratch docs gitignored.
  - Ruff now passes **clean repo-wide**; fixed 3 real F821 bugs along the way (missing `json` import in `mods/discovery.py` — would crash mod-config load; `DeploymentOptions` unimported annotation in app.py; duplicate/broken steamcmd imports in `__init__` while keeping the `SteamCmd` alias).
  - `AGENTS.md` added (architecture map, safety policy, test commands, never-do list).
  - Suite: 310 passing.
- **2026-11-24 (Phases 4/5 slice)** — Version-currency automation closed out:
  - `server/base_update.py`: build-id probe (`check_base_update`, app 221100; needs Steam Web API key, never guesses), `update_base_server` (explicit steamcmd run + buildid marker), `drifted_instances_after_update` for the post-update workflow. `installed_buildid` reads Steam's appmanifest live.
  - CLI: `dzl update check-server`, `dzl update update-server [--yes]`, `dzl instance drift -i N`, `dzl instance refresh -i N` (+`--base-dir`). CLI projects-root now resolves from setup-wizard settings/`DZL_PROJECTS_ROOT`/`-r` (was silently `.`).
  - `mission_registry.detect_stock_worlds()` + `is_stock_world/is_custom_world(base_server_dir=)` — deploy gate classifies maps against the live base install (nasdara-class bug dead permanently).
  - **LIVE: all four instances (server1–4) refreshed to the v1.30 base and verified drift-free via `dzl instance drift`** (server2 also had the shared Steam/ symlink + stale binary removed + missing bikey restored; server3 stale binary removed; server4 was missing its whole runtime link set + binary — now rebuilt). This completes the operational half of 0.2.7.
  - Tests: +4 (`tests/test_base_update.py`). Suite: 314, ruff clean, coverage 29.5% (floor 28).
- **2026-11-24 (Phase 4 cont.)** — CLI subprocess tests + launch-diagnostic hardening:
  - `tests/test_cli_subprocess.py` (8 tests): real `python -m dayzconfigmaster.cli.handler` subprocesses against tmp projects roots — drift→refresh→drift-clean round-trip on a fake base install (mirrors the live server4 recovery), `update-server` refuses without confirmation, `check-server` reports honest "probe unavailable" without an API key, base-path errors are actionable (no tracebacks).
  - `classify_failure`: new BATTLEYE_INIT_FAILED signature (the v1.30 `BE service`/BEpath failure) and broadened VERSION_MISMATCH needles (`mismatched version`, `version do not match`); regression tests added.
  - Suite: 323 passing; ruff clean; coverage 29.5% (floor 28).
- **2026-11-25 (Phase 3.1)** — Deployment pipeline extraction:
  - `dayzconfigmaster/server/deployment_pipeline.py`: the full prepare/start sequence (validation → base linking → ban/whitelist → custom-map locking → backup → sandbox/XML confirmations → manifest quick-skip → mod/mission deploy → maintenance steps → cfg write → final XML audit) now lives outside the GUI. Confirmations default to **deny** for non-interactive callers (fail-safe).
  - `gui/app.py::_prepare_instance_files` shrank 423 → 58 lines: builds `DeploymentSteps` from bound methods, wires `log`/`confirm` to the Tk log pane and `messagebox`, returns `outcome.as_tuple()` (call sites unchanged).
  - `tests/test_deployment_pipeline.py`: 9 headless tests (ordering, early-failure paths, deny-confirmation fail-safe, empty-root fallback, cfg failure propagation) — the pipeline was previously only reachable through the GUI.
  - Adapter smoke run against the live base install path with stub steps: contract verified. Suite: 332 passing; ruff clean; coverage 30.0%.
- **2026-11-25 (full sweep + docs UTD)** — Source-of-truth audit and documentation pass:
  - Sweep corrections: **5.4** had been ticked while the GUI banner did not exist — built it (Version Currency panel: base version/maps, Steam probe, cfg-drift warning, per-instance drift/keys/quick-skip via new headless `compute_instance_currency()`), verified headlessly against the live base (v1.30 maps incl. nasdara; 4 instances up-to-date). Ticked **0.2.8** (same feature).
  - **4.4** closed: `discover_steamcmd_dir()` extracted from workshop api + 9 mocked-subprocess tests. **5.3** closed: `config/cfg_drift.py` + `dzl update check-cfg-fields` + golden key-sync test (7 tests). **3.8** partially closed: 57 library prints → loggers (17 modules; cli/wizard/tools intentionally keep prints — they are stdout UIs).
  - Docs now UTD: README (CLI reference, testing, fingerprint-first troubleshooting), DEPLOYMENT_SAFETY.md (Version currency + safe_fs + post-update workflow), new wiki `version-currency.md` + Server Control banner section + wiki index, CHANGELOG audit block (+ fixed mangled header), AGENTS.md architecture map (deployment_pipeline, cfg_drift, test count).
  - Known pre-existing defect flagged for 3.6: `discord/bot.py` raises NameError at import when the discord lib is missing (fallback import binds the wrong names).
  - Suite: 352 passing; ruff clean; coverage floor 28 held.
