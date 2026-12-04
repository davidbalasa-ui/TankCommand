# Requirements

| ID | Description |
| --- | --- |
| SIM-01 | Same seed and command list produce the same world hash after 10,000 steps. |
| SIM-02 | Different seeds produce different world hashes after 100 steps. |
| SIM-03 | World stepping does not mutate its input and accepts frozen input. |
| SIM-04 | Counter commands apply only on their tick and past ticks are ignored. |
| SIM-05 | Command validation rejects malformed commands. |
| SIM-06 | Fixed-step loop accumulates, caps and ignores invalid elapsed time. |
| SIM-07 | Seeded RNG is reproducible, resumable and respects exclusive upper bounds. |
| ASSET-01 | The real asset manifest validates. |
| ASSET-02 | Manifest rejection cases name the offending asset id. |
| ASSET-03 | Every manifest file exists and matches the recorded byte size. |
| ASSET-04 | Concurrent loads for one asset share one fetch. |
| ASSET-05 | Failed loads are not cached and can retry. |
| ASSET-06 | Refcounting keeps cached assets until final release and disposes once. |
| ASSET-07 | Preload reports progress, caches successes and reports every failure. |
| ASSET-08 | Byte size mismatches reject with AssetLoadError. |
| ASSET-09 | Credits check passes on committed files and fails when the manifest changes. |
| ASSET-10 | The browser loads the real tank model through registry, loader and GLTF decoder. |
| DATA-01 | The placeholder unit table loads against the real asset manifest. |
| DATA-02 | Unit data validation rejects the specified malformed rows. |
| DATA-03 | Placeholder reporting lists placeholder rows and drops tuned rows. |
| SAVE-01 | Save round trip preserves deterministic simulation state. |
| SAVE-02 | Save decoding returns specific failure reasons and never throws. |
| SAVE-03 | Autosave rotation keeps three slots and identifies the newest. |
| SAVE-04 | Exceeding the byte cap rejects without destroying previous saves. |
| SAVE-05 | Web storage quota failures map to StorageFullError. |
| LIFE-01 | Lifecycle events deduplicate pause and map back to pause plus back. |
| WD-01 | Watchdog freeze and recover fire once per episode and reset on beat. |
| WD-02 | Suspended watchdog suppresses freezes and resets clocks on unsuspend. |
| WD-03 | Global error capture records errors and rejects promises. |
| WD-04 | A frozen sim records a freeze report at the 2 s threshold and shows the recovery screen, with all recovery controls, at the 5 s recover mark. |
| UI-01 | Every screen mounts and unmounts without leaving DOM nodes behind. |
| UI-02 | Overlays stack and back pops settings then pause to inGame. |
| UI-03 | Rapid repeated navigation to one screen mounts only one DOM root. |
| UI-04 | Every registered control id is listed in the control inventory file. |
| UI-05 | E2E controls meet touch target size and do not overlap across the main flow. |
| LINT-01 | Lint runs with zero warnings. |
| LINT-02 | Sim lint restrictions fire on sim files and not on render files. |
| LINT-03 | The sim TypeScript config excludes the DOM library. |
| REQ-01 | Requirement coverage passes and fails when an untested id is appended. |
| CI-01 | The GitHub workflow runs the full CI and E2E commands. |
| CAP-01 | Capacitor config has the required app id, web dir and no server url. |
| BUILD-01 | The built app uses relative asset URLs and copies public assets. |
| HOOK-01 | Production builds contain no test hook marker or window hook. |
| HOOK-02 | Test hook commands are validated and invalid commands do nothing. |
| REND-01 | The canvas is non-blank and frame count increases. |
| REND-02 | Hiding the page stops frames and resuming does not jump sim time. |
| PERF-01 | Sustained slow frames step quality down in order, fast frames step it back up, and quality never changes more than once per second. |
| MAP-01 | Same seed produces identical heights and different seeds differ. |
| MAP-02 | Start areas are flat and connected by an A* path. |
| MAP-03 | On every skirmish map, for any seed, ground units can drive between every pair of start positions (two- and four-side layouts). There are at least six skirmish maps, two of them for four sides. |
| MAP-04 | On every designed skirmish map, a normal-vs-normal AI match ends with a winner inside 30 game minutes (two seeds each). |
| MOVE-01 | A single tank ordered to a reachable point arrives within 0.5 units in time. |
| MOVE-02 | A tank ordered behind the ridge routes around it and never enters a blocked cell. |
| MOVE-03 | Orders outside the map are clamped and units never leave the map. |
| MOVE-04 | Twelve tanks ordered to one point settle without overlaps or active orders. |
| MOVE-05 | A destination inside a blocked area stops at the nearest reachable cell. |
| MOVE-06 | Commands for units the issuer does not own change nothing. |
| MOVE-07 | Units sent one by one to the same point settle round it instead of circling it forever. |
| CMB-01 | Turrets turn at their turn rate independently of the hull. |
| CMB-02 | A tank fires only when aligned and reloaded, with the configured reload interval. |
| CMB-03 | Damage uses armor with a minimum of one (and armor never stops more than 75% of a hit), HP clamps and wrecks expire after ten seconds. |
| CMB-04 | Terrain blocks direct fire while open ground does not. |
| CMB-05 | Inaccuracy produces misses while perfect accuracy does not. |
| CMB-06 | Splash damage hits every unit in range including friendly units. |
| CMB-07 | A skirmish ends with a result, a wipe yields a winner and simultaneous last kills draw. |
| CMB-08 | Each weapon fires in its own rhythm: a burst of shots at a set spacing, then a reload; aircraft spend one ammo per burst; the fire-rate upgrade shortens only the reload. |
| CMB-09 | Every armed unit and turret in the game data has a distinct firing pattern fitted to its role (scouts rapid and light, heavy tanks one big shot, artillery three-shell salvos). |
| CMB-10 | A shot that misses never flies on far out of range: an indirect shell bursts on the aimed point, a direct shot ends at 1.2x its weapon range (or the aimed distance when longer). |
| CMB-11 | A turret with no target for a few seconds turns back to face along the hull. |
| DET-01 | Scripted battles are bit-identical across runs and save/load. |
| CAM-01 | Camera target, distance and pitch clamp and interpolate. |
| CAM-02 | The camera never goes below terrain plus three units. |
| CAM-03 | Fully zoomed out on the phone viewport, all four map corners are on screen. |
| CAM-04 | Every map corner can be brought into the centre half of the screen at min and max zoom; the view never leaves more than a quarter screen of empty space. |
| INP-01 | Ground picks land within one unit of the picked point at multiple camera settings, and a right-click issues a move whose target is that point. |
| INP-02 | Box selection selects exactly the own tanks inside the box. |
| INP-03 | Clicking an enemy with a selection lowers its HP. |
| INP-04 | Camera pan, zoom, rotate and edge clamping work by keyboard, mouse and touch. |
| INP-05 | HUD button presses never issue map orders. |
| PLAY-01 | Full skirmish flow reaches results and Play again starts a fresh 4v4 match. |
| PLAY-02 | A real drag-select then right-click on a visible ground point moves every selected tank. |
| VIS-01 | The in-game view renders the 8-unit battlefield with many colours. |
| VIS-02 | At the default camera a player tank projects to at least 30 px on its longer side. |
| TCH-01 | One-finger drag pans the camera from any start point (ground, unit, sky, map edge); ground under the finger moves with it when pickable. |
| TCH-02 | Pinch zooms around the midpoint; twist rotates; both in one gesture; lifting a finger never issues an order. |
| TCH-03 | Two-finger tap deselects; double-tap selects same-type units on screen; long-press-drag box-selects. |
| TCH-04 | No page scroll, browser zoom, text selection or context menu during any gesture. |
| MM-01 | Minimap shows terrain, own and visible enemy units, and the camera footprint, and updates as the camera moves. |
| MM-02 | Tapping/clicking or dragging the minimap moves the camera target to that map point; right click orders a move. |
| HUD-01 | Command bar buttons (attack-move, hold, stop, queue, groups) work by touch and are hidden and disabled with no selection; the grid shows only commands the selection can use (UI redesign v1). Nothing unusable is on screen: Build opens by tapping your landing pad, Base by tapping another of your structures (or from Build); the drop chip shows only while drops are due or kits wait; empty group tiles show only while Set group is armed; the alerts bell shows only once there are alerts; Deploy shows only for a deployable selection. |
| HUD-02 | On phone, tablet and desktop, no two HUD elements overlap, touch targets are ≥ 44×44 px and text is ≥ 12 px (measured from bounding boxes in e2e). |
| HUD-03 | Left-handed layout (set in Settings) mirrors minimap, groups, command grid and dock, and persists across reload. |
| HUD-04 | Selection panel shows selected units and narrows selection on tap. |
| ORD-01 | Hold: unit fires at enemies in range and never moves, even when attacked. |
| ORD-02 | Attack-move: unit moves to the point but engages enemies met on the way, then continues. |
| ORD-03 | Queued waypoints are followed in order and shown on screen. |
| ORD-04 | Units that cannot hit an attack target (unarmed workers, ground-only guns against aircraft in flight) ignore the order and keep their job; if none can, the order is refused with a reason. |
| ORD-05 | Repeating an attack order on the same target changes nothing (the unit keeps its speed and route); a new target re-plans without stopping the unit. |
| ORD-06 | Patrol: combat units drive back and forth between where they were and the tapped point, attack-moving both ways, until given another order. |
| ORD-07 | Deploy on several packed vehicles at once: each one that has no room where it stands drives to the nearest free spot and unpacks there. |
| ORD-08 | Tanks keep their long hulls apart (nose to tail as well as side by side) and parked tanks do not sit inside buildings. |
| GRP-01 | Control groups 1–5 by touch and 1–9 by keyboard: assign, select, double-select centres camera. |
| GRP-02 | Holding a filled group tile opens a small menu to save the selection over it or clear it; a cleared tile goes back to "hold to save". |
| DESK-01 | Right/middle-drag pans, Alt+drag and Q/E rotate, wheel zooms to cursor, H/S/A keys work. |
| GAME-01 | Pause stops the sim tick and refuses orders; backgrounding and the back button auto-pause. |
| GAME-02 | Speed settings change the sim rate by the stated multipliers. |
| SAVE-06 | Manual save/load in 5 slots restores an identical world hash. |
| SAVE-07 | Autosave rotation survives relaunch and never overwrites the newest autosave first. |
| SAVE-08 | Load returns typed results; corrupt and incompatible saves show a clear message and never crash. |
| SAVE-09 | Resume-last-game offered on start when an autosave exists; quit asks to save. |
| SAVE-10 | Web export/import round-trips a save; storage-full shows a message. |
| SAVE-11 | Restart and Retry rebuild the match being played, also after loading its save: a mission keeps the save's difficulty, a skirmish the setup its save carries (an old skirmish save without one offers no Restart). Restart and Quit without saving drop the match's autosaves, so Continue never offers it. |
| SET-01 | Every setting persists across reload and takes effect immediately. |
| AUD-01 | Every listed event plays a sound; order acks don't repeat the same variant twice in a row; volumes apply live. |
| AUD-02 | No audio starts before the first user gesture. |
| HAP-01 | In the Android app, selection, orders and alerts give a light vibration through the official `@capacitor/haptics` plugin; the Haptics setting turns it off; the web build never vibrates, and a missing or failing plugin is ignored. |
| ALRT-01 | Each alert type fires on its event, is rate-limited, and tapping it moves the camera to its location. |
| ALRT-03 | A merged "under attack" line counts the distinct units hit, not the number of hits. |
| BUG-01 | Bug report screen collects the fields and saves a report file without any network request. |
| BUG-02 | Send posts the report (the form's text, device and app info, log, optional save) to https://tankcommand.vercel.app/api/bug-report from the web build and the Android app and says it was sent; offline, unreachable, not configured (503) or refused, it saves the report file on the device instead and says it was saved but not sent. |
| BUG-03 | The api/bug-report function validates and size-limits the report, drops unknown fields, scrubs email and IP addresses, rate-limits per IP in memory only (salted hash, never stored), allows only the web and Capacitor origins (CORS), answers 503 without GITHUB_TOKEN/GITHUB_REPO, and otherwise opens a GitHub issue labelled bug-report. |
| IAP-01 | One data table (src/data/fullGame.ts) decides the free download: all training, the first 5 missions of each campaign and the Cinder Basin and Lakeside Crossing skirmish maps; everything else needs the full game unlock, and the unlock opens all of it. |
| IAP-02 | The `full_game_unlock` purchase (Google Play Billing, non-consumable): in the app `isUnlocked` answers from a flag cached in Preferences and a restore at startup refreshes it (a refund relocks, an unreachable Play changes nothing); buy and restore report unlocked, cancelled, pending, not owned or unavailable; store calls run one at a time; on the web everything is unlocked unless the test hook overrides it. |
| IAP-03 | Locked missions and skirmish maps show a lock and "Full game"; tapping one opens the unlock screen (price from the store, pitch, Buy, Restore purchases, Back), Back returns to the list, and Settings offers Restore purchases; controls meet the touch-size rules on the phone. |
| PRIV-01 | A plain-language privacy policy is served at /privacy.html (https://tankcommand.vercel.app/privacy.html) and the Privacy buttons in Settings and Credits open it. |
| ECO-01 | Ore is credited only when a miner's load reaches a pad; amounts match load size exactly. |
| ECO-02 | Deposits are finite, reach zero and stay empty; the miner stops and reports it. |
| ECO-03 | Metal is credited only when a tug delivers a container to a pad; killing the tug loses the load. |
| ECO-04 | Income stops entirely when every miner and tug is dead. |
| ECO-05 | Resources never go negative under any command sequence (property test with random commands). |
| ECO-06 | Miner salvage refunds exactly the data-sheet percentage. |
| ECO-07 | A hauler serving a metal station keeps looping station, pad, station: a station centre it cannot drive onto still counts as reached once it holds at the end of a path planned into reach. |
| ECO-20 | A destroyed miner or hauler spills its cargo as loose canisters (at most one hauler load-unit each) that any side's hauler can collect and deliver. |
| ECO-21 | Loose canisters are capped at LOOSE_CANISTER_MAX on the map (oldest crumble first) and crumble when their time runs out. |
| ECO-22 | An empty hauler raids a hostile side's canister pile at a deposit within STEAL_RANGE. |
| DROP-01 | Buying deducts the full cost at order time; unaffordable, unknown, over-cap and no-pad orders are refused with a reason. |
| DROP-02 | Cancelling a queued item refunds the full cost; delivered items can't be cancelled. |
| DROP-03 | Units are delivered beside the chosen pad after the delivery time; with no pad they wait. |
| DROP-04 | Structure kits are placed only on valid ground; metal stations only on metal deposits. |
| MATCH-01 | Destroying every enemy pad and fighting unit triggers victory; losing your own triggers defeat. |
| MATCH-02 | Results screen shows outcome, time, units built/lost and resources gathered. |
| MATCH-03 | In skirmish, once the map's ore is mined out, a side that keeps a pad but has no fighting units, nothing on the way and no money (counting refunds) for any fighter is eliminated; missions keep the pad rule. |
| HUD-05 | Top bar resources update live; build menu shows cost, time, locked reason, queue and cancel, usable by touch on the phone. |
| HINT-01 | Hint bubbles grow to fit their text on a phone screen instead of cutting it off, and every mission objective, mission message and help hint stays within the word limits set in src/ui/textLimits.ts. |
| PART-01 | Model parts with anim extras (spin or swing about their own axis) move only while their condition holds (always, mining, working, moving), use busySpeed while working, and a spinning TurretPivot is never aimed. |
| PART-02 | Firing parts play on each shot the unit fires: recoil parts (telescoping barrels) slide back and return, launch parts (missiles) fly out, vanish and reload, swing and slide snaps (lids, pod nods) kick and settle, and the model's scene fire kick rocks the hull away from the gun. A shot plays the parts whose delay falls on its place in the art's firing cycle. Low quality skips the snaps but keeps barrels and missiles. |
| PART-03 | Artillery shells (Longbow, Mortar Beast) leave from the barrel tip (the base of the muzzle-flash mesh) and fly a ballistic arc onto the burst point, never backwards, even at point-blank range. |
| PAN-01 | A flick of the map keeps the camera gliding after the finger lifts and slows it smoothly to a stop; a finger that rests before lifting, or a new touch, stops it. Two fingers moving together pan the map. |
| TITLE-01 | The title screen shows a live skirmish behind the menu: raids keep arriving at a Terran pad and its defenders, the fight never ends and nothing in it is saved or scored. |
| DET-02 | Economy and drops keep determinism and survive save/load mid-delivery with an identical hash. |
| DIP-01 | Relations exist for every side pair, default per setup, saved and deterministic; allied/neutral/hostile queries are the only way the sim decides who is an enemy. |
| DIP-02 | Units auto-engage only hostile targets; neutral sides are never auto-attacked; allied fire including splash never damages allies. |
| DIP-03 | Damaging a neutral side's unit turns that neutral hostile toward the attacker only (and its group); `diplomacy.set` changes relations; forgiveness timer works. |
| DIP-05 | A world with three armed sides and one neutral side runs, ends correctly (neutral sides never decide victory, team victory works) and keeps its hash across save/load. |
| FOG-01 | Each cell is unexplored, explored or visible per side; explored cells stay explored. |
| FOG-02 | Hills block sight: a unit behind a ridge is not visible to an enemy on the other side. |
| FOG-03 | Enemies inside sensor range but outside sight appear only as anonymous contacts; radar extends it. |
| FOG-04 | Stealthed units are never contacts and are visible only within the reduced range. |
| FOG-06 | `perceivedUnits` returns only visible units, contacts and remembered structures and never leaks hidden data. |
| DIP-04 | Allied sides share vision; neutral and hostile do not. |
| DET-04 | Vision is deterministic and survives save/load with an identical hash. |
| FOG-05 | A hidden enemy is never drawn, pickable, shown on the minimap, or listed by any player-view API. |
| AI-01 | AI issues only validated commands through the command channel; it can't create units, resources or vision. |
| AI-02 | AI decisions use only perceived data: moving a hidden enemy unit never changes the AI's command output. |
| AI-03 | AI spending never exceeds its income plus starting resources over a whole match. |
| AI-04 | Every one of 10 fixed-seed AI-vs-AI matches ends with a winner before 45 game minutes (placeholder). |
| AI-05 | An AI side with no pads and no fighting units is declared eliminated. |
| AI-06 | Against an idle player the normal AI destroys the player's pad within 20 game minutes (placeholder). |
| AI-07 | Hard beats easy in at least 8 of 10 fixed-seed matches. |
| AI-08 | No unit stays stuck longer than the re-plan time in any of the 10 matches. |
| AI-09 | The AI never attacks allied or neutral units and attacks a neutral side only after it is hostile; with three sides it handles two hostile opponents. |
| AI-10 | With aviation researched, the AI builds an air base, buys aircraft and launches them at enemy targets; interceptors go after enemy aircraft near its base. |
| AI-11 | Hard beats normal in most fixed-seed matches, playing either side. |
| AI-12 | A defender that locked onto a raider breaks off once it is far from home, instead of chasing it into the enemy base. |
| AI-13 | Once every ore field is mined out the AI buys no more workers or stations, spends its last ore on any fighter it can afford (no reserve), and then attacks with whatever army it has left instead of idling at home. |
| AI-14 | The AI only orders a unit to attack targets its weapon can hit (no ground guns after aircraft in flight). |
| AI-15 | Units the AI sends home (a returning scout, a retreating group, a recalled defender, units in a kit's way) park past the pad's rally point, never on the landing pad. |
| AI-16 | Fresh units the AI sends to attack join the group already out fighting instead of replacing it, and a scout already fighting is not called home. |
| AI-17 | The AI plays differently from one world seed to the next (attack timing and size, approach route round either side on open ground, unit mix, which of several comparable targets it hits, scout route) using only its own seeded random stream; every range is centred on the plain behaviour so each difficulty is as strong on average. |
| DET-05 | AI-vs-AI matches are deterministic: same seed, same hash; save/load mid-match keeps the hash. |
| DET-08 | Every mission attempt (start, retry, next) gets a new world seed, kept in the world and its saves; the map and the mission's scripted units, triggers, waves and reinforcements are the same for every seed, and the same seed gives the same hash. |
| TER-01 | Maps may have lakes and rivers; tracked units cannot enter water except at fords, hover and air units can. |
| TER-02 | Map features are saved with the world and regenerate to the same terrain and hash on load. |
| AIR-01 | Aircraft can only be bought with a free air base slot and are delivered parked at a base. |
| AIR-02 | Aircraft launch, burn fuel, return when fuel is short or ammo is empty, rearm at base, and crash if they run dry away from any base. |
| AIR-03 | Weapons honour their target list: ground-only weapons cannot hit airborne units, parked aircraft count as ground. |
| AIR-04 | Fighters can shoot air; bombers never target air. |
| AIR-05 | Aircraft ammo is spent one per attack run (one per shot for single-shot weapons, one per burst otherwise) and an empty aircraft stops firing. |
| AIR-06 | Interceptors (air-only weapons, e.g. the Arcadian Dragonfly) never fire at ground units or structures; the computer buys them only against enemy aircraft and never sends them on ground strikes. |
| MSN-01 | Mission files validate against the schema; an invalid file is rejected with the field named. Every unit and structure type named in a trigger condition, a spawn or a buy list must exist in the loaded data (buildMissionWorld throws on a typo). |
| MSN-02 | Every condition and action type has a unit test that fires it. |
| MSN-03 | Each placeholder mission can be won and lost by a scripted command stream (headless). Training lessons are the exception: they cannot be lost (TRN-02). |
| MSN-04 | No placeholder mission can reach a state with no way to win or lose. |
| TRN-01 | Five training lessons in order (drops, mining, combat, research, air), each on a training map with no time limit, are won by the scripted beginner in a few minutes. |
| TRN-02 | A training lesson cannot be lost: a player who does nothing for ten minutes is never defeated. |
| TRN-03 | A lesson shows only the current step's goal ring; later steps' rings appear once the step before is done. |
| TRN-04 | The training chain holds exactly the five lessons. |
| TRN-05 | A lesson cannot soft-lock: a player who spends all ore on the wrong things at the start of each step still wins, because Command tops up the ore a step needs while the step is open and its item is unaffordable (a lost Javelin or Falcon is replaced the same way). Dragonflies that crash for lack of fuel before a Javelin arrives are sent again. |
| MSN-05 | Completing a mission unlocks the next; progress persists across reload; reached missions can be replayed. |
| MSN-06 | Objectives sheet and trigger messages work by touch on the phone. |
| MSN-07 | A neutral armed side turns hostile when attacked and fights back; `unitsAlive` fails the mission; `setRelation` and `relationIs` work. |
| MSN-08 | Goal areas the player must reach (areaEntered for the player's side, unitEscorted) are drawn on the ground and minimap until their trigger fires. |
| SKR-01 | Skirmish setup options all take effect, with 1 or 2 AI opponents (David 2026-11-11: at most two AI sides of 64 units; approved UI redesign v1 shows 1 AI / 2 AI). A map seats one side per start: two-player maps offer 1 AI; four-player maps offer 1 or 2 AI and are labelled "Up to 3 sides" (3 AI would mean 4 × 64 = 256 units, past the 192-unit stress test, C-08). Side 3 takes start 3, equally far from sides 1 and 2; start 4 stays empty. |
| SKR-02 | Every side starts with the same layout of tanks, miner and tug round its pad, turned to face the middle of the map. |
| DET-07 | Trigger state survives save/load with an identical hash. |
| DET-06 | Air and water scenarios are deterministic. |
| RES-03 | (Overhaul step 4) Research needs no building and runs one at a time per side; a locked card starts it, queueing a missing parent first; each step is paid as it starts and refunded on cancel; old saves convert to the new tree. |
| PACK-01 | (Overhaul step 5) Every structure except the landing pad lands as a packed vehicle at about 40% health, drives by itself to a suggested spot (metal station: nearest free metal site; tower: beside the pad toward the enemy) and unpacks there. |
| PACK-02 | (Overhaul step 5) A move order on a packed vehicle makes that spot (or the nearest free one) its unpack spot; stop keeps it packed; packed vehicles never count toward the unit cap. |
