# Menu and HUD redesign v1 — build spec

Approved by David 2026-11-11 ("massive improvement… go ahead and get that done; may need a tune-up later").
Mockups (915×412 phone landscape): `v1-title.jpg`, `v1-skirmish.jpg`, `v1-hud.jpg`, `v1-miner.jpg`, `v1-build.jpg`; current state in `before.jpg`.
Editable source with exact CSS (colours, sizes, inline SVG icons): `src/mock.html` in this folder. Reuse its CSS tokens and SVG icon symbols directly.

Scope: layout and look only. No new gameplay commands. Keep every existing `data-control-id` (tests and the control inventory depend on them); add new ids only for new elements.

## Look (shared tokens)
- Panels: `rgba(9,14,24,.80)`, 1px border `rgba(120,200,255,.22)`, radius 10px, light backdrop blur (drop blur on the low quality level).
- Accent cyan `#3fd8ff` (Terran / selection), orange `#ff9a2e` (primary action: Build, Start, active command), green HP, amber low HP, red alerts.
- Font: Inter (bundle a woff2 subset; system fallback). Uppercase bold for headings and big buttons.
- Icons: line icons from `src/mock.html` `<symbol>`s (attack, stop, hold, waypoints, set group, mine, return, salvage, build, base, pause, bell, x, play, flag, swords, gear, help, star, arrows, lock, unit, worker). Fable art thread offered faction-styled icons later; keep icons swappable (one sprite/registry).
- Touch targets stay ≥ 44×44 px, text ≥ 12 px except tiny captions under icons (10.5px; check HUD-02, raise to 12 if the test requires).

## Title screen (`title`)
- Background: the live 3D renderer on a demo scene (skirmish map, player base + a few units), camera slowly drifting/orbiting. Pause it when a menu covers it; fall back to a static image on the low quality level.
- Left gradient shade (dark → transparent at ~70% width).
- Logo top-left: game name (working title until the final name is picked) + small spaced subtitle.
- Three large buttons, 330×56: **Continue** (primary cyan, only when an autosave exists; subtitle = mode · map · play time), **Campaign** (subtitle "Training · Terran · Kesh"), **Skirmish** ("You vs 1 or 2 AI opponents"). Icon left, chevron right.
- Bottom-left row of 52×52 icon buttons with captions: Settings, Help, Credits. Version string bottom-right.
- Campaign select, mission select, briefing, results, pause, settings, save slots, credits, help, bug report: same visual language (header with back arrow 44×44 + uppercase title, panel cards, orange primary action bottom-right). No separate mockups; follow skirmish screen pattern.

## Skirmish setup (`skirmishSetup`)
- Header: back arrow + "SKIRMISH".
- Left card (300px): map preview (existing `drawMapPreview`) with numbered spawn markers, ‹ › arrows to change map, map name + "N players · size · ore fields".
- Right: one row per option, label column 104px + segmented control (all values visible, tap to pick): Your side (Terran / Kesh with faction dot), Opponents (1 AI / 2 AI), AI level (Easy/Normal/Hard; one row per AI when 2), Resources (Low/Normal/High), Start with (Pad only / Pad + force), Fog of war (On/Off).
- Orange START 220×50 bottom-right.

## In-game HUD (`inGame`)
- **Top-left resource bar:** ore (pink gem icon) · metal (ingot icon) · workers (worker icon) · units `n/64` (cap from data). Numbers tabular, 15px bold.
- **Top-centre:** game clock + speed chip (`inGame.speed`, tap cycles 0.5×/1×/2×).
- **Top-right:** alerts bell with unread badge (opens alert list / jumps to latest; replaces the Space stub on touch), Pause icon button (`inGame.pause`).
- Remove from HUD: Deselect button (moves into selection panel as ✕, keep id `inGame.deselect`), Lefty button (Settings only; keep the setting and mirroring).
- **Left edge:** control-group tiles 60×44 vertical (number + "4 tanks"/"2 workers"/"empty"; empty tiles dashed and dimmed; active group cyan outline). Show 1–4 (or 1–5 if height allows at 412px). Existing tap/long-press/double-tap behaviour stays. The Groups command button becomes "Set group" in the command grid.
- **Bottom-left:** minimap 140×140 (bigger than now).
- **Bottom-centre selection panel:**
  - Multi: count + "SELECTED", portrait tiles 56×62 (unit render thumbnail + HP bar), ✕ deselect. Tap portrait narrows selection (HUD-04). Overflow: show first N + "+12".
  - Single unit: 64px portrait, name, role, HP bar, status line (e.g. "Mining · pink ore field", "18/30 ore") with cargo bar. Same for structures (HP, research/pack state).
  - Portraits: render thumbnails from the unit models (offline renders into an atlas, or one-off render at load).
- **Right command grid:** 2 columns of 60×56 icon+caption buttons above the dock; shows only commands valid for the current selection (instead of 12 always-visible, mostly disabled buttons):
  - combat units: Attack (attack-move), Stop, Hold, Waypoints (queue), Set group
  - miner: Mine, Stop, Return, Salvage, Set group
  - hauler/tug: Assign/Haul, Stop, Salvage, Set group
  - mixed selection: union of shared commands
  - nothing selected: grid hidden
  - Armed/toggle state (attack-move armed, queue on) = orange outline.
  - HUD-01 says command buttons are disabled with no selection; update the requirement/test to "hidden or disabled".
- **Bottom-right dock:** big orange BUILD 126×68 (`inGame.buildMenu`) + Base 60×68 (`inGame.base`). Always visible.
- **In-world worker labels** (also on David's earlier list): small floating tags over workers ("Mining 18/30", "Hauler · to pad"), shown when selected or zoomed in.
- Left-handed mode mirrors: command grid + dock to the left, groups + minimap to the right.

## Build drawer (`inGame.buildMenu`)
- Right-side drawer ~470px wide, full height, map stays visible on the left (replaces bottom sheet on phone).
- Header: "ORBITAL DROP", pad picker dropdown ("Land at: Pad 1"), close ✕.
- Tabs: Units / Structures / Research (move research from Base panel here or link to it).
- 3-column cards: picture, name, ore + metal cost with icons, time. Queued count badge (×2). Locked/unaffordable cards dimmed with reason chip ("Research Heavy Armor", "Need 60 more metal").
- Bottom queue strip: thumbnails with progress bar and ✕ (cancel = full refund), ETA text.
- Base panel: same drawer style.

## Tests
- Keep HUD-02 overlap/size check passing at 915×412, 1280×800, 1920×1080.
- Update screens.spec screenshots; add title/skirmish shots.
