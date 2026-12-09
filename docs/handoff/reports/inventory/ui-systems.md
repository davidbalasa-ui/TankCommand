# TankCommand inventory: UI, systems, platform/release, tests, unmerged branch, issues
Read-only catalog, 2026-12-09. Repo /home/user/TankCommand, main checked out. Status words: Built+live / partial / stub / off-by-config / missing. Anything not read line by line is marked "unverified".

## 0. Editions (src/assets/edition.ts)
- Edition = 'classic' | 'fun'. Chosen by `?edition=fun|classic` (stored in localStorage `tc.edition`), default classic (edition.ts:15-31). On main there is NO in-game switch (Android cannot pass a URL query => Fun unreachable in app; shell-release audit #14).
- What main's Fun edition changes: asset swap (`X.fun` files replace `X`, edition.ts:34-55), ground palette (render/groundPalette.ts:46), renderer fun flags (render/renderer.ts:3330), effects, intro film (ui/introFilm.ts:21-45, public/film/opening-fun.mp4).
- What main's Fun edition does NOT change: all UI text. `FACTION_NAMES = {human:'Terran Coalition', alien:'Arcadians'}` is hard-coded (src/ui/screens.ts:40) so Fun menus still say Terran (ui audit #31). Music always Terran theme (shell audit #9).

## 1. UI screens (main). ScreenIds in src/ui/router.ts:4-21; transition table router.ts:349-367
| Item | What it does | Where | Status / edition-aware / stubs |
|---|---|---|---|
| Title / main menu | Logo, live 3D battle backdrop, embers; buttons Continue (latest autosave, hidden if none), Campaign, Skirmish; small icon row Load, Settings, Help, Credits, Intro; version label | screens.ts:158-295; titleBattle.ts | Built+live. Not edition-aware text (Campaign subtitle uses FACTION_NAMES). No Quick battle on main |
| Title battle backdrop | Real sim skirmish behind title: Arcadian raiders vs Terran pad, endless waves, unsaved | src/titleBattle.ts:1-137 | Built+live (skipped under webdriver unless localStorage `tc.titleBackdrop`) |
| Intro film | Plays once per device on first launch and from title Intro button; skippable; per-edition mp4 | ui/introFilm.ts:1-108; public/film/ | Built+live; edition-aware (only edition-aware UI piece). Android Back doesn't skip (shell #20) |
| Campaign select | Cards: Training, Terran Coalition, Arcadians; difficulty segment (Easy/Normal/Hard) with plain-words note; Back | screens.ts:297-345 | Built+live. Faction names fixed (not edition-aware) |
| Mission select | List per campaign, order number, state (done tick / Locked / "(full game)"); full-game missions route to Unlock screen | screens.ts:347-397 | Built+live. No medals or best times on main |
| Mission briefing | Title, story text, objectives (required/optional), difficulty line, map preview, Start | screens.ts:399-448; ui/mapPreview.ts:1-41 | Built+live |
| Skirmish setup (+ difficulty picker) | Faction, AI difficulty Easy/Normal/Hard, map picker with preview and start markers, AI count, start resources Low/Normal/High, start mode Pad only/Pad+force, fog On/Off; locked maps -> Unlock | screens.ts:450-677; sim/skirmishSetup.ts | Built+live. No skirmish records on main |
| Loading | Veil "Loading battlefield..." until models ready | screens.ts:679-687, 851-855 | Built+live; can hang (ui #29) |
| In-game HUD | Resource bar, minimap, objective line, selection panel, command bar (Attack, Mine, Haul, Stop, Hold, Waypoints, Upgrade, Launch/Recall), group tiles, select-mode button, placement bar, Pause | ui/hud.ts:300-626, 457-494; ui/input.ts | Built+live. Mine and Haul buttons do nothing on main (ui #3). No Build button on main: Build opens only by tapping the landing pad (ui #1). Portrait shows "Turn your phone sideways" (screens.ts:707) |
| Build drawer | Bottom strip, Units/Structures tabs, cards with ore/metal price; locked card = tap to research | ui/buildDrawer.ts:1-360 | Built+live (rebuilt under finger on resource change, ui #8) |
| Queue strip | Top tiles for drop orders and kits awaiting placement; tap cancels with refund + 3 s Undo | ui/queueStrip.ts:1-213 | Built+live (shows price not time left on main, ui #25) |
| Base panel | Research tree nodes, upgrades, Pack up / Dismantle for a tapped building | ui/basePanel.ts:1-283 | Built+live (does not name the building; one-tap destructive, ui #9) |
| Alerts | Toast + chip + edge flash: underAttack, unitLost, structureLost, padLost, depositEmpty, researchDone, dropArrived, objectiveUpdated, notEnoughResources | ui/alerts.ts:1-447 | Built+live (false alarms, ui #5) |
| Pause menu | Resume, game speed Slow/Normal/Fast, Objectives, Help, Save game, Load game, Settings, Report bug, Restart (confirm), Quit to title (Save & quit / Quit without saving) | screens.ts:900-1090 | Built+live. Save and Load open the same screen (ui #30) |
| Settings | Master/music/effects volume, camera sensitivity, edge-scroll (desktop), Graphics quality auto/low/medium/high, health bars, text size, colour-blind, haptics, left-handed, fog, FPS, Rebind keys, Export save, Import save, Restore purchases, Privacy link, Cloud save sign-in (Android) | ui/settingsScreen.ts:1-309 | Built+live. NO edition switch on main. Some dead/misleading controls (ui #35). Export does nothing useful on Android (shell #5) |
| Save / Load slots | Numbered slots: Save (overwrite confirm), Load, Delete (confirm); states Empty/Corrupt/Incompatible | ui/saveSlots.ts:1-233 | Built+live on web. Android: saves fail (shell #1) |
| Help | Cards: Camera, Units, Orders, Base, Ore and metal, Research, Air and sight | screens.ts:1094-1156 | Built+live (static text). This is the only tutorial-style text besides training missions |
| Objectives | Overlay listing mission objectives with tick marks | screens.ts:1158-1180 | Built+live |
| Results / debrief | Win/lose heading, mission title or reason, difficulty, epilogue, stats counters, buttons Mission list, Next mission, Retry, Play again, Title | screens.ts:1182-1286 | Built+live but flat (ui #37); can be skipped for good (ui #12). No medals/records on main |
| Credits | Renders CREDITS.md | screens.ts:111-146, 1288-1323 | Built+live |
| Bug report | Description box, include-save checkbox, log preview, Send, Save to device | ui/bugReport.ts:1-126; platform/bugReportSender.ts | Built+live on web; server needs env vars (see 3). Include-save never reaches dev; Android Save-to-device useless (shell #4,#5) |
| Unlock / purchase | "Full game" screen: bullet list, Play price, Buy full game, Restore purchases | ui/unlockScreen.ts:1-127; platform/purchases.ts | Built+live in code; Android-only purchase (web shows "Available in the Android app"); product not created yet (manual step) |
| Recovery | Shown after a freeze: Resume, Load autosave, Send bug report & return to menu | screens.ts:1331-1345; platform/watchdog.ts | Built+live (explains nothing, ui #38) |
| Privacy | Opens public/privacy.html from Settings | platform/links.ts:1-20; settingsScreen.ts:270 | Built+live but page has placeholder (see 3) |
| FPS meter | Optional overlay | ui/fpsMeter.ts | Built+live |
| Controls registry | Control ids used by tests (tests/controls.inventory.json, 153 ids) | ui/controls.ts | Built+live |
Explicit checks on main: main menu YES; campaign select YES; briefing YES; results/debrief YES; skirmish setup YES; difficulty picker YES (campaign + skirmish); training list YES (Training card -> mission list, 5 lessons); settings YES; save/load YES; pause YES; **unit glossary/encyclopedia MISSING**; credits YES; unlock/purchase YES; privacy YES (link only); bug report YES; tutorial hints: PARTIAL (one-time select-gesture hint hud.ts:604, Help screen, 5 training missions); **medals/records MISSING on main** (branch adds); **edition switch MISSING on main** (URL only; branch adds).
Stubs: no "coming soon" strings found in src/ui. src/ui/inputTuning.ts constants all carry "placeholder until Stage 0" comments (live values, placeholder labels). ai/aiData.ts and sim/tuning.ts same.

## 2. Game systems (main)
### src/sim (one row per file; all Built+live unless noted)
| File | Implements |
|---|---|
| world.ts (1822 lines) | Core step: command application, unit steering/targeting/firing, projectiles, splash, death cleanup, patrol, attack-move |
| types.ts, commands.ts, constants.ts, index.ts, loop.ts, rng.ts | Types, zod command schema (move, attack, stop, hold, mine, assign, upgrade...), tick constant, fixed-tick loop, seeded RNG |
| economy.ts | Ore/metal, deposits, canisters, salvage, side stats |
| workers.ts | Miner/hauler jobs, canister raids, metal haul |
| drops.ts | Orbital drop queue, delivery, unit cap, pad kits (one delivery at a time per side on main) |
| pad.ts | Landing pad layout and traffic lanes |
| spawn.ts, unpack.ts | Unit/structure creation; structure kits drive out and unpack |
| structures.ts | Structure combat, sell, rubble |
| research.ts | Research tree, queue, `convertResearchIds` legacy mapping |
| upgrades.ts | Per-unit upgrades fireRate / armor / stealth (per unit, not side-wide) |
| air.ts | Aircraft modes (parked/flying/returning), fuel, airbase slots |
| vision.ts | Fog (0/1/2), stealth hide-from-view, sight |
| diplomacy.ts | Sides, relations (ally/neutral/hostile), `diplomacy.set`, MAX_SIDES 8. IMPLEMENTED: used by campaign missions (`"relations"` in alien_01..07 etc.) |
| triggers.ts, missionSchema.ts | Mission triggers/objectives/scripted spawns, win/lose; `aiOrder.mode` ignored (sim #41) |
| match.ts | Win/lose/stranded detection |
| map.ts, pathfinding.ts, obstacles.ts, avoidance.ts, motion.ts | Map gen (seed+features, water, ridges), flow-area paths, obstacle views, traffic avoidance, tracked/hover motion |
| repair.ts | Repair vehicles heal friendlies |
| weaponCycle.ts | Burst/reload cycle, arcing weapons, armor damage |
| skirmishSetup.ts | Builds a skirmish world from the setup screen |
| tuning.ts | All numeric constants, all "placeholder until Stage 0" |
### src/ai, src/game
| File | Implements |
|---|---|
| ai/ai.ts (923) | Per-side AI: economy build order, army groups, attack waves, difficulty traits |
| ai/aiData.ts | Easy/Normal/Hard data; no resource bonus; all placeholder numbers |
| ai/driver.ts | Ticks AIs, commands go through validated command path |
| game/api.ts | GameApi interface used by UI |
| game/services.ts (704) | Match start/stop, save/load, autosave, bug report, purchases glue |
| game/speed.ts | Slow/Normal/Fast sim speed |
### Referenced in data but not (fully) implemented on main
- Stealth: upgrade exists (types.ts:11, vision.ts:111-156) but only hides from view; guns/towers ignore it (sim #7).
- Fog gating of fire: not implemented on main (units/towers shoot into fog, world.ts:724-757, structures.ts:274-300).
- Diplomacy: implemented (not missing); `diplomacy.set` not bound to issuer (sim #34); forgiveness restores default not mission override (#39).
- Upgrades: implemented per unit; no side-wide upgrades (idea only).
- `aiOrder.mode` 'defend' behaves as 'attack' (triggers.ts:270-278), unused by current data.
- Accuracy stat effectively inert (MAX_AIM_ERROR 0.35, tuning.ts:22). Two factions share one ground stat sheet (sim #45). Dead/half-built pieces listed in sim audit #46.
- Veterancy, wreck loot, group pace, Hold Fire: not on main (ideas in audit).
### Audit headline defects (audit-2026-12-08) and status
sim.md (score 5/10). Main still has all; branch column from commit 02c37c6 message + tests/unit/simFixes.test.ts:
| # | Defect | Main | Branch fixes? |
|---|---|---|---|
| 1 | Aircraft fire only along spawn heading | present | yes (hull-aimed guns, strafing) |
| 2 | 3rd miner on one deposit stops mining | present (DEPOSIT_REACH=2) | yes (3 dig slots; tuning DEPOSIT_REACH still 2) |
| 3 | Workers with a job ignore move/stop/hold | present | yes (job paused, resumes unless hold) |
| 4 | Miners never self-start / move on | present | yes |
| 5 | 2nd landing pad adds no production | present | yes (per-pad lines) |
| 6 | Attack order hunts nearest enemy map-wide | present | yes |
| 7 | Fog/stealth don't affect who is shot | present | yes (canPerceiveUnit gating) |
| 8 | Recalled aircraft crash if given any order | present | yes |
| 9 | Orders to parked aircraft discarded; attack-move stalls at structures | present | yes |
| 10 | Idle units shelled from beyond range stand still | present | yes (lastAttackerId, attack-move toward) |
| 11 | Loading save grants Hover Drive | present | yes |
| 12 | Artillery direct-fire only | present | yes (arcing ignores LOS) |
| 13 | Accuracy stat inert | present (MAX_AIM_ERROR 0.35) | appears NOT fixed (value unchanged on branch; veterancy adds aim bonus) |
| 14-16,17 | Mission raiders die at 60 s; lost-home re-home; air slot overbuy; pad kit anywhere | present | yes |
| 18 | Bombers/saucers cannot hit moving | present | yes (fire on the move) |
| 21 | Economy lock w/o match end | present | unverified |
| 22 | Sell/salvage ignore damage | present | unverified (not in commit list) |

ui.md (score 5/10) headlines: 1 no Build button; 2 enemy tap near own unit selects own unit; 3 Mine/Haul dead; 4 pinch zoom jump; 5 alert line false alarms; 6 modes never clear; 7 tapping own building deselects; 8 panels rebuilt under finger; 9 destructive one-tap + unnamed Base panel; 10 no order feedback. Others: results skippable (#12), Fun menus say Terran (#31), Save/Load same screen (#30), first launch 5 taps (#36).
Branch: Build button added (hud.ts:596), Mine/Haul removed in favour of tapping ore/metal sites (hud.ts:527 comment), enemy taps attack, armed modes clear, drawers update in place, confirms, order feedback (ui/orderFx.ts), queue tiles show time left, Save/Load merged into one pause entry, Fun text via ui/editionText.ts, Quick battle, results screen (ui/results.ts). Not verified on device.

shell-release.md (score 6/10) headlines: 1 Android saves never written (kv.ts missing recursive); 2 not full screen; 3 privacy page placeholder + no developer name (Play blocker); 4 "Include save" never reaches dev but says sent; 5 Android export/save-to-device do nothing but say worked; 6 control groups carry over; 7 portrait on tablets/foldables (needs appCategory=game); 8 paying player can be re-locked; pending payment unlocks only after restart; 9 music always Terran; 10 bug-report endpoint anonymous posting under owner token. Others: version 0.1.0; Fun edition unreachable on Android; backup claims untrue; imported save bypasses purchase lock; Android workflow doesn't depend on CI.
Main today: #1 still present (no `recursive` in src/platform/kv.ts); #2 present (no SystemBars in capacitor.config.ts); #3 present (privacy.html:109 "[contact email]"); #7 present (no appCategory in AndroidManifest); #12 version still 0.1.0.
Branch: #1 fixed (kv.ts:192 recursive:true, plus temp-file write, two progress copies); #2 fixed (capacitor.config.ts SystemBars, MainActivity +33 lines); #7 fixed (appCategory="game"); #12 fixed (package.json 1.0.0); #4,#5,#10 addressed (compressed save, playerFiles.ts to Documents/TankCommand, no @mentions, overall rate cap); #6 fixed (groups cleared); #8 addressed (Play never relocks on empty answer, recheck on resume); **#3 NOT fixed: branch privacy.html:109 still "[contact email]"**.

## 3. Platform / release
| Item | What | Where | Status |
|---|---|---|---|
| Saves | Envelope+checksum, 3 rotating autosaves, slots, import/export, migration | platform/saves.ts:1-319; kv.ts (web localStorage / native Filesystem) | Built+live on web; Android broken on main (no recursive/mkdir) |
| Campaign progress | Per-mission done, difficulty | platform/progress.ts:1-169 | Built+live; single copy, non-atomic on main; Android write errors swallowed |
| Cloud saves | Play Games Saved Games, merge progress | platform/cloudProgress.ts; android/.../PlayGamesPlugin.java | Off-by-config: needs repo variable `PLAY_GAMES_APP_ID` (android.yml:57,71-74) |
| Purchases / unlock | Non-consumable `full_game_unlock` via @capgo/native-purchases; free = training + first 5 missions per campaign + 2 skirmish maps (Cinder Basin, Lakeside Crossing) | platform/purchases.ts:1-267; data/fullGame.ts:17-21 | Built, off pending Play Console product. Web: whole game free (owner decision pending) |
| Haptics | @capacitor/haptics wrapper | platform/haptics.ts | Built+live (haptic on every alert, shell #30) |
| Settings | Persisted settings | platform/settings.ts | Built+live (not in Android backup despite comments, shell #17) |
| Lifecycle | App pause/resume, back button | platform/lifecycle.ts | Built+live |
| Watchdog | Freeze detection -> Recovery screen | platform/watchdog.ts | Built+live (uncaught sim errors can't reach it, shell #31) |
| Bug report client | POST to /api/bug-report, falls back to device file | platform/bugReportSender.ts; logBuffer.ts | Built; server off until env vars set |
| appInfo/links | Version from package.json; privacy URL | platform/appInfo.ts, links.ts | Built+live; version 0.1.0 on main |
| Android project | Capacitor 8.5, appId com.davidbalasa.tankcommand, versionCode = major*10000+minor*100+patch from package.json, signing from 4 env secrets | android/app/build.gradle:6-73; capacitor.config.ts | Built; main = 0.1.0 (code 100), no immersive mode, template leftover tests (ExampleUnitTest) still present |
| CI | ci.yml: npm ci, `npm run ci` (lint, typecheck, vitest, credits:check, coverage:req, build), playwright chromium, `test:e2e` | .github/workflows/ci.yml:1-23 | Built+live |
| Android workflow | On push to main / PRs touching android: build web, cap sync, debug APK + release AAB artifacts; AAB unsigned unless 4 secrets set; summary reports Play Games on/off | .github/workflows/android.yml | Built+live; not gated on CI (shell #34) |
| API | Single endpoint api/bug-report.ts (267 lines): creates GitHub issue labelled bug-report, in-memory rate limit, 503 if env missing | api/bug-report.ts; vercel.json (buildCommand npm run build, dist) | Built, off pending `GITHUB_TOKEN` + `GITHUB_REPO` in Vercel |
| public/ | manifest.webmanifest (name TankCommand, fullscreen, landscape, 3 icons), sw.js (self-destruct: clears old caches, no offline), privacy.html, icons (apple-touch, favicon, 192, 512, maskable), fonts, film, assets, CREDITS.md | public/ | Built; privacy.html has placeholder |
| store/ | icon-512, feature-graphic, 4 screenshots (battle, build menu, briefing, skirmish setup) | store/ | Built (screenshots from older UI; unverified currency) |
| Store listing | Draft short/full description, 115 lines | docs/store-listing.md | Draft; "store name is not final", working name TankCommand; faction names also marked not final |
| Release checklist | docs/play-release.md sections 1-9 | docs/play-release.md | Doc complete |
### Placeholders found
- public/privacy.html:109 `[contact email]`, no developer name (also on branch).
- Store name not final (docs/store-listing.md:3, play-release.md:4); final faction names not decided.
- `src/ui/inputTuning.ts`, `ai/aiData.ts`, `sim/tuning.ts`: "placeholder until Stage 0" values.
- data files named `*.placeholder.json` (units, structures, research, maps) are the live data.
### Manual owner steps (exact; from docs/play-release.md and shell audit section 4)
1. Play developer account, identity verification, payments profile.
2. Create upload keystore (`keytool -genkeypair ... -alias upload`), back it up; add GitHub secrets ANDROID_KEYSTORE_BASE64, ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS, ANDROID_KEY_PASSWORD (AAB is unsigned without all four).
3. Create app in Play Console (Game, Free), accept Play App Signing, upload first signed AAB to internal testing.
4. Create and activate in-app product id `full_game_unlock`, set price; add License testers.
5. Closed test: 12 testers opted in for 14 consecutive days, then apply for production.
6. Supply contact email and developer name for public/privacy.html; redeploy web.
7. Fill Data safety, IARC content rating, target audience (13+), ads=No, store listing (descriptions, 512 icon, 1024x500 feature graphic, screenshots); decide final store name and faction names.
8. Real-phone test: saving, Continue, back button, full screen, purchase with licence tester, restore after reinstall.
9. Decide whether web version stays fully unlocked.
10. Optional: Play Games Services project (Saved games on, two Android credentials with SHA-1s, testers, publish) then set repo variable PLAY_GAMES_APP_ID; Vercel env GITHUB_TOKEN (fine-grained, Issues rw) and GITHUB_REPO, redeploy; prefer a private repo for reports.
Code-side items before release (shell audit): saves recursive:true, immersive mode, appCategory, privacy text, version 1.0.0, Android export/bug-report file, bug-report hardening. All except privacy text are on the unmerged branch only.

## 4. Tests
- tests/unit: 67 files `*.test.ts` (plus helpers aiHelpers.ts, simHelpers.ts, campaignBot.ts, yieldBetweenTests.setup.ts), approx 336 `it(` call sites (static grep; parameterised tests multiply). vitest.config.ts includes tests/unit/**.
- tests/e2e (Playwright): 21 spec files + helpers.ts, approx 91 `test(` call sites; projects phone 915x412 touch, tablet 1280x800, desktop (config), workers 1, VITE_TEST_HOOK=1 build + vite preview on :4173.
- tests/soak: 2 files (ai.soak.test.ts, missionSeeds.soak.test.ts), run by `npm run ai:soak` with vitest.soak.config.ts. NOT in CI.
- tests/controls.inventory.json: 153 control ids.
- CI (.github/workflows/ci.yml) on ubuntu, node 22: `npm run ci` (lint, typecheck for app and sim, vitest unit, credits:check, coverage:req, build) then Playwright chromium install and `npm run test:e2e`, report upload. Soak and android build are separate (android.yml). I did not run any tests.
- /mnt/project-files/audit-2026-12-08/e2e-status.md (full contents): "e2e status (int/front worktree); Run: PW_BASE_URL=http://127.0.0.1:4191 with own vite preview on 4191 after VITE_TEST_HOOK=1 npx vite build; phone: screens.spec.ts PASS 16/16". Only one spec file reported, on a worktree (not main); the other 20 specs and tablet/desktop projects have no recorded status.

## 5. Unmerged branch origin/claude/project-thread-29n5hh
53 commits ahead of main, 177 files, +26,279/-4,254. Built, not live (not merged to main, so not deployed). Not built or run by me: correctness unverified. Contains 4 commits explicitly labelled WIP/unverified.
WIP markers (git log):
- cd66bbd, 43b1374, e9a50af "WIP, cut off by usage limit: unverified, may not typecheck" (cd66bbd: ai/ai.ts +693, aiData, unit/map/research/structure data, soak test; 43b1374: missions alien_19, human_17, training_3, campaignBot; e9a50af: hud.ts/textLimits.ts 3-line tweak)
- 6eb853b "WIP (session cut off): AI and unit data changes in progress, unverified" (ai.ts, aiData.ts, units.placeholder.json)
- Later commits (3263c95 "AI uses aircraft and artillery...", merge fd784f3, 4609060 Playwright PW_BASE_URL) sit on top; whether they resolved the WIP typecheck risk is unverified.
Grouped contents:
- Sim (02c37c6, f88a850, 7c0b297, 4972599, e398f3c): aircraft guns/strafing/orders/fuel/rehoming/slots; 3 dig slots; miners self-start; worker orders pause jobs; per-pad production; attack-order end; fog+stealth targeting; arcing artillery over ridges; under-fire retaliation + underAttack alert; veterancy rank 0-3; Hover Drive load fix; pad kits only on explored ground near holdings; haulers rebalance after delivery; 25 new tests (simFixes.test.ts, 543 lines).
- UI (04f5602, 86fbda7, 3e9f1a4, 1d5e3bf, 36449ff, 2e06b80, aa18d13, 3792790, 9f3c8fc, a26ebd5, b9e0f95, 07a090c): Build button, enemy tap = attack, pinch/cancel fixes, armed modes clear, in-place drawer updates, confirms, order feedback, mission clock, message queue, results screen with medal/stars, Quick battle on title, edition switch in Settings (new ui/editionText.ts re-words Terran to Xylos in Fun), medals and skirmish records (platform/medals.ts, skirmishRecords.ts), per-pad queue lines with wait times, rank and under-fire on unit panel, queue tiles show time left, Save/Load merged, alerts fixes (no false losses, base hits not swallowed, plain refusal reasons), title icon row no longer covers Skirmish.
- Render/audio (c874aff, 8bd6da5, b6754ac, e77d8ad, 7333bd7, 15b7f00, f017697): wired combat sound and scheduled music, shake, hit flash, kill moment, slow-motion final kill; fog easing, pooled ribbons, merged static meshes, no MSAA at 2x DPR; Fun emblem and boot splash. renderer.ts +1066, audio.ts +745.
- Shell/platform (e5e4b47, 6c204ab, bdb85b2, 5f20e78, 05646be, 37a5ff3, 34d864c): Android full screen (SystemBars hidden), appCategory game, version 1.0.0, saves created with folder + temp-file write, progress kept in 2 copies, Play never relocks, recheck on resume, export/bug-report files to Documents/TankCommand and say where, bug report save compressed + truthful result + no mentions + overall rate cap, checksum before migration, back during loading/intro, FileProvider limited to cache, template example tests removed, android build runs checks first, play-release.md "what only David can do" at top + real-phone test list.
- Campaign (251adb4, 89aaeca, d70bf18, 49d012c): all 44 campaign missions + 5 training reworked (debriefs, reactive radio, un-mirrored Arcadian missions, growing counter-attacks, Discs Overhead and Vesper Falls tuning), campaign difficulty persistence fix; tools/missions/build.py +2445.
- AI/balance (3263c95, d70bf18, cd66bbd, 6eb853b, f88a850): AI uses aircraft and artillery, all-in with no income, buys Hauler first, keeps attack groups moving, Shard spires hold, four-start maps leaner, units/research/structure data retuned, soak tests extended.
- Input: b332e88 desktop arrow-key pan (A arms Attack).
Still unfixed on the branch: privacy.html [contact email]; DEPOSIT_REACH and MAX_AIM_ERROR unchanged; privacy/store-name/faction-name decisions; sell/salvage damage refund and economy-lock (sim #21,#22) unverified.

## 6. Open GitHub issues (davidbalasa-ui/tankcommand, REST, state=open)
| # | Type | Title |
|---|---|---|
| 40 | issue | critique Xylos terrifying variants (round 6t) |
| 39 | issue | critique Xylos round 6 (movement + both views, 10/10 pass) |
| 38 | issue | critique Xylos round 6 (movement + both views, 10/10 pass) |
| 37 | issue | Gemini: critique Xylos round 5 (energy build-up with purpose) |
| 36 | issue | Astra: critique Xylos round 5 (energy build-up with purpose) |
| 35 | issue | Gemini: second critique of 4 Xylos units (ready to show David?) |
| 34 | issue | Astra: second critique of 4 Xylos units (ready to show David?) |
| 33 | issue | Gemini: critique 4 Xylos units and firing animations before David sees them |
| 32 | issue | Astra: critique 4 Xylos units and firing animations before David sees them |
| 31 | issue | Gemini: full-scale fun and polish analysis of TankCommand (David's ask) |
| 30 | issue | Astra: full-scale fun and polish analysis of TankCommand (David's ask) |
| 22 | issue | Astra playtest: play TankCommand and give gameplay feedback |
| 20 | issue | Playtest: play TankCommand and report bugs + feedback (phone/touch focus) |
| 3 | PR | WP-10 (DeepSeek): pause, speed, saves, settings, audio, alerts, bug report |
Bodies not read. Note: the "Include save" bug-report endpoint (play-release.md section 9) would put reports in whichever repo GITHUB_REPO names; no `bug-report` labelled issues seen among the open ones.

## 7. Gaps (missing, stubbed, switched off, waiting on owner)
Screens/UI
- Unit glossary / encyclopedia: missing everywhere (branch too, unverified).
- Edition switch in Settings, medals, skirmish records, Quick battle, edition-aware text (Xylos), results rework, Build button: exist only on unmerged branch.
- Fun edition UI text says Terran on main; Fun unreachable inside Android app on main.
- Main: Mine and Haul buttons dead; no Build button; Save/Load duplicate entries; modes stay armed.
- Tutorial: only Help cards, 5 training missions, one-time select hint; no first-run nudge to Training.
Systems (on main)
- Aircraft only fire along spawn heading; miner 3+ stalls; worker orders ignored; single production line; fog/stealth don't gate fire; artillery needs LOS; accuracy stat inert; economy lock; sell/salvage ignore damage; `aiOrder.mode` ignored; hold-fire stance absent.
- Tuning/AI data all "placeholder until Stage 0".
Platform/release
- Android saving broken on main; not immersive; portrait on tablets; version 0.1.0 (all fixed on branch only).
- privacy.html `[contact email]` and no developer name (Play blocker; unfixed on both).
- Store name and faction names not final; store screenshots may predate UI changes (unverified).
- Off pending owner: signing keystore + 4 secrets; Play Console app + first AAB; in-app product `full_game_unlock`; licence testers; closed test (12 testers x 14 days); Data safety, content rating, audience, listing; Play Games project id (PLAY_GAMES_APP_ID) => cloud saves OFF; Vercel GITHUB_TOKEN/GITHUB_REPO => bug-report Send returns 503; decision whether web stays fully free; real-device test of everything Android (no device test recorded in docs/progress.md per audit).
- No service worker/offline (intentional; sw.js only self-destructs).
- Android workflow not gated on CI; soak tests not in CI; e2e status known only for screens.spec.ts phone (16/16) on a worktree.
- Branch is 53 commits unmerged with 4 WIP "may not typecheck" commits; merge/verify pending. 13 open issues + 1 PR open (mostly art critique tasks).
