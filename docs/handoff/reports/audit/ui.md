# TankCommand UI audit (src/ui/* and index.html)

Reviewer scope: every file in `/home/user/TankCommand/src/ui/` plus `/home/user/TankCommand/index.html`.
Method: read-only code reading. Nothing was run, built or tested; no file in the project was changed. I read `src/app.ts`, `src/game/services.ts`, `src/render/renderer.ts` and parts of `src/sim/` only to confirm how the UI code is wired (those files are outside my scope and are cited only as evidence).
Layout numbers assume the design target the code itself names: a 915 x 412 CSS-pixel landscape phone.

## 1. Score

**5 / 10.** The menus are carefully built (44 px targets nearly everywhere, in-place confirm panels, landscape lock, a good drag-to-place flow, Undo on cancelled orders), but the in-match touch loop has several high-severity faults: there is no Build button, two command buttons do nothing, taps misfire near your own units, pinch can jump, and the alert line both raises false alarms and swallows real ones.

## 2. All issues, ranked by how much a player would notice

Severity is high / medium / low. Type is BUG (wrong behaviour I can point to) or FEEL.

### TOP 10

**1. TOP 10. There is no Build button; Build opens only by tapping the landing pad, and units standing on the pad block that tap.**
- Location: `hud.ts:887-899` (the only place that opens Build), `hud.ts:580-593` (no build control in the HUD), `input.ts:1071-1089` and `input.ts:1103` (own unit is picked before own structure), dead styles for a removed button at `styles.css:1809-1842`.
- What's wrong: `setBuildMenu(true)` is called from `openForStructure` only. A tap is first tested against own units with a 36 px radius (`renderer.ts:1184`), so a unit sitting on or near the pad takes the tap. Drops land at the pad, so units are there often.
- Why a player notices: buying units is the core loop. From the front line the player must pan home, find the pad, and hit a spot not within 36 px of any unit. Sometimes the tap selects a tank instead.
- Severity: high. Type: BUG + FEEL.
- Fix: add a fixed Build button (bottom right, where the old dock was) that opens the drawer for the last-used pad. Keep pad-tap as a shortcut. Let a tap on the pad win over units when nothing is selected.

**2. TOP 10. Tapping an enemy that is close to one of your units selects your unit instead of attacking.**
- Location: `input.ts:1071-1097`.
- What's wrong: `handleTap` first asks for an own unit within 36 px. If one exists it becomes the whole selection and the function returns, even when an enemy is nearer the finger. The enemy check at `input.ts:1092-1096` is never reached.
- Why a player notices: in any close fight the attack tap throws away the selected group and selects one tank. The same radius means a tap on open ground within 36 px of any own unit changes the selection instead of moving the group; the radius is in screen pixels, so it covers more ground the further you zoom out.
- Severity: high. Type: BUG (touch misfire).
- Fix: collect all candidates, take the nearest. If a selection exists and the nearest is an enemy, attack. Scale the radius down when zoomed out. Consider: with a selection, a tap on an own unit that is already in the selection is a move.

**3. TOP 10. The Mine and Haul buttons do nothing, and the status line tells the player to use them.**
- Location: `hud.ts:462-467` (both handlers only call `this.refresh()`), `hud.ts:1097` ("Idle · tap Mine, then an ore field" / "Idle · tap Haul, then a station").
- What's wrong: there is no armed state for either button. The real order is a direct tap on the deposit or station (`input.ts:972-1000`).
- Why a player notices: a new player follows the on-screen instruction, presses Mine, sees nothing change, and does not know the button is dead.
- Severity: high. Type: BUG.
- Fix: either remove both buttons and change the text to "Idle · tap an ore field", or make them arm a mode (lit button, deposits highlighted, next tap issues the order, then clears).

**4. TOP 10. Pinch zoom jumps when one finger lifts and comes back.**
- Location: `input.ts:470-475` (early return before `this.pinch = null`), `input.ts:331-341`, `input.ts:838-868`.
- What's wrong: when one of two fingers lifts, `onPointerUp` returns at line 471 because `suppressSingleUntilAllUp` is set, so the stored pinch distance and angle are kept. When a second finger lands again, `updatePinch` compares the new finger pair with the old baseline and applies the whole difference as zoom and rotation in one frame. The same happens with three fingers when the first one lifts (the pair changes, the baseline does not).
- Why a player notices: re-placing a finger mid-pinch is normal on a phone. The map snaps to a different zoom and heading.
- Severity: high. Type: BUG.
- Fix: set `this.pinch = null` whenever the pointer count changes (on every touch down and up), before any early return.

**5. TOP 10. The alert line raises false alarms and swallows the real one.**
- Location: `alerts.ts:196-201`, `alerts.ts:231-235`, `alerts.ts:296-309`, `alerts.ts:228`.
- What's wrong:
  - Pack and Dismantle finish by removing the structure (`sim/structures.ts:193-196`), and Salvage removes the unit (`sim/economy.ts:335-354`). The alert code treats any vanished own structure or unit as destroyed, so the player's own action shows "Structure lost", "Landing pad lost" or "Unit lost" with the red edge flash, alarm sound and vibration. Only unfolding units are excluded (`deploying`).
  - The rate limit is keyed by kind (`lastRaised.get(kind)`), and "Base under attack" uses the same kind (`underAttack`) as "Unit under attack". For 2 seconds after any unit takes a hit, a base hit is dropped: no new line, no sound, and not even counted, because the merged-line key differs (line 300). In a running fight, units are hit constantly, so the base alarm can stay silent.
- Why a player notices: alarms on their own actions teach them to ignore the alarm; the one alarm that matters most in an RTS does not sound.
- Severity: high. Type: BUG.
- Fix: skip the lost alert when the previous snapshot shows `work` (pack or dismantle) or when a salvage command was just issued. Give base attacks their own kind for rate limiting and let them pre-empt unit alerts.

**6. TOP 10. Modes stay on with no sign: Select mode, Waypoints and armed Attack never clear.**
- Location: `hud.ts:387-390`, `hud.ts:458-461`, `hud.ts:478-481`, `hud.ts:719-722`, `hud.ts:739`, `input.ts:500-501`, `input.ts:927-938`, `input.ts:1107-1117`, `inputTuning.ts:14` (`CLEAR_ATTACK_MOVE_AFTER_MS` is defined and used nowhere). The flags live in `app.ts:278-281` and are never reset, not on deselect and not on a new match.
- What's wrong:
  - Select mode: every tap only toggles units; a tap on the ground does nothing, so no order can be given until the player finds the button again. It survives into the next match.
  - Waypoints: the button shows only for combat selections, but the flag applies to every move. Turn it on, later select miners: their moves are queued behind old orders and the button that would turn it off is hidden.
  - Attack: arm it, deselect (the command bar hides), select other units later: the next ground tap is an attack-move. Tapping an enemy while armed attacks but leaves it armed.
- Why a player notices: "my units stopped obeying" with nothing on screen that explains it.
- Severity: high. Type: BUG (stuck state).
- Fix: clear Attack and Patrol when the selection changes or after a few seconds; clear Waypoints when the selection changes; leave Select mode after a box or after the first order tap, and reset all four at match start. Show an armed banner ("Attack: tap a target · Cancel").

**7. TOP 10. Tapping one of your own buildings with units selected deselects them and opens a panel.**
- Location: `input.ts:1103-1105`, `hud.ts:887-898` (`this.ctx.setSelection([])`).
- What's wrong: a tap that lands on an own structure footprint is never a move order. It clears the selection and opens Build or Base.
- Why a player notices: pulling defenders back to the base is the moment this happens. The army is dropped and a drawer covers the bottom of the screen.
- Severity: medium to high. Type: FEEL / touch conflict.
- Fix: with a selection, treat the tap as a move to the nearest free ground beside the building. Open the panel only when nothing is selected, or on a second tap.

**8. TOP 10. The Build and Base panels are rebuilt under the finger every time ore or metal changes.**
- Location: `buildDrawer.ts:203-205`, `buildDrawer.ts:213-217`, `buildDrawer.ts:247-319`; `basePanel.ts:139-153` (the signature is the whole view, which includes `ore` and `metal`, see `app.ts:1107-1108`).
- What's wrong: both files say they rebuild "only when the structure changes". In the Build drawer the signature includes the current ore and metal whenever any card is unaffordable, which is nearly always. In the Base panel it always includes them. Each income tick replaces every button. A press that began on the old button does not produce a click on the new one, and the Build row's scroll position is reset by `restoreScroll()` mid-swipe.
- Why a player notices: taps on cards sometimes do nothing while miners are delivering; the card row jerks while scrolling.
- Severity: medium to high. Type: BUG.
- Fix: leave resources out of both signatures. Update "short" styling and disabled state in place in `updateLive()`.

**9. TOP 10. Destructive actions take one tap, and the Base panel does not say which building you tapped.**
- Location: `basePanel.ts:228-251` (Pack and Dismantle side by side, no confirm), `hud.ts:482-485` (Salvage, no confirm, in the command grid beside Stop), `queueStrip.ts:164-170` and `queueStrip.ts:192-197` (tapping a queue tile cancels it), `hud.ts:895-896` (any non-pad structure opens the same list).
- What's wrong: tapping a building opens a list of every structure you own, named by type only ("Gun turret · 100% hp" four times). The tapped one is not marked or scrolled to. Dismantle is then one tap. Salvage scraps the selected workers at once. Queue tiles look like status tiles but cancel on touch; the 3-second Undo re-buys from zero progress.
- Why a player notices: dismantling the wrong turret, or scrapping a miner while reaching for Stop.
- Severity: medium to high. Type: FEEL + BUG risk.
- Fix: show only the tapped structure (name, hp, its actions) with the rest behind "All structures". Make Dismantle and Salvage two-step (button turns into "Confirm"). On queue tiles show an x badge, or require a second tap.

**10. TOP 10. Orders that are refused, and several that are accepted, give no feedback.**
- Location: `buildDrawer.ts:291` and `buildDrawer.ts:308-311` (an unaffordable card is a disabled button, so the tap is silent; the buy result is ignored), `alerts.ts:55` (only `depositEmpty` passes the filter, so the sim's `researchDone` and `dropArrived` alerts are never shown; `defaultMessage` for them at `alerts.ts:87-90` is dead), `alerts.ts:284-287` (only `unaffordable` produces a line; `cap`, `padGone`, `noAirBase`, `lastPad`, `busy` are silent), `input.ts:1179-1196` and `input.ts:1173-1177` (attack and patrol orders draw no marker; only move and attack-move pulse a ring, `app.ts:634-636`).
- Why a player notices: tap a dim card, nothing. Tap an enemy, nothing visible. Research finishes and a tile just disappears. Units land and nothing says so.
- Severity: medium to high. Type: FEEL (missing feedback) + BUG (dead alert kinds).
- Fix: keep unaffordable cards tappable and answer with a shake plus "Need 40 more ore". Show one-line reasons for every refusal. Flash a red ring on an attack target and draw the patrol line. Add green good-news lines for research and drops.

### Other issues, in rank order

**11. The first-match hint and the opening objective can expire behind the loading veil.**
- Location: `hud.ts:604-627`, `hud.ts:1281-1320`, `screens.ts:852-876`, `styles.css:2536-2553` (veil z-index 5 over the HUD's 4).
- What's wrong: the HUD is built when the screen mounts, under "Loading battlefield…". The select hint stores its seen flag at once and removes itself after 9 seconds. The first objective opens for 6 seconds from the same moment. On a first launch the models can take longer than that to load, so the player never sees the hint (and never will again) and starts with the objective folded to an icon.
- Severity: medium. Type: BUG.
- Fix: start both timers when the veil is removed; set the seen flag when the hint is dismissed or times out while visible.

**12. The results screen can be skipped for good.**
- Location: `screens.ts:832-841`, `router.ts:349-367`, `router.ts:422-432`.
- What's wrong: `updateResult` polls every 200 ms, sets `resultShown = true`, then calls `go('results')`. If the top screen is Pause or Objectives (opened inside that 200 ms, or by the Android back button), the transition is not allowed (`pause` and `objectives` do not list `results`) and is dropped with a console warning; in a dev build it throws. `app.ts:604-606` has already marked the match finished. After Resume the player is in an ended match with no results screen.
- Severity: medium (rare, but a dead end). Type: BUG.
- Fix: only set `resultShown` after the router reports `current() === 'results'`; or let the router pop overlays first.

**13. A cancelled touch is treated as a tap.**
- Location: `input.ts:152`, `input.ts:448-511`.
- What's wrong: `pointercancel` runs the same handler as `pointerup`. A touch the system takes away (edge swipe, notification shade, palm rejection) that was short and still becomes a move or attack order, or finishes a selection box.
- Severity: medium. Type: BUG.
- Fix: on `pointercancel` drop the pointer and reset state without calling `handleTap` or `finishBox`.

**14. Taps turn into pans, and a slow drag turns into a selection box.**
- Location: `inputTuning.ts:1-8` (every value is marked "placeholder until Stage 0"), `input.ts:395-413`, `input.ts:820-829`.
- What's wrong: a pan starts at 6 px of movement while a tap allows 8 px, so the 6 to 8 px band is a tiny pan that eats the order. Android's own touch slop is about 8 dp. Resting a finger for 400 ms and then dragging draws a box instead of panning; nothing on screen or in the hand says the long press armed (`isLongPressReady()` is read only by the test hook).
- Severity: medium. Type: FEEL.
- Fix: raise the pan threshold to 10 to 12 px for touch, and show a ring plus a haptic tick when the long press arms.

**15. Pinch always rotates the map.**
- Location: `input.ts:854-857`.
- What's wrong: every pinch frame applies the angle change with no dead zone, so a plain zoom also turns the map a few degrees. There is no "north up" control and the minimap does not turn with the camera.
- Severity: medium. Type: FEEL.
- Fix: ignore rotation until the twist passes about 10 degrees in one gesture; add a compass tap to reset, or a "Lock rotation" setting.

**16. The alert chip never goes away, and its jump target can be meaningless.**
- Location: `alerts.ts:389-392`, `alerts.ts:146-151`, `alerts.ts:285-286`, `alerts.ts:142`, `styles.css:2610-2618`, `styles.css:350-354`.
- What's wrong: after 4 seconds the text fades but the red "!" stays until the next match. Tapping it ten minutes later jumps to an old spot. "Not enough resources" stores the position of the first own unit, so tapping that line jumps the camera to an arbitrary unit. Every alert uses the same red "!" icon. The chip is `position: fixed` at z-index 30, above the overlay screens (z-index 10), and alerts stay enabled while paused (`app.ts:608`), so it floats over Pause, Help, Settings and Save / Load.
- Severity: medium. Type: BUG + FEEL.
- Fix: hide the chip after the TTL (`ALERT_TOAST_TTL_MS` is already passed in), make non-located alerts non-jumping, and hide the layer while an overlay is open.

**17. The edge flash does not fire for trouble behind the camera.**
- Location: `alerts.ts:400-418` with `renderer.ts:1220-1223` (returns `{x: 0, y: 0}` when the point is behind the camera plane).
- What's wrong: (0, 0) is "on screen" for the side test, so no side is chosen and no flash shows.
- Severity: low to medium. Type: BUG.
- Fix: have `locate` return null for unprojectable points and flash the bottom edge in that case, or pick the side from the world-space direction.

**18. The portrait's "Centre on" jumps to where the unit used to be.**
- Location: `hud.ts:1043-1045`.
- What's wrong: the click handler closes over the `unit` object from the tick the panel was built. The sim clones the world every tick (`sim/world.ts:1336`), and the panel is rebuilt only when ids or types change, so the camera goes to the stale position.
- Severity: low to medium. Type: BUG.
- Fix: look the unit up by id inside the handler.

**19. Selection panel and group tiles collide on narrower phones.**
- Location: `styles.css:2923-2926`, `styles.css:2882-2893`, `hud.ts:953-958`.
- What's wrong: the panel's max width is `100% - 622px`. At 915 px wide that is 293 px; at 740 px it is 118 px; at 667 px it is 45 px, less than the count (52 px) plus one portrait plus the 44 px Deselect button. The panel does not clip and is later in the DOM than the group strip, so Deselect sits over the "All army" tile.
- Severity: medium on small phones, none at 915 px. Type: BUG (layout).
- Fix: below about 760 px wide, drop the group captions or move the group strip above the selection panel.

**20. The command grid can grow into the objective line and Pause.**
- Location: `hud.ts:500-513`, `styles.css:1762-1783`, `styles.css:2917-2920`.
- What's wrong: the grid is two columns of 56 px buttons growing upward from the bottom. "All army" with aircraft and a packed building shows eight buttons plus the air info line (about 262 px). On a 360 px-high phone that reaches y = 90, under the objective line (60 to 104 px and taller when open). A fully mixed selection can show eleven.
- Severity: low to medium. Type: BUG (layout).
- Fix: cap at three rows and add a third column, or move the rare commands (Salvage, Deploy, Upgrade) behind a "More" button.

**21. Safe-area handling is inconsistent.**
- Location: `styles.css:1356-1359` (resources), `1427-1430` (pause), `1542-1545` (minimap), `2766-2769` (objective), `2923-2925` (selection) use a fixed 8 px; `2563-2566`, `2854-2857`, `2917-2920` use `env(safe-area-inset-*)`. `index.html:7` sets `viewport-fit=cover`.
- What's wrong: on a phone with a camera cut-out on the left in landscape, the resource bar and minimap can sit under it while the alert line and Select button step aside.
- Severity: low to medium. Type: BUG (layout).
- Fix: use `max(8px, env(...))` on every edge-anchored HUD element.

**22. A unit on patrol or holding reads wrongly in the status line and on the buttons.**
- Location: `hud.ts:185-190`, `hud.ts:1087`, `hud.ts:475-477`.
- What's wrong: `ORDER_TEXT` has no patrol entry, so a patrolling unit shows "Moving" or "Attack-moving". Hold has no lit state on its button, and nothing says how to release it.
- Severity: low. Type: FEEL.
- Fix: show "Patrolling" when `unit.patrol` is set; light the Hold button when every selected unit holds and make it a toggle.

**23. Text slips in the Base panel.**
- Location: `basePanel.ts:234` (`${item.busy}ing` gives "dismantleing"), `basePanel.ts:197` ("120 O · 40 M · 30s"), upgrade labels "Fire rate 100O 50M" (`app.ts:1091`), `basePanel.ts:275-277` (the reason an upgrade is disabled is only a `title` tooltip, which touch never shows).
- Why a player notices: a typo, and "100O" reads as a number. The Build cards use ore and metal icons for the same prices.
- Severity: low to medium. Type: BUG (typo) + FEEL.
- Fix: map `pack` to "packing" and `dismantle` to "dismantling"; use the resource icons; print the reason under the button.

**24. The drawers do not close when you tap the map, and opening one drops your selection.**
- Location: `hud.ts:891`, `hud.ts:911-920`, `buildDrawer.ts:101-107`.
- What's wrong: the only way out is the 44 px X. Tapping the battlefield does nothing while it is open because the selection was cleared.
- Severity: low to medium. Type: FEEL.
- Fix: a ground tap with a drawer open closes it; keep the selection.

**25. Queue tiles show the price, not the time left.**
- Location: `queueStrip.ts:182-191`. `remainingSec` is in the view (`router.ts:42`) and unused.
- Severity: low. Type: FEEL.
- Fix: show seconds remaining; the price was already paid.

**26. Typing in the bug report sends game orders (hardware keyboard only).**
- Location: `input.ts:155-156`, `input.ts:540-632`, `bugReport.ts:40-44`.
- What's wrong: the input controller's window key handler stays alive under overlays. With a physical keyboard, typing "s", "h", "a" or space in the textarea is swallowed by `preventDefault`, and the keys issue Stop or Hold, arm Attack, or jump the camera. Digits change the selection. Android soft keyboards mostly report unidentified keys, so phones are largely spared.
- Severity: medium on desktop, low on a phone. Type: BUG.
- Fix: return early when `event.target` is an input or textarea, or when the router's top screen is not the match.

**27. Keyboard slips (desktop).**
- Location: `input.ts:204` with `input.ts:621-626` (A arms Attack and also pans the camera left while held; the "a" in the list at line 628 is unreachable), `input.ts:196-203` (W pans forward, S is Stop, so WASD is three-quarters there), `input.ts:634-636` (no blur handler, so a key held during alt-tab keeps panning), `input.ts:542-549` with `app.ts:2168-2172` (Escape cancels placement and also opens Pause).
- Severity: low. Type: BUG.
- Fix: pick one meaning for A, clear `keys` on window blur, and stop the Escape event when placement consumed it.

**28. A lost pointer-up leaves multi-touch state stuck.**
- Location: `input.ts:113`, `input.ts:290-343`.
- What's wrong: there is no `lostpointercapture`, blur or visibility reset. If an up event is lost (the canvas is hidden by an overlay mid-touch, for example), the stale entry stays in `pointers`; every later single touch counts as the second finger and taps become "two-finger tap: deselect".
- Severity: low to medium (hard to trigger, total when it happens). Type: BUG.
- Fix: clear `pointers` and gesture flags on `lostpointercapture`, on window blur and when the HUD refreshes after an overlay closes.

**29. "Loading battlefield…" can stay forever.**
- Location: `screens.ts:871-876`.
- What's wrong: `resolved.ready.then(...)` has no rejection branch. If the models fail to load, the veil never lifts and no error or Back button shows.
- Severity: low to medium. Type: BUG.
- Fix: add a catch that calls `showError` and offers "Back to title".

**30. Pause menu: "Save game" and "Load game" open the same screen; Load asks nothing.**
- Location: `screens.ts:1001-1006`, `saveSlots.ts:140-151`.
- What's wrong: two buttons, one destination. In a match, Load on a slot replaces the running game at once; Save over a slot and Delete both ask first.
- Severity: low to medium. Type: FEEL + BUG risk.
- Fix: one "Save / Load" entry, and a confirm on Load while a match is running.

**31. Fun edition menus still say Terran.**
- Location: `screens.ts:40`, `screens.ts:229`, `screens.ts:300`, `screens.ts:487`; `emblem.ts:21-25`; `index.html:54-58`. Only `introFilm.ts:5-11` checks the edition.
- What's wrong: with `?edition=fun` the units are purple Xylos, but the title subtitle, the campaign card, the skirmish side picker and the blue chevron half of the emblem are Terran.
- Severity: medium for anyone playing the Fun edition. Type: FEEL (inconsistent names).
- Fix: take the faction label, dot colour and emblem tint from `detectEdition()`.

**32. Ore and metal change colour between screens.**
- Location: `styles.css:62` (`--ore` pink), `screens.ts:1121-1123` ("pink ore", "blue metal site"), `hud.ts:1167` (minimap ore yellow, metal grey-white), `mapPreview.ts:31` (preview ore orange, metal grey).
- Severity: low to medium. Type: FEEL.
- Fix: one ore colour and one metal colour everywhere.

**33. Minimap details.**
- Location: `hud.ts:1126-1128` against `hud.ts:1520-1528` (the map is drawn inside a 4 px margin but taps are mapped across the full canvas, about 2% off at the edges), `hud.ts:1197` and `hud.ts:1227` (everything not owned by player 1 is red, allies included), `hud.ts:1242` (every alert ping is red), `hud.ts:1131-1192` (the height scan, 1,024 terrain samples and 1,024 fog samples are redone every 200 ms).
- Severity: low. Type: BUG (minor) + performance.
- Fix: apply the margin in `worldFromMinimap`, colour by `isHostile`, and cache the terrain layer in an offscreen canvas.

**34. The opening-tap guard can be defeated.**
- Location: `widgets.ts:124-140`.
- What's wrong: `pressStartedInside` is set on pointer down and cleared only on a click. A swipe along the card row ends without a click, so the flag stays true. If the drawer is then closed by something outside it and reopened by a map tap, the fall-through click passes the guard and can buy a card.
- Severity: low. Type: BUG.
- Fix: clear the flag on `pointerup` and `pointercancel`, and when the panel closes.

**35. Settings: dead or misleading controls.**
- Location: `settingsScreen.ts:162-172` (Export prints "Save exported." without checking; an anchor download usually does nothing in an Android WebView; a rejected `exportSave()` leaves no message), `settingsScreen.ts:185-194` (import has no error branch), `settingsScreen.ts:143-159` (Rebind keys stores one key named `move` that nothing reads), `settingsScreen.ts:95` (the Edge-scroll speed slider: `input.ts:241` uses a fixed speed and nothing reads the setting), `settingsScreen.ts:132-136` ("Skirmish fog" repeats the Fog of war row on the skirmish screen).
- Severity: low (two are desktop-only). Type: BUG.
- Fix: confirm the export through the platform file API, add catches, remove or finish Rebind, wire or remove the slider.

**36. First launch takes five taps to reach a first battle, with no nudge to Training.**
- Location: `screens.ts:229-238`, `screens.ts:297-345`, `screens.ts:347-397`, `screens.ts:438-440`, `screens.ts:679-686`.
- What's wrong: Title, Campaign, Training, mission 1, Start mission, then a 200 ms screen that says only "Loading", then "Loading battlefield…". Skirmish is two taps, so a new player can land in a full match without the lessons. No dead ends found in the flow.
- Severity: medium. Type: FEEL.
- Fix: on a device with no progress, make the lit button "Play training" and go straight to the first briefing. Drop the 200 ms "Loading" screen or merge it with the veil.

**37. The results screen is flat.**
- Location: `screens.ts:1182-1286`.
- What's wrong: five tiles (time, units built, units lost, ore, metal). No enemy kills, no rating, no comparison with a best time. A loss falls back to "Try again." The button back is labelled "Title".
- Severity: medium. Type: FEEL (reward).
- Fix: see Fun idea 5.

**38. The Recovery screen explains nothing.**
- Location: `screens.ts:1331-1341`.
- What's wrong: a heading "Recovery" and three buttons, one of them "Send bug report & return to menu". Nothing says the game froze or what each choice keeps.
- Severity: low to medium. Type: FEEL.
- Fix: one sentence ("The game stopped responding. Your last autosave is from 2 minutes ago.") above the buttons.

**39. Wording that reads as written by a developer or a machine.**
- `screens.ts:46-50`: "enemy commanders of normal skill play one level easier". Suggest "Easy: you start with 25% more ore and the enemy plays a level easier."
- `screens.ts:1314`, `settingsScreen.ts:165`, `settingsScreen.ts:201`, `saveSlots.ts:59`, `bugReport.ts:80`, `unlockScreen.ts:49`: "…unavailable in this environment." Say what the player can do ("Saving isn't available in this browser").
- `screens.ts:1282` "Title" as a button; elsewhere "Quit to title". Use "Main menu".
- `screens.ts:347` "Select Mission" and `screens.ts:1325` "Report Bug" are Title Case; other headings are sentence case. The mission list does not name the campaign you are in.
- `screens.ts:647-648` "Pad only" / "Pad + force", `screens.ts:597` "1 AI" / "2 AI": setup jargon. Suggest "Start with: Base only / Base and army", "1 enemy / 2 enemies".
- `settingsScreen.ts:99-136, 289-299`: tap-to-cycle buttons with lowercase raw values ("Graphics: auto", "Health bars: damaged"), "Layout: right" (means right-handed), "Sensitivity" (of what).
- `hud.ts:458` the button says "Attack" but is attack-move; Help calls it "Attack", the status line says "Attack-moving".
- `hud.ts:414` "hold to save" on every empty group tile at 12 px in a 56 px tile; `hud.ts:405` "All / army".
- `hud.ts:1305` "Objectives complete" lingers as the objective line.
- `alerts.ts:68` "37 hits on your base": counts hits, not buildings.
- `buildDrawer.ts:183` and `basePanel.ts:80` "Cannot afford", `buildDrawer.ts:342` "Research busy", `buildDrawer.ts:315` "Nothing to order here yet."
- `textLimits.ts:18`: three instructions in one bubble that closes in 9 seconds. Teach one gesture at a time, when it is first useful.
- `screens.ts:1095-1135`: Help is seven cards and 23 sentences. The Orders card ends with a 22-word sentence about group tiles.
- `screens.ts:707-709` "The battlefield and controls are laid out for landscape." The first line already says it.
- `bugReport.ts:67`: one 31-word note explaining Send and Save.
- Severity: low to medium as a set. Type: FEEL.

**40. Resource icons have no labels a finger can reach.**
- Location: `hud.ts:321-332` (names are `title` attributes only).
- What's wrong: four icons and numbers; a new player cannot find out which is ore, metal, workers or units. Ore buys everything and metal is only for research, and the bar does not hint at that.
- Severity: low to medium. Type: FEEL.
- Fix: tap the bar for a small legend, and show income per minute.

**41. Very small text.**
- Location: `styles.css:3119-3130` (research label 10 px), `styles.css:3177-3184` (research tile name 10 px), `styles.css:793-798` (title captions 10.5 px), save detail 11 px, credits 11 px in portrait (`styles.css:2470-2473`).
- Severity: low. Type: FEEL.
- Fix: 12 px floor.

**42. Group tile slips.**
- Location: `hud.ts:1452-1457` with `hud.ts:1427-1433` (holding an empty tile with nothing selected flashes green "assigned" and saves nothing), `hud.ts:1468-1474` and `hud.ts:821` (a second tap within 600 ms recentres the camera, which is long enough to catch a deliberate re-tap), `hud.ts:1445-1459` (with a mouse, sliding off the tile still fires the hold).
- Severity: low. Type: BUG (minor).
- Fix: ignore the hold when nothing is selected; shorten the double-tap window to 350 ms.

**43. A quick pinch start clears the selection.**
- Location: `input.ts:476-480`, `inputTuning.ts:7-8`.
- What's wrong: two fingers down and up within 400 ms and under 10 px of travel deselect everything. An aborted pinch does that. The gesture is taught only in Help.
- Severity: low. Type: FEEL.
- Fix: drop it; the Deselect button already exists.

**44. Air info shows only the first aircraft.**
- Location: `hud.ts:1347-1351`.
- Severity: low. Type: FEEL.
- Fix: show the lowest fuel and total ammo, or a count ("3 craft · lowest fuel 12s").

**45. Icons reused for unrelated things.**
- Location: `screens.ts:252` (Credits), `screens.ts:301` (Arcadians), `screens.ts:1125` (Research), `hud.ts:491` (Upgrade) all use the star; Load uses the disk on the title (`screens.ts:243`) and the list in Pause (`screens.ts:1004`).
- Severity: low. Type: FEEL.

**46. Left-over code a later change will trip on.**
- Location: `inputTuning.ts:10-11` and `14` (three constants unused), all of `inputTuning.ts:1-14` still marked placeholder; `hud.ts:81-82` (`simSpeed`, `cycleSpeed` unused), `hud.ts:640` (`groupsOpen: false` constant), `hud.ts:848-849` (two doc comments stacked on one method); `styles.css:1395-1426`, `1446-1462`, `1809-1842`, `2060-2145` (clock bar, badge, dock, Build button, drawer queue: no element uses them); `basePanel.ts:94` refers to `Hud.computeBuildSignature`, which does not exist; comments disagree on where the objective line sits (`hud.ts:345` top-centre, `hud.ts:1277` top right).
- Severity: low. Type: BUG (maintenance).

## 3. Coverage

| File or screen | Reviewed | Issues | Notes |
|---|---|---|---|
| `index.html` | Yes, whole file | 1 (shared: emblem colours in Fun edition, no. 31) | Boot splash and viewport are sound. High confidence. |
| `ui/input.ts` | Yes, whole file | 11 (nos. 2, 4, 6, 7, 13, 14, 15, 26, 27, 28, 43) | Most of the high-severity touch faults are here. |
| `ui/inputTuning.ts` | Yes | 2 (nos. 14, 46) | All gesture values are untuned placeholders. |
| `ui/hud.ts` | Yes, whole file | 14 (nos. 1, 3, 6, 7, 9, 11, 18, 19, 20, 22, 33, 40, 42, 44) | |
| `ui/buildDrawer.ts` | Yes | 4 (nos. 8, 10, 24, 39) | |
| `ui/basePanel.ts` | Yes | 4 (nos. 8, 9, 23, 46) | |
| `ui/queueStrip.ts` | Yes | 2 (nos. 9, 25) | |
| `ui/alerts.ts` | Yes | 4 (nos. 5, 10, 16, 17) | |
| `ui/router.ts` | Yes | 1 (no. 12) | Overlay stack, Back and the allowed-transition table otherwise hold together; I traced every `go` call in `screens.ts` against it. Medium-high confidence. |
| `ui/screens.ts` (title, campaign, missions, briefing, skirmish, loading, match shell, pause, help, objectives, results, credits, recovery) | Yes, whole file | 9 (nos. 11, 12, 29, 30, 31, 36, 37, 38, 39) | |
| `ui/settingsScreen.ts` | Yes | 2 (nos. 35, 39) | |
| `ui/saveSlots.ts` | Yes | 1 (no. 30) | Overwrite and delete confirms are done well. |
| `ui/bugReport.ts` | Yes | 2 (nos. 26, 39) | |
| `ui/unlockScreen.ts` | Yes | 1 (wording, no. 39) | Purchase states are handled cleanly. High confidence. |
| `ui/introFilm.ts` | Yes | 0 | Skippable, marks seen on end, skip or error. High confidence. |
| `ui/widgets.ts` | Yes | 1 (no. 34) | |
| `ui/controls.ts` | Yes | 0 | Small and clean. High confidence. |
| `ui/textLimits.ts` | Yes | 1 (no. 39) | |
| `ui/mapPreview.ts` | Yes | 1 (no. 32) | |
| `ui/icons.ts` | Yes (icon table) | 1 (no. 45) | |
| `ui/emblem.ts` | Yes | 1 (no. 31) | |
| `ui/fpsMeter.ts` | Yes | 0 | Debug readout only; it sits top-centre over the queue strip when on. |
| `ui/styles.css` | Partly line by line | 5 (nos. 19, 20, 21, 41, 46) | Read in full: lines 1-300, 350-480, 590-645, 770-1010, 1343-3200, and the intro-film and group-menu blocks. Lines 1010-1340 and 3200-4424 (menu, pause-card and title-animation styling) were scanned by selector and size only, so a visual fault there could be missed. Nothing was rendered: every layout finding is arithmetic from the CSS, not a screenshot. |

Tap targets: the global rule (`styles.css:129-141`, `275-280`) gives every button a 44 px minimum, and I found no interactive control below it. The bug-report checkbox is 24 px but sits in a 44 px label row. The problem with targets is not size but what sits under them (nos. 1, 2, 7, 9).

Not verified by running: whether landscape menus scroll by touch (the code comments say they cannot; the CSS suggests an inner scroller still can), real load times behind no. 11, and soft-keyboard behaviour behind no. 26.

## 4. Fun ideas

1. **Build button that glows when you can afford something.** Bottom right, opens the drawer for the last pad; a small badge when ore is above the cheapest unit and the queue is empty. Where: `hud.ts` constructor and `refresh()`, reuse `.hud-build-button` in `styles.css:1818`. Size: S.
2. **Make every order land.** Red ring snap on an attack target, a dashed line for patrol, a pick icon popping on the deposit for Mine, a short different haptic for attack against move. Where: `input.ts:1152-1196` calling a new `renderView` pulse with a colour; `hud.ts` `issueHold` / `issueStop`. Size: S to M.
3. **Good news in green.** "Reinforcements landed" and "Research complete: Javelin unlocked" as green lines with a rising chime; tap jumps to the pad. Where: `alerts.ts:55` (let the two sim kinds through), a `good` style beside `.alert-toast` in `styles.css:2575`. Size: S.
4. **Idle-worker button.** A small tile by the resource bar with a count; tap cycles through idle miners and haulers and centres on each. Where: `hud.ts` beside `workersValue`. Size: S.
5. **A results screen worth winning for.** Add enemy units destroyed, count the tiles up, award one to three stars from time and losses, show "New best" against the stored best time, and make the loss line specific. Where: `screens.ts:1219-1241`. Size: M.
6. **Feel the long press.** A ring that fills under the finger over 400 ms and a haptic tick when the box arms. Where: `input.ts:820-829` plus one absolutely positioned div like `.selection-box`. Size: S.
7. **Resources that react.** Tick the ore number up instead of swapping it, float "+50" when a hauler delivers, shake a card and flash the ore counter red when a buy is short. Where: `hud.ts:771-772`, `buildDrawer.ts:308-311`. Size: S.
8. **Minimap as a command surface.** Hold the minimap with units selected to send them there (touch has no minimap order today), and a compass tap to face north. Where: `hud.ts:1486-1552`. Size: S.
9. **One tap to the first lesson.** On a fresh device the lit title button reads "Play training" and opens the first briefing. Where: `screens.ts:229-232` using `getMissionList`. Size: S.
10. **Group tiles that tell a story.** A thin health bar on each tile and a red pulse when that group is taking damage, so a glance at the bottom strip says which squad needs help. Where: `hud.ts:782-806` (`refreshGroups`), `styles.css:2890`. Size: S to M.
