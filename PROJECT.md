# SlideStrike

SlideStrike is a desktop presentation editor in the PWDS Strike Suite, built in pure Rust on top of the [`storytold/deckcraft`](https://github.com/storytold/deckcraft) engine (v0.20.0).

## Upstream Baseline

- **Repository:** `https://github.com/storytold/deckcraft`
- **Pinned Commit:** `cf4aeb02a34afd3d2a900f551ec5d454497c9920` (v0.20.0)
- **Previous Archived Baseline:** `be14248577b92059eb2b8c0c9460cceffbc1f01d` (v0.5.0)
- **Workspace Version:** `0.20.0` (Rust edition `2024`, MSRV `1.95`)

## Architecture

SlideStrike uses the DeckCraft Rust workspace layout:

- `apps/deckcraft` — Native desktop application (`slidestrike` / `slidestrike.exe`) using `eframe` + `wgpu` + `egui`.
- `apps/deckcraft-cli` — Headless CLI (`deckcraft-cli` / `deckcraft-cli.exe`) for rendering, conversion, inspection, and MCP stdio serving.
- `apps/deckcraft-web` — Browser target (`deckcraft-web`, WebGPU with WebGL2 fallback).
- `crates/*` — Core engine crates (`deckcraft-geom`, `deckcraft-color`, `deckcraft-model`, `deckcraft-fonts`, `deckcraft-text`, `deckcraft-render`, `deckcraft-pdf`, `deckcraft-pptx`, `deckcraft-ppt`, `deckcraft-format`, `deckcraft-anim`, `deckcraft-engine`, `deckcraft-mcp`, `deckcraft-media`, `deckcraft-ui-egui`).
- `legacy/slidestrike` — Isolated, GUI-free legacy `.sstrike` archive reader and tests (excluded from the root workspace to prevent dependency version conflicts).
- `assets/app-icon/` & `assets/branding/` — SlideStrike geometric SVG/PNG/ICO brand assets.

## Strike Branding & Customizations

- **Identity & binaries:** Binary name `slidestrike` (`slidestrike.exe` on Windows), app ID `org.strike.slidestrike`, Windows PE `VERSIONINFO` (`ProductName = "SlideStrike"`, `CompanyName = "ProWebDevSolutions"`), and embedded `slidestrike-geometric.ico`.
- **Per-user data directories:**
  - Windows: `%APPDATA%\SlideStrike` (recovery under `Recovery`, dictionaries under `Dictionaries`)
  - macOS: `~/Library/Application Support/SlideStrike`
  - Linux: `$XDG_CONFIG_HOME/slidestrike` or `~/.config/slidestrike`
- **Auto-updates disabled:** Upstream `craft-update` startup/manual checks and self-update helpers are disabled (`crates/ui-egui/src/dialogs/updates_ui.rs`, `apps/deckcraft/src/main.rs`).
- **Legacy `.sstrike` safeguard:** Native writes refuse `.sstrike` destinations in `crates/engine/src/io.rs`.
- **Licensing:** Upstream DeckCraft crates remain `MIT OR Apache-2.0`. SlideStrike and PWDS brand marks are separate first-party assets and are not relicensed under MIT/Apache-2.0; `apps/deckcraft/Cargo.toml` intentionally omits `license.workspace = true`.

See [`ADAPTATION.md`](ADAPTATION.md) for the detailed adaptation log.

## Build & Local Verification

Requires Rust `1.95+` with the `x86_64-pc-windows-msvc` target (MSVC toolchain + Windows SDK `rc.exe`):

```powershell
$env:DECKCRAFT_BUILD_CHANNEL = "stable"
$env:DECKCRAFT_REQUIRE_WINRES = "1"
$env:CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_RUSTFLAGS = "-C target-feature=+crt-static"
cargo build --release --locked -p deckcraft -p deckcraft-cli --target x86_64-pc-windows-msvc
```

Metadata-only validation (no compilation):

```powershell
cargo metadata --no-deps --format-version 1 | Out-Null
```

## Windows Release Workflow

[`.github/workflows/release-windows.yml`](.github/workflows/release-windows.yml) builds on `windows-latest` via `workflow_dispatch` or `v*` git tags:

1. Compiles `deckcraft` (`slidestrike.exe`, GUI subsystem) and `deckcraft-cli` (`deckcraft-cli.exe`, console subsystem) with static CRT linking and embedded Windows resources.
2. Verifies PE machine/subsystem headers, embedded icon count, `ProductName`, and `deckcraft-cli.exe --version`.
3. Packages `SlideStrike-windows-x64.zip`, `SlideStrike-windows-x64.zip.sha256`, and `build-manifest.json` (SHA-256 checksums, version, commit SHA, target, and binary names).
4. Uploads workflow artifacts and, on `v*` tags, publishes a GitHub Release.

Launcher integration metadata lives in [`strike-app.json`](strike-app.json).
