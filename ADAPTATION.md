# SlideStrike Adaptation Notes

SlideStrike is a branded desktop presentation app built on the [`storytold/deckcraft`](https://github.com/storytold/deckcraft) pure-Rust presentation engine.

## Upstream Baseline

- **Previous pinned base (`archive/pre-20261225`):** `storytold/deckcraft` `be14248577b92059eb2b8c0c9460cceffbc1f01d` (v0.5.0)
- **Current base (`upgrade/craft-20261225`):** `storytold/deckcraft` `cf4aeb02a34afd3d2a900f551ec5d454497c9920` (v0.20.0, **+3,444 commits ahead**)
- All four earlier targeted backports in `archive/pre-20261225` (CRLF paragraph normalization, distribution selection extent, animation deletion cleanup & trigger clearing, and iterative chained ID3 tag walking) are now included directly in upstream DeckCraft v0.20.0.

## First-Party Customizations & Hygiene

- **Removed upstream automation/marks:** `.github/workflows/*`, `AGENTS.md`, `CLAUDE.md`, `docs/brand/`, and ArtCraft `assets/app-icon/` icons were removed in the initial branch commit; `.gitattributes` (`* -text`) was restored.
- **Branding & identity:** `slidestrike` desktop binary (`apps/deckcraft/Cargo.toml`), `org.strike.slidestrike` app ID, `SlideStrike` window titles, About dialog, Backstage home/info views, MCP server title, Windows `VERSIONINFO` / `slidestrike-geometric.ico`, and web entry point. Original artwork is preserved in `assets/branding/`.
- **App data directories:** `%APPDATA%\SlideStrike` (Windows), `~/Library/Application Support/SlideStrike` (macOS), `~/.config/slidestrike` (Linux), with crash recovery under `SlideStrike\Recovery` / `slidestrike/recovery`.
- **Auto-updates disabled:** Upstream `craft-update` startup/manual checks and self-update helper are disabled in `apps/deckcraft/src/main.rs`, `crates/ui-egui/src/app.rs`, and `crates/ui-egui/src/dialogs/updates_ui.rs`.
- **Legacy `.sstrike` protection:** Native file writes refuse `.sstrike` destinations in `crates/engine/src/io.rs` so legacy archives cannot be overwritten. The standalone `.sstrike` prototype (`apps/slidestrike/`), `vendor/designcraft-page/`, and `fixtures/slidestrike/` are preserved byte-intact and excluded from the root workspace to avoid `apps/slidestrike`'s pinned `uuid = "=1.26.1"` conflicting with upstream DeckCraft's `uuid = "1.27.0"`. Re-connecting `file.importLegacy` via a pure `zip` reader without that version conflict is deferred to a focused follow-up PR.
- **Licensing:** Upstream DeckCraft source remains `MIT OR Apache-2.0`. First-party `license.workspace = true` is stripped from `apps/deckcraft/Cargo.toml`. SlideStrike and PWDS brand assets are separate marks and are not relicensed under MIT/Apache-2.0. Review transitive dependency notices (including MPL-2.0 dependencies pulled in via `craft-libs`/media) before redistributing binaries.
