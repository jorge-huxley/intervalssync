# CLAUDE.md

This file provides guidance for working in this repository.

## What this is

**iGPSPORT同步助手** (package name `intervalssync`) is a minimal cross-platform app that syncs cycling activities from **iGPSPORT** to **intervals.icu** and pushes planned workouts from intervals.icu back to iGPSPORT. It ships as a **Flet** GUI (`intervalssync-gui`) plus a headless **CLI** (`intervalssync`). Dependency management uses [uv](https://docs.astral.dev/uv/) (Python 3.13).

The Android app uses:

- display name: `iGPSPORT同步助手`
- package/application ID: `app.intervalssync.igpsport`
- APK artifact name: `iGPSPORT同步助手.apk`
- version baseline: `1.1.0`

## Commands

```bash
uv sync
uv run intervalssync-gui
uv run intervalssync check --env-file .env
uv run intervalssync sync --env-file .env --json
uv run intervalssync upload-workouts --env-file .env --json
uv run pytest
```

Android builds run through GitHub Actions, not locally on ARM64 hosts:

```bash
gh workflow run build-android-apk.yml --ref feature/new-ui-rebrand
```

## Tests

`pytest` under `tests/` — offline, no network. The suite covers iGPSPORT activity sync, workout push, one-click ordering, config compatibility, the new GUI (theme, log ordering/collapse, statistics, Dock, persistent sync view), icon resources, and branding metadata. Config tests redirect `CONFIG_PATH` to a tmp dir and verify that removed legacy keys are ignored but preserved on save.

## Architecture

```
src/intervalssync/
  cli/main.py, env.py, config.py                 # headless CLI
  gui/app.py, sync_view.py, settings_view.py     # rebranded Flet UI, fixed Dock, tabs-free routing
  gui/sync_tasks.py                              # sequential one-click sync controller
  gui/config.py, secrets.py                      # non-secret settings / OS vault
  gui/connection_check.py, localization.py       # credential test / Chinese messages
  igpsport/core.py, workout.py                   # iGPSPORT source
  intervals_icu.py                               # intervals.icu API
```

- `gui/sync_view.py` only exposes three operations: one-click two-way sync, activity-only sync, and workout-only push. The log is expanded by default, newest-first, internally scrollable and capped at 200 entries; progress is shown only while a job runs. It returns a handle so the app keeps the live screen mounted across Dock switches.
- `gui/app.py` uses a custom fixed bottom Dock inside the root `SafeArea` with only 同步/设置, orange selected icon/label/underline, a centered brand header, and preserves the sync screen (including logs/results) when switching to settings. Do not use Flet 0.86.1 `page.navigation_bar` here: it hides the page body on the web client.
- `gui/theme.py` uses Material semantic colors for automatic light/dark switching; brand orange `#FF4F23` is used for the primary action and selected navigation.
- Android launcher icons are checked in under the Legacy template: `flutter_launcher_icons.android` is false and the adaptive icon has a `<monochrome>` layer. Do not let Flet regenerate Android launcher icons over them.
- `gui/sync_tasks.py` is UI-free and runs activity sync first, then workout upload. Stage one exceptions stop stage two; item-level activity failures are returned in the sync result and do not abort the workflow.
- `igpsport/core.py` — `sync(SyncConfig, progress)`: login → list → FIT URL → download → upload. `external_id`: `igpsport_{ride_id}`.
- `igpsport/workout.py` — planned workouts intervals.icu → iGPSPORT. After upload, the user must sync the iGPSPORT phone app to the bike computer.
- `gui/config.py` — JSON settings for the iGPSPORT account, sync window, and activity/workout link maps. Legacy Bryton/Dropbox/gamification keys from older configs are ignored but retained on disk.
- `gui/secrets.py` — async OS vault via `flet-secure-storage`; the macOS Keychain service is `app.intervalssync.igpsport`.
- Android package identity and APK naming live in `[tool.flet]` in `pyproject.toml`.

## iGPSPORT API notes

1. **International:** POST `i.igpsport.com/Auth/Login` → `loginToken` cookie URL-decoded as Bearer token.
2. **China:** POST `prod.zh.igpsport.com/service/auth/account/login` with `{appId, username, password}` → JSON `data.access_token` as Bearer.
3. `Activity/ActivityList` (intl) or `queryMyActivity` (China) — PascalCase / camelCase field names respectively.
4. FIT URL: `{prod.en|zh}.igpsport.com/.../queryActivityDetail/{id}` or `getDownloadUrl/{id}`.

## Flet version note

Built against Flet 0.86.1. Uses `ft.Icons` / `ft.Colors`, `page.show_dialog`, and `ft.run(main)`. Do not upgrade Flet without rechecking the Android build and the official Flet Build Action.
