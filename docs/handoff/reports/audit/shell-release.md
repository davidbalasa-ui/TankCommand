# TankCommand audit: app shell, platform, release readiness

Scope: `src/*.ts`, `src/game/`, `src/platform/`, `src/testhook/`, `src/data/fullGame.ts`, `api/bug-report.ts`, `public/` (sw.js, manifest, privacy.html), `capacitor.config.ts`, `android/`, `.github/workflows/`, `vercel.json`, `vite.config.ts`, `docs/play-release.md`, `docs/store-listing.md`.

Method: every file in scope was read in full. Nothing in the project was edited, built or tested. Two things were checked outside the project files: the Capacitor and purchase plugin sources in `node_modules` (to confirm plugin behaviour), and one scratch script in `/tmp/audit/scratch/size.ts` that measured the size of an encoded save (64 KB at match start, 73 to 89 KB after six minutes).

## 1. Score: 6 / 10

The purchase flow, save format and autosave rotation are carefully built and well tested on the web, but the Android build has not been proven on a device: saves very likely fail there, the game is not immersive, and several Android-only paths (export, bug-report file) do nothing while reporting success.

Evidence that moved it up from 5: checksummed saves with three rotating autosaves and match ids; a purchase service that only changes the unlock on a real answer from Play; a plugin that rejects failed purchase queries instead of returning "nothing owned"; the test hook compiled out of production builds; no service-worker caching at all.

## 2. Issues, ranked by how much a player would notice

### TOP 10

**1. TOP 10. Android: nothing is ever saved (saves, autosaves, campaign progress). HIGH, BUG.**
- Where: `src/platform/kv.ts:132-144` (`NativeKvStore.set`), `src/game/services.ts:478-483` (bug-report file), `src/app.ts:552,565` (errors swallowed).
- What: `Filesystem.writeFile` is called with `path: saves/<key>.json` and no `recursive: true`, and nothing in `src` ever calls `mkdir`. On a fresh install `files/saves/` does not exist. The plugin (`@capacitor/filesystem` 8.1.5) passes `createFileRecursive = false`, and its own error text for this case is "Missing parent directory – possibly recursive=false was passed".
- How it shows: every manual save and Save & quit fails with "Save failed: ..."; autosaves fail silently (`services.ts:643-647` only records storage-full); campaign progress is written with `.catch(() => undefined)`, so a won mission is forgotten at the next launch. `bug-reports/` has the same problem.
- Confidence: high from reading the plugin, but not run on a device. `docs/progress.md` has no record of a device test of saving.
- Fix: add `recursive: true` to both `writeFile` calls. Then verify on a phone: win training 1, kill the app, reopen.

**2. TOP 10. Android: the game is not full screen; status and navigation bars stay over the battlefield. HIGH, BUG/FEEL.**
- Where: `capacitor.config.ts:1-17`, `android/.../MainActivity.java:7-14`, `src/ui/screens.ts:27-37,699`.
- What: the only full-screen code is the web Fullscreen API. Capacitor's `BridgeWebChromeClient.onShowCustomView` immediately calls `onCustomViewHidden()`, so `requestFullscreen` does nothing in the app. `MainActivity` has no insets code and the config does not set `SystemBars.hidden`. With target SDK 36 edge-to-edge is enforced, so the bars are drawn over the HUD.
- Fix: `plugins: { SystemBars: { hidden: true } }` in `capacitor.config.ts` (Capacitor 8 supports it), or `WindowInsetsControllerCompat.hide(systemBars())` with `BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE` in `MainActivity`, re-applied in `onWindowFocusChanged`.

**3. TOP 10. Privacy policy ships with a placeholder and no developer name. HIGH, BUG (Play blocker).**
- Where: `public/privacy.html:109` ("Questions or requests about privacy: [contact email]").
- What: this is the page Play Console links to and the game opens from Settings. Play requires a contact and the developer's name in the policy. The page names neither.
- Also: line 100 lists permissions but omits vibration (the haptics plugin adds `VIBRATE`); line 72 says settings come back from Android backup, which is not true (see issue 17).
- Fix: owner supplies the email and name; add the vibration line.

**4. TOP 10. "Include save file" never reaches the developer, but the player is told the report was sent. HIGH, BUG.**
- Where: `api/bug-report.ts:20` (`MAX_ISSUE_BODY = 60_000`), `:117-124`; `src/game/services.ts:513-522`; `src/platform/bugReportSender.ts:21,84`.
- What: a save is 64 KB at tick 0 and grows. The issue body budget is under 60 KB minus the header and logs, so the endpoint always takes the "Save file not attached" branch. The client only warns above 400 KB, so it shows "Report sent. Thank you!".
- Fix: gzip + base64 the save on the client (JSON this repetitive should fit), or post the save as follow-up issue comments or a private gist; and return `saveAttached: false` so the client can say so.

**5. TOP 10. Android: "Export save" and bug report "Save to device" do nothing useful but say they worked. MEDIUM, BUG.**
- Where: `src/ui/settingsScreen.ts:6-18,162-171`; `src/game/services.ts:477-489`.
- What: export uses a blob `<a download>`, which a Capacitor WebView ignores, then prints "Save exported." The bug-report file goes to the app's private `files/bug-reports/`, which a player cannot open or share.
- Related: `exportSave` (`services.ts:357-364`) exports `host.getWorld()` even from the title screen, where the world is the throwaway skirmish built in the constructor (`app.ts:330`) or the last finished match. It also drops the match id and skirmish setup, so an exported skirmish cannot be restarted after import.
- Fix: on native write to `Directory.Cache` and open the share sheet (`@capacitor/share`), or hide both buttons in the app. Disable Export when no match is active. Pass `this.extras()` to `encodeSave`.

**6. TOP 10. Control groups carry over into the next match. MEDIUM, BUG.**
- Where: `src/app.ts:304` (map), `:1567-1592`; never cleared in `startSkirmish` (`:1941-1954`) or `loadWorld` (`:1956-1984`).
- How it triggers: assign group 1, quit, start a new match. Unit ids restart, so group 1 now selects whichever of your new units share the old ids (`setSelection` only filters by owner).
- Fix: `this.controlGroups.clear()` in both functions. Same place: reset `attackMoveArmedValue`, `patrolArmedValue`, `queueModeValue`, `selectModeValue` (an armed attack-move left on at quit makes the first tap of the next match an attack-move).

**7. TOP 10. Tablets and foldables on Android 16 can show the game in portrait. MEDIUM, BUG.**
- Where: `android/app/src/main/AndroidManifest.xml:4-21`.
- What: with target SDK 36, Android ignores `screenOrientation` on displays 600dp and wider unless the app is declared a game. The manifest has `sensorLandscape` but no `android:appCategory="game"`.
- Fix: add `android:appCategory="game"` to `<application>`.

**8. TOP 10. A paying player can find the game locked again, with no message; a pending payment only unlocks after a restart. MEDIUM, BUG.**
- Where: `src/platform/purchases.ts:124-134` (`init`), `:225-239` (`refresh`), `:170-175` (pending).
- What: every launch asks Play and writes the answer straight to the flag. A successful but empty answer (Play Store signed in to a different account, Play Store data cleared, new phone before Play has synced) sets `unlocked = false` silently. The player sees locked missions and must find Restore purchases.
- Also: after "Your payment is pending" nothing checks again until the next cold start. The same applies to a promo code redeemed in the Play Store.
- Good news: a failed query cannot revoke. The plugin rejects on query failure and `refresh` keeps the cached flag.
- Fix: re-run `refresh()` on lifecycle `resume` while locked or pending. When the flag goes true to false, show a one-line notice with a Restore button.

**9. TOP 10. Music is always the Terran theme, and "combat" music follows fights the player cannot see. MEDIUM, BUG/FEEL.**
- Where: `src/game/services.ts:568-569`, `src/app.ts:2151`.
- What: `setMusic('human', ...)` is hard-coded, so playing as Arcadians (or Xylos) gets the Terran music. `combat = world.projectiles.length > 0` reads the true world, so two AIs fighting under fog switch your music to combat.
- Fix: pass the player's faction from the host; derive combat from projectiles or damage inside the player's vision.

**10. TOP 10. Bug-report endpoint: anonymous text is posted to GitHub under the owner's token with little limiting. MEDIUM, BUG (security/abuse).**
- Where: `api/bug-report.ts`.
- `:83-101`: the message and device fields go into the issue body as raw Markdown. Anyone with `curl` (no Origin header passes `:204-207`) can post `@username` mentions, links and tracking images that appear to come from the owner's account. Fix: put the message in a code fence, or break `@`.
- `:134-157`, `:263`: the rate limit is per serverless instance and per IP, with no overall cap. Fix: add a global hourly cap and/or Vercel firewall rate limiting on `/api/bug-report`.
- `:69,74`: the IPv4 scrub turns `Chrome/131.0.0.0` in every Android user agent into `[ip removed]`, deleting the WebView version. Fix: do not scrub the user agent, or skip matches preceded by `/`.
- `:212`: a missing or non-numeric `content-length` skips the early size check (the later byte check still applies).
- Token handling is sound: the token is only sent to api.github.com and never echoed. `docs/play-release.md:162-163` correctly asks for a fine-grained token with Issues write only.
- If `GITHUB_REPO` is public, players' reports and saves are public; `privacy.html:92` does not say so.

### Other issues

**11. Campaign progress has one copy, no checksum and a non-atomic write. MEDIUM, BUG.**
- Where: `src/platform/progress.ts:33-74`, `src/platform/kv.ts:115-128`, `src/app.ts:317-322,552`.
- What: `NativeKvStore.get` returns `null` on any read error and `parseProgress` returns empty progress on any parse error. The next win then overwrites the file with empty-plus-one. A kill during the write, or one failed read, wipes the campaign unless cloud save is on.
- Fix: write to a temp file and rename, keep a `.bak`, and never overwrite when the raw text existed but failed to parse.

**12. Version is 0.1.0. LOW/MEDIUM, FEEL.**
- Where: `package.json`, `android/app/build.gradle:8-13`. The store would show "0.1.0" and the game shows it in bug reports. The versionCode scheme itself is sound (100, then 10000 for 1.0.0; monotonic; rejects minor or patch of 100 and above).

**13. Bug reports carry almost no context. MEDIUM, FEEL (for the developer).**
- Where: `src/platform/logBuffer.ts`, `src/app.ts:591-594`.
- What: `pushLog` is called in three places only. A report does not say which screen, mission, map, tick, difficulty, edition or graphics level. The error handler logs `error.message` and drops `error.stack`.
- Fix: log screen changes, match start (mission id, map, seed, difficulty) and quality changes; include the stack.

**14. The Fun edition cannot be reached in the Android app. MEDIUM, FEEL.**
- Where: `src/assets/edition.ts:14-30` (only `?edition=fun`); the app URL is fixed.
- What: about 13.7 MB of Fun film and models ship in the bundle unused.
- Fix: add an edition switch in Settings, or leave the Fun files out of the Android build.

**15. Web: a blocked `localStorage` leaves the boot logo up forever. LOW/MEDIUM, BUG.**
- Where: `src/platform/kv.ts:63-65` (constructor reads `globalThis.localStorage`), called unguarded at `src/app.ts:316` and `src/game/services.ts:146`.
- Triggers: Chrome with all cookies blocked, or a sandboxed iframe.
- Fix: fall back to `MemoryKvStore` in `createKvStore`.

**16. The whole game is free on the web. Owner decision, not a bug.**
- Where: `src/platform/purchases.ts:136-141`. `tankcommand.vercel.app` is unlocked, installable as a full-screen PWA and linked from the store listing as the website.

**17. Settings are not in Android backup, although comments and the policy say they are. LOW, BUG.**
- Where: `android/app/src/main/res/xml/backup_rules.xml:5-7`, `data_extraction_rules.xml`, `public/privacy.html:72`; `src/platform/settings.ts:49-55`.
- What: `SettingsStore` and the fog/map/intro-seen flags use WebView `localStorage`, which is in neither the `file` nor the `sharedpref` backup domain. Only saves, progress and the unlock flag are backed up.

**18. An imported or loaded save bypasses the purchase lock. LOW, BUG.**
- Where: `src/game/services.ts:366-416`, `src/app.ts:1956-1984`, `:1783-1800`.
- What: `loadWorld` and Restart never ask `lockedByPurchase`. A save file of mission 22 from a friend plays mission 22, and Restart replays it from the start.
- Fix: check in `loadWorld` and send locked content to the unlock screen.

**19. Back or Esc during the 200 ms loading screen leaves a ghost match. LOW, BUG.**
- Where: `src/ui/router.ts:444-461` (parent of `loading` is `title`, via the router's own `go`), `src/app.ts:597-609,1950`.
- What: `matchActive` stays true on the title, alerts stay enabled, and the five-minute timer or the next backgrounding autosaves a 0:00 match that Continue then offers.
- Fix: route `back` through `App.go`, or clear `matchActive` whenever the base screen becomes `title`.

**20. Android Back does not skip the intro film. LOW, FEEL.**
- Where: `src/app.ts:570-577,2217-2225`. The router has no base screen yet, so `back()` returns.

**21. Research and upgrade "reason" can be a raw code. LOW, FEEL.**
- Where: `src/app.ts:1042-1043,1088-1093`. Codes such as `researchBusy`, `unaffordable`, `notAvailable` are passed as the reason unless the panel maps them (the panel is outside this scope). The upgrade label "Fire rate 60O 30M" at `:1091` reads as a typo.

**22. Player-facing messages written in developer voice. LOW, FEEL.**
- `src/platform/bugReportSender.ts:50`: "the report server is not set up yet" (players see this until the Vercel variables are set).
- `src/game/services.ts:214`: "Saved. Continue on the title screen picks it up."
- `services.ts:412`: "Save imported as the latest autosave (all save slots are full); Continue on the title screen picks it up."
- `services.ts:75`: "Storage is full; delete a save or free space."
- `src/ui/screens.ts:1331-1339`: a screen titled "Recovery" with "Send bug report & return to menu".

**23. Continue fails silently. LOW, BUG.**
- Where: `src/ui/screens.ts:204-206`. `resumeLastGame()` is fired without reading its result; if the load fails nothing happens and nothing is said.

**24. Every app launch replays the same skirmish seeds. LOW, FEEL.**
- Where: `src/app.ts:269,1768,1777`. `nextSeed` starts at 1 (the constructor uses it), so the first skirmish after every launch is seed 2. Missions already use a clock-mixed seed (`:1805-1809`); skirmish should too.

**25. Game speed carries into the next match. LOW, FEEL.**
- Where: `src/game/speed.ts:19-61`, `src/game/services.ts:127,166`. Leave one match on Fast and the next mission starts on Fast.

**26. Save decoding verifies the checksum after migrating. LOW, BUG (latent).**
- Where: `src/platform/saves.ts:120-137`. The checksum was computed on the unmigrated payload, so the first migration ever added will make every old save fail as "corrupt". Verify first, then migrate. Also `gameVersion` is never compared, so a save from a build with a different world shape reports "corrupt" rather than "incompatible".

**27. `SaveManager.ensureLoaded` sets `loaded = true` before its awaits. LOW, BUG (latent).**
- Where: `src/platform/saves.ts:319-342`. A second caller during the first load sees an empty slot list and a zero byte total. Store the promise instead.
- Also wasteful: the title screen decodes every autosave two or three times (`saves.ts:262-286` then `services.ts:274-291`).

**28. `missionStatus` returns "open" for an unknown mission id. LOW, BUG.**
- Where: `src/platform/progress.ts:119-121` (`index <= 0` covers -1).

**29. Cloud save disappears for the session after one failed status call. LOW, BUG.**
- Where: `src/platform/cloudProgress.ts:120-126`. One exception from `status()` sets `unavailable`, which hides the sign-in button until restart. Also progress merged from the cloud (`src/app.ts:559-566`) does not refresh an open mission list.

**30. Haptic warning on every alert. LOW, FEEL.**
- Where: `src/game/services.ts:158-161`. Under sustained attack the phone buzzes the Warning pattern every two seconds. Suggest buzzing only for base-under-attack and unit-lost, with a longer gap.

**31. Uncaught sim errors cannot reach the recovery screen. LOW, BUG.**
- Where: `src/app.ts:2280-2320`, `src/platform/watchdog.ts`. If `stepWithAi` throws inside the frame, the next `requestAnimationFrame` is never scheduled, but `raf` is already 0 and the 250 ms check timer keeps running, so recovery does fire after 5 s. That path works. The weaker case is a frozen main thread, which no timer can see; nothing to fix, only worth knowing the watchdog is for stalls, not hangs.

**32. Template leftovers in the Android project. LOW, FEEL.**
- `android/app/src/test/java/com/getcapacitor/myapp/ExampleUnitTest.java` and `androidTest/.../ExampleInstrumentedTest.java` (wrong package).
- `android/app/src/main/res/xml/file_paths.xml:3` exposes all external storage through a FileProvider nothing uses.
- `android/build.gradle:11` google-services classpath, unused.
- `src/data/gameplay.json` has `"placeholder": true`; `src/sim/tuning.ts` has about 80 "placeholder until Stage 0" comments (not shipped text, but they say tuning was never signed off).

**33. A test-hook build can end up in the Android app if the docs are followed literally. LOW, BUG.**
- Where: `docs/store-listing.md:113` and `playwright.config.ts:20` both run `VITE_TEST_HOOK=1 npm run build` into `dist/`. A following `npx cap sync android` (rather than `npm run cap:sync`) packages that build, which exposes `window.__TC_TEST__.setFullGameUnlocked`. The CI workflow is safe (it builds fresh).

**34. The Android workflow does not depend on CI. LOW, BUG.**
- Where: `.github/workflows/android.yml:7-18`. A signed AAB is produced on every push to `main` even when lint, tests or e2e fail.

**35. Release checklist gaps. LOW/MEDIUM.**
- `docs/play-release.md:4-5` says everything in the repo is in place; issues 1, 2, 3 and 7 contradict that.
- No step for a payments profile (merchant account), which Play needs before an in-app product can be created (section 4).
- No real-device test step for saving, back button, purchase and full screen.
- `docs/store-listing.md` says "Terrans"; the game says "Terran Coalition" (`src/ui/screens.ts:40`, marked "Final public names need David's approval"). The Fun edition and Xylos are not mentioned.

**36. Store listing copy. LOW, FEEL.**
- `docs/store-listing.md:32-33`: "hovering, curved silver-and-bronze craft with crescent fins and golden lightning weapons" reads like an art brief. "FAIR TO PLAY" as a heading is odd. Counts were checked and are right: 22 + 22 missions, 5 lessons, 7 maps, 2 four-way.

**37. Unlock screen sells nothing. LOW, FEEL.**
- Where: `src/ui/unlockScreen.ts:18-26`. Three dry bullet lines; no count of what is locked (34 missions, 5 maps), no mission names, no art.

**38. Web manifest. LOW.**
- `public/manifest.webmanifest`: `theme_color` #1B365D differs from `index.html` #04070d; no `id`, `scope` or `description`.

## 3. Requested focus areas, answered directly

| Area | Finding |
| --- | --- |
| Save/load, autosave, corruption | Format and rotation are sound on the web: checksum, three rotating autosaves, match ids, finished matches cleaned up, corrupt slots skipped. Encode cost is 5 to 7 ms, so no hitch. On Android writes very likely fail (issue 1). Progress file is fragile (11). Latent: 26, 27. |
| Unlock purchase | Buy, already-owned, cancel, pending and restore are handled and match the plugin's real error codes. Acknowledgement is automatic and repeated on restore. A failed Play query cannot revoke. Weak points: silent revoke on an empty answer and no re-check on resume (8); import bypass (18); web is fully free (16). The cached flag in Preferences is editable on a rooted phone, which is normal for an offline game without a server. |
| Service worker / stale builds | No risk found. The app registers no service worker; `public/sw.js` only retires the old prototype's worker and clears its caches. `vercel.json` sets no cache headers, so Vercel's default (revalidate every load) applies. Do not add blanket long caching for `/assets/`: Vite's hashed files and the un-hashed models share that folder. |
| Bug-report endpoint | Issues 4 and 10. Validation (zod, strip, size limits) is good; token is not leaked. |
| Target SDK | `targetSdk` and `compileSdk` are 36 (`android/variables.gradle`). To my knowledge Play requires API 36 for new apps and updates from 31 August 2026; confirm in Play Console. Billing library is 9.1.0, Play Games v2 21.0.0, min SDK 24. |
| versionCode | Derived from `package.json`: major*10000 + minor*100 + patch. Sound. Bump before every upload. |
| Signing | From four GitHub secrets; unsigned otherwise and the run summary says which. Keystore files are git-ignored. Sound. |
| Permissions | INTERNET, plus VIBRATE and BILLING merged from plugins. No storage permission. Good. |
| Back button | In a match opens pause; on the title exits; elsewhere goes up one screen. Gaps: 19, 20. |
| Immersive mode | Missing (issue 2). |
| Orientation lock | `sensorLandscape` set; ignored on large screens at API 36 without the game category (issue 7). |
| App size | `public/` is 82 MB (models 55 MB, films 27 MB), plus about 2 MB of code. The AAB will be roughly 85 to 90 MB, under 150 MB. About 13.7 MB of that is Fun-edition content the app cannot show (14). |
| Placeholders in shipped text | One: `public/privacy.html:109` "[contact email]". No TODO or lorem in shipped UI text. Dev-voice strings in issue 22. |

## 4. What still blocks a Google Play release

**Only the owner can do these**
1. Play developer account, identity verification and a payments profile (needed to sell the in-app product).
2. Create the upload keystore and add the four `ANDROID_*` GitHub secrets.
3. Create the app in Play Console, accept Play App Signing, upload the first signed AAB to internal testing.
4. Create and activate the in-app product `full_game_unlock` and set its price; add licence testers.
5. Closed test: 12 testers opted in for 14 days (new personal accounts), then apply for production.
6. Supply the contact email and developer name for `public/privacy.html`, then redeploy the web build.
7. Fill in Data safety, content rating, target audience, ads declaration and the store listing; decide the final store name and faction names (both are marked as not final).
8. Test on a real phone: saving, Continue, back button, full screen, purchase with a licence tester, restore after reinstall.
9. Decide whether the web version stays fully unlocked.
10. Optional for launch: Play Games project id (`PLAY_GAMES_APP_ID`) and its publish step; Vercel `GITHUB_TOKEN` / `GITHUB_REPO` (until set, Send report tells players "the report server is not set up yet"); use a private repo for reports.

**The team can fix these in code (they block a release worth shipping)**
1. Saves on Android: `recursive: true` (issue 1).
2. Immersive mode (issue 2).
3. `android:appCategory="game"` (issue 7).
4. Privacy page text once the owner supplies the contact (issue 3).
5. Version 1.0.0 (issue 12).
6. Android export and bug-report file, or hide them (issue 5).
7. Bug-report save attachment and Markdown/mention hardening (issues 4, 10).

## 5. Coverage

| File or area | Reviewed | Issues |
| --- | --- | --- |
| `src/app.ts` (2,344 lines) | Yes, all | 10 (6, 9, 13, 18, 19, 20, 21, 24, 31, plus part of 5) |
| `src/main.ts`, `src/env.d.ts` | Yes | 0 (clean, high confidence) |
| `src/titleBattle.ts` | Yes | 0 (clean, medium confidence; not run) |
| `src/game/services.ts` | Yes | 7 (1, 4, 5, 9, 22, 30, part of 13) |
| `src/game/api.ts` | Yes | 0 (types only) |
| `src/game/speed.ts` | Yes | 1 (25) |
| `src/platform/kv.ts` | Yes | 3 (1, 11, 15) |
| `src/platform/saves.ts` | Yes | 2 (26, 27) |
| `src/platform/progress.ts` | Yes | 2 (11, 28) |
| `src/platform/cloudProgress.ts` | Yes | 1 (29) |
| `src/platform/purchases.ts` | Yes, checked against plugin source | 2 (8, 16) |
| `src/platform/haptics.ts` | Yes | 0 in file (use of it: 30) |
| `src/platform/lifecycle.ts` | Yes | 0 (clean, medium confidence; double pause events are handled) |
| `src/platform/settings.ts` | Yes | 1 (17) |
| `src/platform/bugReportSender.ts` | Yes | 2 (4, 22) |
| `src/platform/logBuffer.ts` | Yes | 1 (13) |
| `src/platform/watchdog.ts` | Yes | 0 (31 is a note) |
| `src/platform/links.ts`, `appInfo.ts` | Yes | 0 |
| `src/testhook/testhook.ts` | Yes | 0 in file (33 is about builds); compiled out when `__TEST_HOOK__` is false |
| `src/data/fullGame.ts` | Yes | 0 in file (enforcement gap: 18) |
| `api/bug-report.ts` | Yes | 2 (4, 10) |
| `public/sw.js` | Yes | 0 (clean, high confidence) |
| `public/manifest.webmanifest` | Yes | 1 (38) |
| `public/privacy.html` | Yes | 2 (3, 17) |
| `public/film`, `public/assets` | Sizes only | 1 (14) |
| `capacitor.config.ts` | Yes | 1 (2) |
| `android/` manifest, gradle, versions, Java, backup rules | Yes | 4 (2, 7, 17, 32) |
| `android/` generated files (`capacitor.build.gradle`, `capacitor.settings.gradle`), icons, splash images | Not reviewed | Generated by Capacitor or binary art, as the brief allowed |
| `.github/workflows/android.yml`, `ci.yml` | Yes | 1 (34) |
| `vercel.json`, `vite.config.ts`, `index.html` | Yes | 0 (33 is about a doc step) |
| `docs/play-release.md` | Yes | 1 (35) |
| `docs/store-listing.md` | Yes | 2 (35, 36) |
| `src/ui/unlockScreen.ts`, parts of `screens.ts`, `settingsScreen.ts`, `router.ts`, `introFilm.ts` | Partly, only where the shell calls into them | 37 and parts of 5, 19, 20, 23 |

## 6. Fun ideas (in this scope)

1. **Slow-motion finish.** When `world.result` first appears, drop `simSpeedMultiplier` to about 0.3 for 1.5 s and point the camera at the last kill before going to results. Where: `src/app.ts` `stepSimulation` / `recordMissionResult`. Size S.
2. **Haptics that mean something.** A heavy thump when your own structure falls, a success pattern on a win and on purchase, nothing for routine alerts. Where: `src/platform/haptics.ts`, `src/game/services.ts:158-161,418-425`. Size S.
3. **Medals on missions.** Best time and hardest difficulty are already stored; add a par time per mission and show bronze, silver, gold on the mission list and results. Where: `src/platform/progress.ts`, `src/app.ts` `missionList` / `resultView`. Size M.
4. **Skirmish records.** Wins per map and difficulty, fastest win, current streak, shown on the setup screen. Where: new key in `kv`, `src/app.ts` `go('results')`. Size S/M.
5. **Play Games achievements and best-time leaderboards.** The sign-in plugin is already there. Where: `android/.../PlayGamesPlugin.java`, `src/platform/cloudProgress.ts`. Size M.
6. **Edition switch in Settings.** Lets Android players try the Fun edition, which they currently cannot reach. Where: `src/assets/edition.ts`, settings. Size S.
7. **Music that follows the player.** Your faction's theme, with combat music only for fights you can see. Where: `src/game/services.ts:561-570`. Size S.
8. **Three-two-one on return.** Coming back from the background, show a short countdown over the battlefield instead of the full pause card. Where: `src/app.ts:2204-2214`. Size S.
9. **Unlock screen that shows what you get.** Names of the next missions, thumbnails of the five locked maps, and a small celebration when the purchase lands. Where: `src/ui/unlockScreen.ts`, `src/platform/purchases.ts` listener. Size S.
10. **Random skirmish seed and a Rematch button on results.** Where: `src/app.ts:269,1747-1781`. Size S.
