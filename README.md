<p align="center">
  <img src="assets/icon.png" width="120" alt="Intervals Sync logo">
</p>

<h1 align="center">Intervals Sync</h1>

<p align="center">
  <strong>The missing intervals.icu sync tool for iGPSPORT and Bryton users.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/jorge-huxley/intervalssync?style=flat" alt="License: MIT" /></a>
  <a href="https://github.com/jorge-huxley/intervalssync/releases"><img src="https://img.shields.io/github/v/release/jorge-huxley/intervalssync?style=flat&sort=semver" alt="GitHub release" /></a>
  <a href="https://github.com/jorge-huxley/intervalssync/releases"><img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Android-lightgrey?style=flat" alt="Platforms" /></a>
  <a href="https://github.com/jorge-huxley/intervalssync/stargazers"><img src="https://img.shields.io/github/stars/jorge-huxley/intervalssync?style=flat&label=stars" alt="GitHub stars" /></a>

</p>

<p align="center">
  <a href="https://ko-fi.com/jorge_huxley"><img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="ko-fi" /></a>
</p>

<p align="center">
  Enter your credentials once, press <strong>Sync</strong>, and your latest rides from
  <strong>iGPSPORT</strong> or <strong>Bryton Active</strong> land on <strong>intervals.icu</strong>. You can also push
  planned workouts from intervals.icu back to iGPSPORT or Bryton Active.
  Free and open source, for <strong>Windows</strong>, <strong>macOS</strong>, and <strong>Android</strong>.
</p>

<p align="center">
  <a href="https://github.com/jorge-huxley/intervalssync/releases/latest">Download</a> &middot;
  <a href="docs/AGENT.md">CLI &amp; agents</a> &middot;
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

---

<br>

<p align="center">
  <img src="docs/img/demo.gif" alt="Intervals Sync syncing rides to intervals.icu, skipping ones already uploaded" width="300">
</p>

<details>
  <summary><b>More screenshots</b></summary>
  <br>
  <p align="center">
    <img src="docs/img/sync.png" alt="Sync screen" width="260">
    &nbsp;&nbsp;
    <img src="docs/img/settings.png" alt="Settings screen with secure credential fields" width="260">
  </p>
</details>

## Features

- Syncs recent rides from **iGPSPORT** or **Bryton Active** to **intervals.icu** (original `.fit` files)
- **Optional Dropbox upload** — mirror activities to a Dropbox folder from the GUI (iGPSPORT or Bryton sync)
- **Upload workouts** — push planned cycling workouts from your intervals.icu calendar to iGPSPORT custom workouts or Bryton Active (sync to your head unit from the vendor app). The iGPSPORT exporter uses event-ID mappings and export fingerprints to refresh changed plans in place, skips verified unchanged exports, and recreates manually deleted workouts while they remain inside the configured calendar window. A new event ID is a new workout; provider-replacement reconciliation is not included.
- **Secondary cadence targets (iGPSPORT)** — preserve a cadence range alongside the workout's primary power or heart-rate target, using the native secondary-target field and read-back verification. Unsupported target combinations are rejected rather than silently dropped.
- Add **`[skip-igp]`** to an Intervals workout name or description to suppress iGPSPORT creation, updates, and recreation, including forced syncs. Removing it resumes synchronization. `[ignore-igp]` and `[delete-igp]` are ordinary text.
- **Skips activities already uploaded** so re-running is safe — with an optional *force re-sync*
- Lets you choose how many recent activities to process
- **Workout upload window** in Settings — how many calendar days to upload (default: today only)
- **Sets the intervals.icu sport type** after upload (e.g. Mountain Bike Ride / Gravel Ride) — iGPSPORT exports everything as a generic "Ride"
- Optionally deletes the local `.fit` files after a successful upload
- Stores your credentials in the **OS secure vault** (Windows Credential Manager / macOS Keychain / Android Keystore), never in a file
- Lets you know when a newer version is available
- **Sync zones to iGPSPORT** — push FTP, LTHR, max HR, weight, and power/HR zones from intervals.icu into your iGPSPORT profile (Settings → iGPSPORT profile, or `intervalssync sync-zones`; the app prompts on launch when thresholds differ)
- **Headless CLI** — activity sync, workout upload, and iGPSPORT zone/threshold sync from the terminal, with JSON output and exit codes for automation and AI agents (see [CLI & automation](#cli--automation-ai-agents))
- **China iGPSPORT region** — accounts on [app.igpsport.cn](https://app.igpsport.cn/login) use a separate API; choose **China** in Settings (or `INTERVALSSYNC_IGPSPORT_REGION=china` in the CLI)
- **China Bryton region** — accounts created in the China-region Bryton app use a separate backend; choose **China** in Settings (or `INTERVALSSYNC_BRYTON_REGION=china` in the CLI)

> Prefer the terminal, or want to help out? It's open source (Python + [Flet](https://flet.dev), MIT) — see [CONTRIBUTING.md](CONTRIBUTING.md).

## Download & run (Windows)

1. Go to the [Releases](../../releases) page and download the latest `.zip`.
2. Unzip it anywhere and double-click the app (e.g. `intervalssync.exe`).
3. On first launch, open **Settings** and enter:
   - your iGPSPORT **email** and **password** (or **phone number** for China — set region to China if you use [app.igpsport.cn](https://app.igpsport.cn/login))
   - for Bryton Active, your **email** and **password** and the matching **region** (International or China)
   - your intervals.icu **API key** (intervals.icu → Settings → Developer)
4. Click **Save**, then go back and press **Sync** (or **Upload to iGPSPORT** / **Upload to Bryton** for planned sessions on your intervals.icu calendar).

Your password and API key are stored in your operating system's **secure
credential store** — Windows Credential Manager on Windows (the same vault
Windows uses for its own logins) — never in a plain text file.

## Download & run (macOS)

1. Go to the [Releases](../../releases) page and download the latest `macos.zip`.
2. Unzip it and move the app to **Applications** if you want.
3. Open the app, fill in **Settings** (same fields as above), then **Sync** or **Upload to iGPSPORT** / **Upload to Bryton**.

On macOS your credentials are stored in Keychain. Release builds are not
notarized yet, so macOS may require right-clicking the app and choosing
**Open** the first time.

## Download & run (Android)

1. On the [Releases](../../releases) page, download the latest `.apk`.
2. Open it on your phone. Android will ask you to allow installing from this
   source — accept (Settings → "Install unknown apps" for your browser/files app).
3. Open the app, fill in **Settings** (same fields as above), then **Sync** or **Upload to iGPSPORT** / **Upload to Bryton**.

On Android your credentials are stored in the **Android Keystore**. The app
isn't on the Play Store, so the "unknown source" prompt is expected.

## CLI & automation (AI agents)

Headless `intervalssync` CLI — sync from iGPSPORT or Bryton, upload workouts to iGPSPORT or Bryton, sync thresholds and zones to iGPSPORT, JSON on stdout. See [Agent / headless sync](docs/AGENT.md).

With [uv](https://docs.astral.sh/uv/) installed, run the latest stable release
directly from PyPI—no clone or manual upgrade required:

```bash
uvx --python 3.13 intervalssync@latest --version
uvx --python 3.13 intervalssync@latest sync --json
```

### Install with pip

With Python 3.13 or newer, `pip install intervalssync` installs the headless CLI
without Flet. For the desktop app, use Python 3.13 and run
`pip install "intervalssync[gui]"`, then launch `intervalssync-gui`.

## Run from source

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env    # optional: credentials for CLI; IGPSYNC_DROPBOX_APP_KEY for Dropbox
uv run --env-file .env intervalssync-gui
```

## Build the desktop apps

```bash
uv run flet build windows
uv run flet build macos
```

The distributables land in `build/windows/` and `build/macos/`. (Flet downloads
the Flutter toolchain on the first build; macOS builds require a macOS host.)

## Roadmap

The app is built with [Flet](https://flet.dev), so the same Python code targets
desktop and Android today, with **iOS** (`flet build ipa`) possible from the same
code.

## Support

Tips on [Ko-fi](https://ko-fi.com/jorge_huxley) help fund bug fixes, releases, and new features. Thank you!

## Acknowledgements

This project builds on community work around iGPSPORT activity access and
syncing:

- [kamikadzem22/igpsport-unoffical-api](https://github.com/kamikadzem22/igpsport-unoffical-api)
  for documenting and exploring the unofficial iGPSPORT API.
- [simple4wan/ride-sync](https://github.com/simple4wan/ride-sync) for prior
  work on syncing ride activities between services (including China-region iGPSPORT).

This app is an independent project and is not affiliated with iGPSPORT,
intervals.icu, or the projects listed above.
