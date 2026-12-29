<p align="center">
  <a href="https://gerbzz.github.io/SlideStrike/"><strong>SlideStrike website</strong></a>
  &nbsp; · &nbsp; <a href="https://github.com/Gerbzz/SlideStrike/releases/latest">Windows download</a>
  &nbsp; · &nbsp; <a href="https://gerbzz.github.io/SlideStrike/#ch-timeline">Gallery</a>
</p>

<p align="center">
  <img src="assets/branding/SlideStrike.png" width="128" height="128" alt="SlideStrike logo" />
</p>

<h1 align="center">SlideStrike</h1>

<p align="center">
  <strong>Presentations and slide decks in pure Rust — design with themes, shapes, charts, and transitions, exchange <code>.pptx</code> files, and script every command via CLI or MCP.</strong>
</p>

<p align="center">
  Pure Rust &nbsp; · &nbsp; Windows x64 &nbsp; · &nbsp; <a href="LICENSE-MIT">MIT</a> / <a href="LICENSE-APACHE">Apache-2.0</a> engine &nbsp; · &nbsp; <a href="https://github.com/Gerbzz/SlideStrike/actions/workflows/release-windows.yml">Windows builds</a> &nbsp; · &nbsp; <a href="ATTRIBUTION.md">Attribution</a>
</p>

<p align="center">
  <a href="https://gerbzz.github.io/SlideStrike/"><img src="docs/assets/slidestrike-dark-mode.png" width="100%" alt="SlideStrike dark-mode presentation editor showing a native clustered bar chart slide, ribbon, and slide thumbnails" /></a>
</p>

<p align="center">
  <img src="docs/assets/slidestrike-overview.svg" width="100%" alt="Design slide decks, present full screen with transitions, and automate via CLI and MCP" />
</p>

## Quick start

1. Download [`SlideStrike-windows-x64.zip`](https://github.com/Gerbzz/SlideStrike/releases/latest) from GitHub Releases and extract it anywhere.
2. Launch `slidestrike.exe` for the desktop presentation editor, or run `deckcraft-cli.exe` from PowerShell for headless rendering, format conversion, and MCP automation.
3. Verify your archive checksum against `SlideStrike-windows-x64.zip.sha256` (or `build-manifest.json`):
   ```powershell
   Get-FileHash .\SlideStrike-windows-x64.zip -Algorithm SHA256
   ```
4. Settings, AutoRecover snapshots, and crash logs stay isolated in `%APPDATA%\SlideStrike` (logs live at `%APPDATA%\SlideStrike\logs\slidestrike.log`). Background update checks are disabled in SlideStrike.

> **Windows GPU tip:** SlideStrike initializes DirectX 12 by default on Windows to avoid OpenGL driver crashes on some GPUs. To test Vulkan instead, run `$env:WGPU_BACKEND = "vulkan"; & .\slidestrike.exe` (and `Remove-Item Env:WGPU_BACKEND` to restore defaults).

## What works today

SlideStrike is built on the [`storytold/deckcraft`](https://github.com/storytold/deckcraft) pure-Rust presentation engine (`v0.20.0`). Today it supports:

- **Decks & themes:** Slide masters, eleven layouts with inherited placeholders, eight built-in colour and font themes, sections, notes, comments, headers and footers, and custom slide sizes.
- **Shapes & styling:** 180+ preset shapes with adjust handles, glued connectors, freeform/curve/scribble drawing, boolean shape merging (union, combine, fragment, intersect, subtract), multi-stop gradient/picture/pattern fills, dashed outlines with arrowheads, shadows, glow, soft edges, and reflections.
- **Typography & content:** In-place text editing with HarfRust shaping, bidi, bullets and numbering, columns, autofit, tables with styles, native charts, SmartArt diagrams, cropped pictures, and embedded audio/video (MP3, AAC, FLAC, ALAC, Ogg, Opus, WAV, AIFF; H.264, HEVC, VP9, AV1).
- **Presentations:** Transitions (including Morph), entrance/emphasis/exit and motion-path animations, by-paragraph builds, full-screen slide show, Presenter View, on-screen pen, rehearse timings, and live media playback.
- **File exchange:** Open and save `.pptx` / `.potx` / `.ppsx`, import PowerPoint 97–2003 `.ppt` / `.pot` / `.pps` (import only), save native `.deckcraft` archives, and export selectable-text PDFs (slides, notes pages, handouts), PNG/JPEG images, animated GIF decks, and Markdown/TXT/RTF outlines.
- **Automation:** 320+ typed commands with undo, all driven identically by the desktop UI, `deckcraft-cli.exe`, an authenticated localhost JSON control channel, and a stdio MCP server.

## Workspace gallery

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/assets/slidestrike-workspace.png"><img src="docs/assets/slidestrike-workspace.png" width="100%" alt="SlideStrike canvas editing a process diagram with ribbon tabs and slide sections" /></a>
      <br/><strong>Slide canvas &amp; sections</strong><br/>
      Organize slides into sections, edit shapes and diagrams directly on the canvas, and manage notes and zoom from the status bar.
    </td>
    <td width="50%" valign="top">
      <a href="docs/assets/slidestrike-format-pane.png"><img src="docs/assets/slidestrike-format-pane.png" width="100%" alt="Format Shape pane editing linear gradient stops, angle, transparency, and line rules" /></a>
      <br/><strong>Format Shape pane</strong><br/>
      Fine-tune multi-stop gradients, preset fills, angles, transparency, shadows, and outlines without leaving the slide.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/assets/slidestrike-shape-format.png"><img src="docs/assets/slidestrike-shape-format.png" width="100%" alt="Shape Format contextual ribbon tab with live selection and rotation handles" /></a>
      <br/><strong>Contextual Shape Format tab</strong><br/>
      Merge shapes, adjust fills and text effects, align selections, and edit object geometry with live handles.
    </td>
    <td width="50%" valign="top">
      <a href="docs/assets/slidestrike-slide-sorter.png"><img src="docs/assets/slidestrike-slide-sorter.png" width="100%" alt="Slide Sorter grid displaying slide thumbnails and assigned transition names" /></a>
      <br/><strong>Slide Sorter &amp; transitions</strong><br/>
      Reorder multi-slide selections and review per-slide transitions (Fade, Push, Wipe, Morph, Cover, Split) at a glance.
    </td>
  </tr>
</table>

## Agents, CLI, and MCP

Every action in SlideStrike is a command with a stable ID, so people, scripts, and AI agents share the same verbs:

```powershell
.\deckcraft-cli.exe commands format.
.\deckcraft-cli.exe render --sample --all --scale 1 out\
.\deckcraft-cli.exe run --sample --cmd 'slide.new={"layout":"titleOnly","title":"Hello"}' --save hello.deckcraft
.\deckcraft-cli.exe mcp --automation-read-root .\work --automation-write-root .\work\out
```

See [`docs/mcp.md`](docs/mcp.md) and [`docs/control-protocol.md`](docs/control-protocol.md) for full MCP and localhost control-channel specifications.

## Development

<details>
<summary><strong>Workspace guide</strong> · 15 engine crates and 3 applications</summary>

| Package | What it does |
| --- | --- |
| [`apps/deckcraft`](apps/deckcraft) | Native desktop application (`slidestrike.exe`) built with `eframe`, `wgpu`, `egui`, `cpal` audio, and embedded Windows resources. |
| [`apps/deckcraft-cli`](apps/deckcraft-cli) | Headless CLI (`deckcraft-cli.exe`) for `render`, `render-transition`, `convert`, `info`, `run`, `commands`, `describe`, and stdio `mcp`. |
| [`apps/deckcraft-web`](apps/deckcraft-web) | Browser target (`WebGPU` with `WebGL2` fallback). |
| [`crates/geom`](crates/geom) & [`crates/color`](crates/color) | EMU/pt units, transforms, 180+ ECMA-376 preset shapes, boolean ops, and DrawingML colour transforms. |
| [`crates/model`](crates/model) & [`crates/fonts`](crates/fonts) | Presentation document graph, placeholder resolution, and metric-compatible Office font substitution. |
| [`crates/text`](crates/text), [`crates/anim`](crates/anim), [`crates/format`](crates/format), [`crates/media`](crates/media) | HarfRust text shaping and bidi, timeline/Morph/3-D transitions, `.deckcraft` ZIP+JSON storage, and pure-Rust audio/video decoding. |
| [`crates/render`](crates/render), [`crates/pptx`](crates/pptx), [`crates/ppt`](crates/ppt), [`crates/pdf`](crates/pdf) | `vello_cpu` rasterizer, `.pptx` round-trip reader/writer, legacy `.ppt`/`.pot`/`.pps` import, and `craft-pdf` (Krilla) searchable PDF export. |
| [`crates/engine`](crates/engine), [`crates/ui-egui`](crates/ui-egui), [`crates/mcp`](crates/mcp) | 320+ command registry, undo/AutoRecover/crash guard, 10-tab ribbon UI and 41 dialogs, and JSON-RPC 2.0 MCP server. |

For detailed architecture and Strike-specific adaptations, see [`PROJECT.md`](PROJECT.md), [`ADAPTATION.md`](ADAPTATION.md), [`docs/architecture.md`](docs/architecture.md), and [`ROADMAP.md`](ROADMAP.md).

</details>

<details>
<summary><strong>Build and verify on Windows</strong></summary>

Requires Rust `1.95+` with the `x86_64-pc-windows-msvc` target (MSVC toolchain and Windows SDK `rc.exe`). Optional bundled fonts come from [`storytold/craft-fonts`](https://github.com/storytold/craft-fonts) cloned beside this repo (`..\craft-fonts`); without it SlideStrike uses system fonts.

```powershell
cargo metadata --no-deps --format-version 1 | Out-Null
$env:DECKCRAFT_BUILD_CHANNEL = "stable"
$env:DECKCRAFT_REQUIRE_WINRES = "1"
$env:CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_RUSTFLAGS = "-C target-feature=+crt-static"
cargo build --release --locked -p deckcraft -p deckcraft-cli --target x86_64-pc-windows-msvc
.\target\x86_64-pc-windows-msvc\release\deckcraft-cli.exe --version
```

On Linux, building the GUI also requires ALSA development headers (`alsa-lib-devel` on Fedora, `libasound2-dev` on Debian/Ubuntu, `alsa-lib` on Arch).

</details>

## Releases, attribution, and license

Official Windows x64 portable builds are produced by [`.github/workflows/release-windows.yml`](.github/workflows/release-windows.yml) and published on [GitHub Releases](https://github.com/Gerbzz/SlideStrike/releases) alongside `SlideStrike-windows-x64.zip.sha256` and `build-manifest.json`. Report security issues privately via [`SECURITY.md`](SECURITY.md).

- **Upstream engine:** SlideStrike is built on [`storytold/deckcraft`](https://github.com/storytold/deckcraft) (`v0.20.0`, commit `cf4aeb02a34afd3d2a900f551ec5d454497c9920`). Upstream DeckCraft crates are dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option. Copyright (c) 2026 ArtCraft Team and the DeckCraft contributors.
- **Third-party notices & provenance:** Required notices live in [`NOTICE`](NOTICE); bundled fonts, icons, ICC profiles, and asset provenance are documented in [`ATTRIBUTION.md`](ATTRIBUTION.md) and [`ADAPTATION.md`](ADAPTATION.md). Upstream themes, layouts, shape geometry, and sample decks are original open-source work with no proprietary Microsoft or Adobe assets.
- **First-party brand marks:** Upstream ArtCraft trademarks (`docs/brand/`) and DeckCraft app icons were removed per upstream's brand policy. SlideStrike and PWDS brand marks (`assets/branding/`, `assets/app-icon/slidestrike-geometric*`) are separate first-party assets by ProWebDevSolutions (`@Gerbzz`) and are not relicensed under MIT/Apache-2.0.
