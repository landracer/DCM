# Version Currency — Keeping Instances in Step with DayZ Updates

DayZ's Windows/Linux dedicated server (Steam app **221100**) updates
automatically. DCM instances link their runtime files (binaries, `addons/`,
`dta/`, stock maps…) to that base install, so an unattended Steam update can
leave every instance running a stale, half-old/half-new runtime — the exact
failure that broke all instances at the v1.30 bump. *Version currency* is the
set of DCM features that detect and heal that drift.

## Where to look first (GUI)

**Server Control → Version Currency** (top of the tab, auto-refreshed at
startup and via **Check**):

| Line | Meaning |
|------|---------|
| `Base: <version> \| maps: …` | Version parsed from the newest base RPT + stock maps detected live in `mpmissions/dayzOffline.*` |
| `Steam build up to date (…)` / `⚠ NEW SERVER VERSION AVAILABLE` | Steam build-id probe (needs a Steam Web API key in config; reports *unavailable* rather than guessing) |
| `⚠ <field> — new stock cfg field(s)` | The stock `serverDZ.cfg` gained a field the config generator doesn't manage yet |
| `Instance N: up-to-date / DRIFT (n: CODES)` | Per-instance drift findings, missing bikeys, and quick-skip eligibility |

Drift fix ids: `BASE_UPDATED`, `STALE_BINARY`, `SHARED_RUNTIME_STATE`,
`BROKEN_SYMLINK`, `MISSING_RUNTIME_FILE`, `NEW_BASE_MAP`, `NO_BINARY`.

## CLI equivalents

```bash
dzl update check-server        # Steam build probe for app 221100
dzl update update-server       # explicit, confirmed steamcmd app_update
dzl instance drift -i 1        # one-instance drift report (exit code 0 = clean)
dzl instance refresh -i 1      # heal: re-link runtime, drop stale binaries
dzl update check-cfg-fields    # stock cfg keys vs generator vocabulary
```

## After a DayZ server update (recommended)

1. Stop all instances.
2. `dzl update update-server` (or let Steam finish, then verify with `check-server`).
3. `dzl instance drift -i N` for each instance; run
   `dzl instance refresh -i N` until clean (or use **Refresh from base
   server** in the GUI).
4. Start one instance and check the launch log
   (`logs/dcm_launch_<instance>_<ts>.log`) shows the new version before
   starting the rest.

Refresh is safe by design: it never touches `profiles/`, `mpmissions/`,
`players.db`, or `storage_1/`.

## How quick-skip knows

`dcm_deployed_manifest.json` (v3) stores a `base_fingerprint_token` — exe
stat + `dta/*.pbo` inventory hash + stock-map set + version string. Any
change to the base install changes the token, which *always* forces a full
redeployment; a stale manifest can never silently skip re-linking again.

## Related

- [Server Control](server-control.md) — instance management
- [Deployment Safety guide](../../DEPLOYMENT_SAFETY.md) — full incident
  background and safety policy
