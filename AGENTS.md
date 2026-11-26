# AGENTS.md — Working Rules for DayZConfigMaster

Guidance for AI agents and new contributors. Read this before changing code.

## What this project is

A cross-platform (Linux-first) Tkinter GUI + CLI (`dzl`) for configuring and
operating DayZ dedicated servers: per-instance deployment (symlinked base
files, per-instance binary copies, mod wrappers), config generation, backup
management, workshop/mod integration, and safety preflight checks.

- Package: `dayzconfigmaster/` — import as `dayzconfigmaster.<pkg>` (the
  GUI supports legacy fallback imports; new code must use package-relative
  or absolute `dayzconfigmaster.*` imports only).
- Entry points: `python main.py` (GUI), `dzl` CLI
  (`dayzconfigmaster.cli.handler:main`).

## Commands

- Install: `pip install -e .[dev]`
- Test: `python -m pytest` (350+ tests, ~7s, no network/display needed)
- Coverage: `python -m pytest --cov=dayzconfigmaster` — floor set in
  `pyproject.toml` (`fail_under = 28`), ratchet upward, never down.
- Lint: `ruff check dayzconfigmaster tests` — must stay clean.

## Non-negotiable safety policy

1. **Never call `shutil.rmtree` / `os.remove` on user/server paths
   directly.** Use `dayzconfigmaster.utils.safe_fs.safe_rmtree(path,
   must_be_under)` / `safe_restore(src, dst, backup_root)`. A regression test
   fails the build if a raw `shutil.rmtree` appears outside `safe_fs.py`.
2. **Never silently default destructive or authenticating values** (backup
   paths, RCon passwords). Fail with an actionable message instead. The
   v1.30 incident (Steam auto-update + stale instance binaries + quick-skip)
   is why `dcm_deployed_manifest.json` carries a base-install fingerprint
   (`base_fingerprint_token`): any change must force a full redeploy — do not
   weaken `compute_quick_skip_status`.
3. Destructive UI actions must be behind an explicit confirmation
   (see Deployment Options approval model in `_prepare_instance_files`).
4. Instance refresh (`refresh_instance_from_base`) must never touch
   `profiles/`, `mpmissions/`, `players.db`, or `storage_1/`.

## Architecture map (key modules)

- `gui/app.py` — Tkinter god-class (~12k lines, being decomposed per
  AUDIT-REMEDIATION-PLAN.md Phase 3; add new UI to `gui/dayztabs/*` when
  possible, not to app.py).
- `server/` — deployment_pipeline (**the** start-sequence orchestrator; GUI
  `_prepare_instance_files` is a thin adapter — put new deploy steps here,
  covered by tests/test_deployment_pipeline.py), process_controller (launch/
  stop + telemetry watcher), instance_preflight (pre-start checks),
  drift_check + version_fingerprint + base_update (base-update drift,
  Steam build probe), deployment_pipeline.compute_instance_currency
  (version-currency snapshot feeding the GUI banner), launch_diagnostics
  (launch telemetry + failure classification), port_key_check (ports,
  bikeys).
- `config/` — cfg generation, models, per-instance config + deployment
  options, deployment_manifest (quick-skip), mission_registry (stock vs
  custom maps; detect against the live base install), cfg_drift (stock
  serverDZ.cfg keys vs GENERATOR_KNOWN_KEYS — register new generator
  fields there or the golden test fails).
- `backups/` + `scheduler/cron_scheduler.py` — backup stacks (dedupe planned
  in Phase 3.5); retention is name-timestamp based (`safe_fs.backup_age_reference`).
- `mods/` + `config/mod_integration.py` — two integration engines (merge
  planned Phase 3.4); `mod_integration.json` per instance.
- `mcp/` — EXPERIMENTAL, unwired; socket 0600; do not expand without a plan
  (fate decision: audit item 3.6).

## Never do

- Never edit files under a running instance's `profiles/`/`storage_1/`.
- Never re-add hardcoded absolute paths (`/home/...`) — read from
  `DzlConfig` / GUI vars (`dayz_path_var`, `_get_projects_root()`).
- Never use `os.system` — `subprocess.run([...])` with an argument list.
- Never quick-skip deployment when in doubt: `DeploymentManifestManager.
  mark_forced()` is cheap and self-healing.
- No commits of scratch docs/logs: keep `aduit.md`, `TINKER-DEBUG.MD.txt`,
  `*.RPT`, egg-info out of git (gitignored).

## Testing conventions

- Pure-logic modules get tmp_path-based unit tests (see
  `tests/test_version_fingerprint.py`, `tests/test_safety_phase1.py`).
- GUI code is tested by borrowing methods onto a fake harness object
  (see `/tmp` refresh harness pattern) or by importing under
  `pytest.importorskip("tkinter")` guards.
- Any fix to a launch/drift/backup bug requires a regression test that
  reproduces the original incident first.
