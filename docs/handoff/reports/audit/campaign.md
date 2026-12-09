# TankCommand audit: mission content (training, both campaigns, briefing/debrief screens)

Reviewer scope: `src/data/missions/` (5 training + 44 campaign JSON, `campaign.ts`, `training.ts`), `src/data/missions.ts`, `src/data/maps.campaign.json`, `src/sim/triggers.ts`, `src/sim/missionSchema.ts`, and the mission-facing parts of `src/ui/screens.ts`, `src/ui/hud.ts`, `src/app.ts`.

Method: every mission file was read in full (compact dump of sides, units, structures, objectives, every trigger and every line of text). A static cross-check script confirmed tags, objective ids, sides and coordinates. Unit, structure and research data were read to check ranges, speeds, costs and fuel against what the text claims. Nothing was run: no tests, no build, no play session. Balance statements are therefore reasoning from the data, not measured win rates. Where a finding depends on runtime behaviour I could not observe, it says so.

## 1. Score: 5 / 10

The scripts are technically clean (no dangling tag, objective or unit reference in 49 files) and the human campaign has real mission variety, but 13 of the 22 Arcadian missions are byte-for-byte reskins of the Terran ones, 34 missions have a fail timer the player is never shown, and no mission has any payoff line when you win it.

What moved it up from 5: clean references, a coherent rift/Shard arc with foreshadowing (mission 12's "crystal spires" line), and several genuinely different mission shapes (boss tour with reveal flags, twin-colony hold, three-way spire fields, convoy chase).
What moved it back down: the mirror campaign, the hidden timers, the silent wins, the ambush rings drawn on the map, and tutorial lines that are overwritten before they can be read.

## 2. All issues, ranked by how much a player would notice

Compass convention used by the text: +x is east, -z is north.

### TOP 10

**1. TOP 10. 13 of 22 Arcadian missions are identical to the Terran ones. FEEL, high.**
Location: `src/data/missions/campaign/alien_01, 02, 03, 05, 08, 09, 10, 11, 12, 13, 14, 15, 20` against the same-numbered `human_*` files. After swapping faction names in unit ids, the units, structures, coordinates, trigger timings, wave sizes, time limits and starting ore are identical; `alien_07` is 97% the same (one objective removed). All 22 pairs use the same map with the player in the same corner.
Why a player notices: someone who finishes the Terran campaign and starts the Arcadian one replays "four tanks to the outpost", "bank 400 ore", "hold six minutes", "three hidden posts", "shell the hill", "boss tours the valley for ten minutes" with the same waves arriving at the same second from the same direction. Even the UI coaching is copied into the Matriarch's mouth. This is the single clearest "a machine made this" signal in the game. Units are also stat-identical (Lumen = Lancer, Aegis = Bulwark, and so on), so nothing plays differently.
Fix: the nine missions that already differ (04 Prey, 06, 16, 17 The Disc, 18 Orbital Relay, 19 Shard Song, 21, 22) show the right approach. Cheapest wins for the other 13: start the Arcadians from the opposite corner (they are the invader, so they should attack toward the south-west colonies, not from them), flip hold missions into the assault side of the same battle (alien 03 = attack the outpost the humans held in human 03; alien 11 = be one of the five waves at Tallis), and change wave composition to lean on Darters and Gliders.

**2. TOP 10. 34 missions have a time limit that is never shown or mentioned. BUG, high.**
Location: `timeLimitSec` in every campaign file except the six hold missions; enforced at `src/sim/triggers.ts:322-326`; nothing in `src/ui/` reads `timeLimitTicks` (the only clock is "Match time" in the pause menu, `src/ui/screens.ts:913-917`). Only missions 13 mention a time at all.
How it triggers: play `human_07` (limit 2400 s) or `human_02` (900 s) slowly. At the limit the mission ends with "Time ran out." (`src/app.ts:1905`) with no warning. Nothing in the briefing, objectives sheet or HUD said there was a limit.
Fix: either remove the limits from missions where they are only a softlock guard, or show a countdown chip beside the objective line when under 3 minutes and add the limit to the briefing ("You have 25 minutes").

**3. TOP 10. Hold missions have no on-screen countdown. FEEL, high.**
Location: `human_03` (6 min), `human_11` (10 min), `human_18` (12 min), `alien_03`, `alien_11`, `alien_19`; HUD objective line `src/ui/hud.ts:1281-1320`.
Why a player notices: the objective reads "Hold the outpost for 6 minutes" and never changes. The player cannot tell whether one minute or five remain without pausing and doing arithmetic on "Match time". The tension of a hold mission is the clock, and it is invisible.
Fix: when the active objective's trigger is a plain `time` condition, render "Hold the outpost: 4:12" in the objective line. Also announce waves ("Wave 3 of 5").

**4. TOP 10. Ambush trigger zones are drawn as goal rings. BUG, high.**
Location: `src/sim/triggers.ts:362` and `:377` (every unfired `areaEntered` for the player's side becomes a marker unless the trigger loses the mission); `human_06_heavy_metal.json:136, 178, 220` (amb1, amb2, amb3) and `alien_06_shell_and_spine.json:166, 194`.
How it triggers: start Heavy Metal. The map and minimap show four pulsing rings with beams: the real goal at (72,-72) and three radius-18 rings at (-30,30), (10,-10), (50,-50), which are exactly where the "ambushes wait in the gaps". The surprise is spoiled and the player cannot tell which ring is the relay.
Fix: skip triggers whose actions include a `spawn` for a side hostile to the player, or add an explicit `marker: false` flag on the trigger.

**5. TOP 10. Winning a mission has no payoff: no line, no debrief. FEEL, high.**
Location: results screen `src/ui/screens.ts:1186-1217`: on a win the only text is the mission title again. No win trigger in any of the 44 campaign missions carries a message (for example `human_13_the_matriarch.json` trigger `boss`, `human_22` trigger `hive`).
Why a player notices: you hunt the Matriarch for ten minutes, her tank dies, and the screen cuts to "Mission complete / The Matriarch / Units built 6". Nobody reacts. The same for closing the rift until the epilogue paragraph. Story beats are told in the next briefing instead, so the player never feels the win.
Fix: add an optional `debrief` string per mission, shown on the results screen where the title is now, and hold the win for about 3 seconds so a final radio line can play ("Aegis is burning. She's gone. All units, she's gone.").

**6. TOP 10. Training lines are overwritten by the top-up message before they can be read. BUG, medium.**
Location: `src/ui/hud.ts:1288-1300` shows only the newest message; training top-up triggers fire in the same tick as the step message.
How it triggers: in Training 1, buy the Lancer and two Outriders (250 ore spent, 0 left), then drive into the ring. Trigger `drive` posts "Nicely driven..." (`training_1_drops.json:257`) and in the same pass `towerTopUp1` (`:286`) posts "Command has topped up your ore for this step.", which is the only one displayed. The same collision happens on the default path in Training 4 (station costs 200 of 250, so `researchTopUp1`, `upgradeTopUp1`, `javelinTopUp1` each fire with their step) and in Training 5, where "Arcadian Dragonflies overhead!" (`training_5_air.json:120`) is replaced at once by the top-up line.
Fix: make top-ups silent (grant only), or queue messages in the HUD and show each for a few seconds.

**7. TOP 10. Fun edition: all text still says "Terran", "Colonel", "Coalition". FEEL (edition), high for Fun players.**
Location: `src/ui/screens.ts:40` (`FACTION_NAMES.human = 'Terran Coalition'`, used on campaign select `:300`, title `:229`, skirmish `:487` with a blue dot); "Terran" appears 25 times across 19 Arcadian mission files plus `human_19_dead_zone.json:6` ("Arcadian or Terran"); "Col. Daska" is the speaker of every human-campaign line; `alien_13` is "The Iron Colonel"; `alien_20-22` say "the Coalition", "mercenary company", "citadel"; `alien_01` says "A Terran outpost".
Why a player notices: in `?edition=fun` the player commands purple Xylos but is briefed as a Terran colonist by a human colonel, and the Arcadian campaign's enemy is "Terran" while the screen shows purple aliens. Only art is swapped (`src/assets/edition.ts`).
Fix: put `{human}`, `{humans}`, `{humanLeader}` tokens in mission text and resolve them per edition at load in `src/data/missions.ts`; make `FACTION_NAMES` a function of edition. Fun needs its own leader name and its own word for "colony".

**8. TOP 10. Scripted enemy aircraft fly one sortie and then sit parked forever. BUG/FEEL, medium.**
Location: `human_15_wings.json` (triggers raid1, raid2, sky at `:145-250`), `alien_15`, `human_16` patrol (`:210`), `alien_16`, `human_17` (s0-s3); `src/sim/air.ts:147-198` returns and parks aircraft, and the only relaunch is in the AI (`src/ai/ai.ts:488-513`), which does not run for `controller: "none"` sides.
How it triggers: in Wings, the two raiders at 90 s make one pass (60 s of fuel), fly back to the enemy Aerie at (68,-68) and never take off again. The objective "Destroy the four enemy raiders" then means driving across the map to shoot parked planes. The briefing says "clear four Arcadian raiders out of the air" and "we need the sky". I could not watch this happen; it is read from the code paths above.
Related: in Saucer Season, Discs keep spawning from (58,-58) after both Aeries "they fly from" are destroyed; with no home they crash when fuel runs out (`air.ts:173-176`), which counts toward "Shoot down six Discs". In Training 5 the Dragonflies have no base and fall out of the sky by themselves after 60 s whether or not the Javelin has fired.
Fix: give scripted aircraft a repeat trigger that relaunches them (`spawn` fresh pairs or add an `airLaunch` action), stop the Disc waves when the Aeries die, and say in the objective where the raiders are once they land.

**9. TOP 10. The campaign re-teaches the tutorial, twice. FEEL, medium.**
Location: `training_2_mining.json` (bank 400 ore), `human_02_ore_line.json:71` (bank 400 ore), `alien_02` (bank 400 ore); `training_4_research` vs `human_08_quiet_fields` vs `alien_08` (build a Metal Station, research one thing); `human_01`/`alien_01` first line is "Tap All army, then tap the ground to move."
Why a player notices: a player who does Training and then a campaign banks 400 ore in two consecutive sittings with one raid of two scouts in between. Mission 8 can be finished in about two and a half minutes with no shot fired (50 metal at 1.5/s plus a 30 s research), which is before its optional "scouting party" even spawns at 240 s.
Fix: make missions 1-3 assume training (or skip the coaching lines when training is complete), give mission 2 a real twist (ore field is across the map, or raids target the Hauler), and move mission 8's raid to 60 s so the "quiet" breaks while the station is still driving.

**10. TOP 10. Mission 4 undoes mission 3 off-screen. FEEL, medium.**
Location: `human_04_first_strike.json:6`: "The outpost fell to a night attack while we regrouped at the landing field".
Why a player notices: the player has just held that outpost for six minutes and been told "Mission complete". The next screen says it was lost anyway while they were away. The Arcadian side has the same seam: `alien_03` "The outpost is ours", `alien_04` "the Terrans crept back into the outpost".
Fix: let the win stand. For example: "Halden held, so they went round it: a Landing Ring is going up on the ridge behind the outpost. Take it down before it finishes."

### Remaining issues

**11. Metal has almost no use in the campaign. FEEL, medium.**
Every mission starts with the research for its roster already done (`researchDone` on the player side) and the buy list is fixed by `available`, so research cannot unlock anything except in mission 8. Yet `human_04` has an optional "Build a Metal Station" (`:114`) with no lab and nothing to spend metal on, and `human_12` is a whole mission about seizing three seams "to feed their research" (`:6`) when the player has nothing left to research. Metal only buys the three upgrades. Fix: leave one or two nodes for the player to research in each act (for example Hover Drive in 10, Aviation in 15), or pay out seams as ore in mission 12.

**12. One voice per campaign, and it only gives instructions. FEEL, medium.**
85 messages across 44 missions; 17 missions have exactly one (the intro), including the 40 to 60 minute base assaults (`human_07`, `14`, `20`, `21`, `alien_07`, `14`, `20`, `21`). Col. Daska never says anything that is not a tip. The Matriarch has a voice in briefings ("Wake, young brood-mind", "Feed them to the brood") but then says "Tap All army, then tap the ground to move" (`alien_01_first_seed.json:100`) and "tap the locked Weaver in Build to research it" (`alien_08`). A test enforces the single speaker (`tests/unit/campaignStory.test.ts`), so this is by design, but it reads flat. Fix: move UI coaching to an unnamed "Hint" speaker, and give Daska and the Matriarch two or three reactive lines per mission (first loss, halfway, last enemy).

**13. Briefings are all the same size and shape. FEEL, medium.**
All 44 briefings are 21 to 47 words: situation sentence, new unit sentence, order. No briefing names the player, quotes anyone, or varies in length. The finale's briefing is the same weight as "bank 400 ore". Fix: let act openers and the finale run long, cut some to one line ("They're at the wire. Hold."), and put the new-unit note in a separate "New in Build" chip rather than in prose.

**14. Shard Song: the spires cannot reach the nest and actually help the player. FEEL/BUG, medium.**
Location: `alien_19_shard_song.json:6` ("Hold the nest ... against the Terrans and the spires both"), `:221` ("The spires are turning on us!"), optional `spires` `:191`.
Spires are at (-40,30), (-10,-10), (20,30), (30,-40), (60,-10) with range 18; the nest is at (82,-82), at least 67 units from the nearest. Side 2 and side 3 are hostile from tick 0, and the Terran waves run from (-80,80) to (82,-82), within range of three spires. So the "turn" at 120 s changes nothing for a player who stays home, and completing the optional "Shatter all five spires" removes the thing that is thinning the waves. Fix: at 120 s spawn two spires near the nest (the schema allows spawning units only, so this needs a structure spawn action or pre-placed spires that start neutral inside the base), or route the waves from the north-west so they miss the field.

**15. Mission 20 is called "Brood War" but the broods are allies. FEEL, low-medium.**
Location: `human_20_brood_war.json:6, 52, 62` (both AI sides on `team: 2`). "Two broods ... each on its own" suggests rivalry; in play they never fight each other. Same for `alien_20` "Two Banners". The title is also the name of a well-known RTS expansion. Fix: set 2 and 3 hostile to each other so the player can bait one into the other, and rename.

**16. "Destroy every enemy unit and building" with fog on. FEEL, medium.**
Location: `human_04` trigger `baseDown` (`:201`, `allDestroyed side 2`), `human_07` objective `all` (`:177`), `human_01`/`alien_01` `clear`. Against an AI side that buys Sifters and Ferriers, the last ten minutes can be a hunt for one worker at a far ore field. `human_07` also lists "Destroy the Landing Ring" and "Destroy every enemy unit and building" as two primaries when the second contains the first. Fix: win on pad plus combat units, or reveal the last three enemy units.

**17. Mission 7 is probably a walkover as the first base assault. FEEL, medium (reasoned, not measured).**
`human_07`/`alien_07`: six light tanks, a heavy and 800 ore against an Easy AI with 100 ore, three light tanks and one turret. An attack-move at tick 0 should end it before the advice "Mine, build up, then strike" matters. The next AI mission (14) jumps to Normal with two guns and a missile tower. Fix: give the nest a second gun and 300 ore, or delay the player's heavy until 3 minutes.

**18. The finale may be easier than the mission before it. FEEL, low-medium (reasoned).**
`human_21`: 1600 ore, Hard AI with 800 ore, five spires. `human_22`: 2600 ore, Hard AI with 500 ore, and eight free tanks (worth 1600 ore) dropped when the Shard dies (`:328`). `alien_22` hands over the same eight tanks at 600 s for doing nothing (`:314`). Fix: tie the reserves to something earned and raise the hive's stock.

**19. Vesper Falls: "the swarm needs it whole" has no consequence. FEEL, low-medium.**
`alien_22_vesper_falls.json:309`. The Shard is hostile, destructible and not in any objective. Destroying it changes nothing. Fix: add a failing condition or an optional "Leave the Shard standing" that the epilogue acknowledges.

**20. Optional objectives are not recorded or rewarded. FEEL, low-medium.**
Seven optionals (`human_04`, `08`, `09`, `16`; `alien_08`, `09`, `19`). The results screen (`src/ui/screens.ts:1199-1217`) does not list objectives, and progress stores only time and difficulty. Fix: list objectives with ticks on the results screen and show a star on the mission row.

**21. Mission 9's "camp behind the hill" is two tanks on bare ground. FEEL, low.**
`human_09_long_reach.json:204`, `alien_09`. Ring at (66,-66); the only things there are light tanks at (60,-60) and (70,-68). Fix: put a lab or radar there, or reword to "Scout the pass behind the hill".

**22. Mission 13: briefing says ten minutes, hidden limit is fifteen. Low.**
`human_13_the_matriarch.json:6` vs `:440` (`timeLimitSec: 900`). She actually leaves at about 9:40 (flee order at 560 s), so the text is right and the 900 s limit is dead weight, but it is the number a future countdown would show. Also the escape point (96,-96) is never marked; only the briefing's "north-east pass" says where. Same in `alien_04` and `alien_17`. Fix: set the limit to 600 and draw an "exit" marker in a different colour.

**23. Siege of Tallis: last wave comes from a direction Daska ruled out. Low.**
`human_11_siege_of_tallis.json:145` "Waves come from the east and north"; wave 5 (`:291-309`) spawns at (40,70), which is south-east. Could be a deliberate twist, but nobody calls it. Fix: "Last wave, and it's coming up from the south!"

**24. Two Fronts ends mid-fight. Low.**
`human_18_two_fronts.json`: wave 7 spawns at 660 s (`:447`), 190 units from Corran; heavies (speed 5) arrive at about 698 s and the mission is won at 720 s (`:513`) whatever is still shooting. Fix: win when 720 s has passed and the last wave is dead.

**25. Wings forces a five-minute minimum with dead air. Low.**
`human_15_wings.json:245` (`sky` needs tick 6020). If both first raiders are shot down at 100 s, nothing happens until 300 s. Fix: bring raid 2 forward when raid 1 is dead.

**26. "Your base was lost." in missions with no base. BUG, low.**
`src/app.ts:1906`. In `human_01`/`alien_01` (no pad, four tanks) losing all tanks gives reason `defeated`, shown as "Your base was lost." Fix: "Your forces were destroyed." when the side never had a pad.

**27. Counterpunch's "every building" list omits the Aerie/Airfield. BUG, low.**
`human_14_counterpunch.json:208-229`, `alien_14`. The condition names pad, turret, missile tower, radar, metal station and lab. The AI can buy an air base (`src/ai/ai.ts:424-433`); if it does, the mission is won with a building standing. Harmless, but the text is then untrue. Fix: add `air_base` to the list.

**28. Campaign select taglines do not match the game. FEEL, low.**
`src/ui/screens.ts:300-301`: "Hold the line with heavy armour" / "Strike fast with hover craft". Both sides have the same heavy tank and the same hover tank with identical stats, and both campaigns have the same holds and the same strikes.

**29. Naming drift. Low.**
- The Matriarch calls her own side "Arcadian" (`alien_15_hive_roost.json:6`), a name the humans coin in `human_02`.
- "Coalition", "mercenary company" and "citadel" first appear in `alien_20-22`; the human campaign never mentions any of them.
- File ids do not match titles: `alien_08_gene_vault` is "The Star Vault", `alien_15_hive_roost` is "Aerie".
- "Saucer Season" is a joke title in an otherwise straight campaign.
- `human_10` calls the new unit "Skimmers" while the enemy scout unit id is `light_skimmer` (shown as Darter); fine on screen, confusing in data.

**30. Unused tags. Low, no player impact.**
`metalHauler` in `human_08`/`alien_08` (`:99`), `squad` and `road` in `training_3_combat.json`.

**31. Mission list is a bare numbered list. FEEL, low.**
`src/ui/screens.ts:347-397`: number, title, Ready/Locked/Complete. No one-line hook, no act headings, no sense of where the Shard arc turns.

## Per-mission table

Fun is my estimate for a first-time player on Normal, from reading the script. H = `mission.human.NN`, A = `mission.alien.NN`.

### Training

| id | Gimmick | Problem | Fun |
|---|---|---|---|
| training.1_drops | Buy, queue, drive, place a gun | "Nicely driven" line overwritten by top-up (issue 6) | 5 |
| training.2_mining | Dig, second crew, bank 400, spend | Repeated by H02 and A02 | 4 |
| training.3_combat | Select, attack, attack-move, hold, groups; self-refilling squad | None found; best of the five | 6 |
| training.4_research | Station, metal, research, upgrade | Three step lines overwritten by top-ups | 4 |
| training.5_air | Airfield, anti-air, launch, strike | Dragonflies crash by themselves at 60 s; alert line overwritten | 5 |

### Terran campaign

| id | Gimmick | Problem | Fun |
|---|---|---|---|
| H01 signal_lost | Four tanks, three guards | Third tutorial; hidden 15 min limit; "base was lost" text | 4 |
| H02 ore_line | Bank 400 ore, one raid | Same as Training 2 | 3 |
| H03 dig_in | Six-minute hold, first gun | No countdown shown | 6 |
| H04 first_strike | First AI base, protect the Hauler | Undoes H03; pointless optional station; kill-everything in fog | 5 |
| H05 blind_ridge | Radar truck finds three hidden posts | Only one message; otherwise sound | 6 |
| H06 heavy_metal | Escort two Bulwarks through ambushes | Ambush zones drawn as goal rings (issue 4) | 6 (8 if fixed) |
| H07 landfall_broken | First full base assault | Likely trivial; duplicate objectives; one message | 5 |
| H08 quiet_fields | Build station, research Mender | Over in under 3 min with no fight; optional raid may never spawn | 3 |
| H09 long_reach | Artillery vs gun hill | "Camp" is two tanks | 6 |
| H10 river_run | Hover tanks cross the delta | None found | 7 |
| H11 siege_of_tallis | Five-wave, ten-minute hold | No countdown; wave 5 direction | 6 |
| H12 salvage_rights | Take three metal seams | Metal is useless to the player; nice Shard foreshadow | 5 |
| H13 the_matriarch | Boss tours the map, flagged by reveals | No payoff line; exit unmarked; limit mismatch | 8 |
| H14 counterpunch | Three-gap fortress, Normal AI | One message in up to 45 min; building list gap | 6 |
| H15 wings | First aircraft | Raiders park after one pass; 5 min floor | 4 |
| H16 bombing_run | Bombers vs guns, avoid missile towers | Enemy patrol flies once | 6 |
| H17 saucer_season | Shoot down Discs, then kill their bases | Discs spawn after bases die and crash alone | 6 |
| H18 two_fronts | Hold two colonies, alternating waves | No countdown; ends mid-fight | 7 |
| H19 dead_zone | Escort a radar truck through spires that shoot everyone | "Terran" in Fun; otherwise the best idea in the set | 8 |
| H20 brood_war | Two AI bases, one strong one weak | Broods are allies; one message in up to 50 min | 5 |
| H21 anchor_point | Break five spires while a Hard AI attacks | One message | 7 |
| H22 close_the_rift | Shard core plus two-pad hive | Possibly easier than H21; no in-mission climax line | 7 |

### Arcadian campaign

| id | Gimmick | Problem | Fun |
|---|---|---|---|
| A01 first_seed | = H01 | Identical; Matriarch gives tap instructions | 3 |
| A02 feeding_ground | = H02 | Identical; third "bank 400" | 2 |
| A03 thorns | = H03 | Identical | 4 |
| A04 prey | Chase a three-Hauler convoy with fast scouts | Exit unmarked; hidden 12 min limit; good change | 7 |
| A05 eyes_of_the_brood | = H05 | Identical | 4 |
| A06 shell_and_spine | Push heavies up the road into a checkpoint | Ambush rings shown; no ambush call-outs | 5 |
| A07 root_and_ruin | = H07 minus one objective | Near-identical; likely trivial | 4 |
| A08 gene_vault | = H08 | Identical; over in 3 min | 2 |
| A09 slow_rain | = H09 | Identical | 4 |
| A10 over_the_water | = H10 | Identical | 5 |
| A11 the_long_hunger | = H11 | Identical | 4 |
| A12 metal_veins | = H12 | Identical; better Shard line ("it is not ours") | 4 |
| A13 the_iron_colonel | = H13, target is Col. Daska | Identical script; nice that the other campaign's narrator is the target | 6 |
| A14 breach | = H14 | Identical | 4 |
| A15 hive_roost | = H15 | Identical; says "Arcadian" in-voice | 3 |
| A16 burning_sky | Fighters clear the sky, artillery burns four missile towers | Artillery outranges everything, so likely easy | 5 |
| A17 the_disc | Three Discs hunt a moving tank column | Exit unmarked; strong idea | 8 |
| A18 orbital_relay | Strike the relay while raids come from two colonies | One message | 7 |
| A19 shard_song | Hold while spires "turn" on you | Spires cannot reach the nest and help the player (issue 14) | 5 |
| A20 two_banners | = H20 | Identical; "Coalition" appears from nowhere | 4 |
| A21 citadel_walls | Break six guns round a Hard AI base | One message | 6 |
| A22 vesper_falls | Radars plus every pad, with the Shard as a hazard | Free reserves at 10 min; Shard warning has no teeth | 6 |

Difficulty ramp, read from starting forces and enemy level: 1-3 tutorial, 4 Easy AI, 5-6 scripted, 7 Easy AI (dip), 8 no threat (dip), 9-13 scripted and rising, 14 Normal AI (step up), 15-19 scripted, 20 Hard + Easy AI, 21 Hard, 22 Hard with more help (possible dip). The two dips at 7-8 and the soft finale are the points to fix.

## 3. Coverage

| File or screen | Reviewed | Issues |
|---|---|---|
| training_1_drops.json | Yes, full | 1 |
| training_2_mining.json | Yes, full | 1 |
| training_3_combat.json | Yes, full | 1 (unused tags only); fairly confident it is clean |
| training_4_research.json | Yes, full | 1 |
| training_5_air.json | Yes, full | 2 |
| human_01 to human_22 (22 files) | Yes, each read in full | see table; 30 distinct findings touch them |
| alien_01 to alien_22 (22 files) | Yes, each read in full and diffed against the human file | see table |
| missions/campaign.ts, training.ts | Yes | 0 (generated import lists; clean) |
| data/missions.ts | Yes | 0 found; reference checks and difficulty scaling look right. Medium confidence, not executed |
| data/maps.campaign.json | Yes (deposits, starts, terrain features for all 14 maps) | 0 of its own; used to verify seam positions, fords, spire spacing |
| sim/triggers.ts | Yes | 1 (marker rule, issue 4); time limit has no UI consumer (issue 2) |
| sim/missionSchema.ts | Yes | 0 |
| ui/screens.ts: campaign select, mission list, briefing, objectives, results | Yes | 5 (issues 5, 7, 20, 28, 31) |
| ui/hud.ts: objective line and message toast | Yes (lines 1276-1320 only) | 2 (issues 3, 6) |
| app.ts: briefing(), resultView(), fail reasons | Yes (lines 1840-1940 only) | 1 (issue 26) |
| ui/introFilm.ts | Not reviewed beyond confirming it is edition-aware | It plays a video file; no text to audit |
| Unit, structure, research data | Read for facts only (out of scope) | n/a |
| Test suites, build, live play | Not run, per brief | Balance and aircraft findings are from reading code |

Static checks that passed for all 49 files: every tag used in a condition or order is defined; every objective id referenced exists and can reach "done"; every side referenced exists; every coordinate is inside its map; every campaign mission can be lost.

## 4. Clean areas

The trigger data itself is clean (high confidence): no dangling references in any file. `data/missions.ts` and `missionSchema.ts` are tidy and I found nothing wrong (medium confidence, unexecuted). The scope as a whole is not fine: see the 31 issues above.

## 5. Fun ideas

1. **Countdown and wave counter in the objective line** (S). `src/ui/hud.ts` refreshMission: for hold missions show "Hold: 4:12, wave 3 of 5"; for timed missions show the limit under 3 minutes. Biggest tension gain for the least code.
2. **Debrief line plus a 3-second victory beat** (S-M). Add `debrief` to `missionSchema.ts`, write 44 lines, show it in `screens.ts` results where the title is repeated; delay the results screen so a last radio line lands.
3. **Reactive radio** (M). Three or four extra `message` triggers per mission using conditions that already exist (`unitsAlive <=`, `structureBuilt`, `unitDestroyed`): first loss, enemy halfway dead, boss sighted, last gun. Split UI hints into a "Hint" speaker.
4. **Un-mirror the Arcadian campaign cheaply** (M-L). Swap corners so the Arcadians attack toward the colonies; turn A03 and A11 into the assault side of H03 and H11; give A01 a Darter rush instead of four tanks.
5. **Fix the ambush rings, then make ambushes pop** (S). Hide those markers (`triggers.ts:377`), and add a `revealArea` on the spawn point for 5 seconds when an ambush fires so the player sees them burst out.
6. **Give the Matriarch and the Colonel a voice before they die** (S). Two taunts each during missions 9-12 and a death line in 13. The alien campaign killing the human campaign's narrator is a good idea that currently passes without a word.
7. **Optional objectives that pay** (S-M). Tick list on the results screen and a star on the mission row; let an optional grant ore in the next mission's start.
8. **Make scripted aircraft keep flying** (M). A repeat trigger or new `airLaunch` action so raiders in missions 15-17 return every 90 seconds; rename mission 15's objective to match.
9. **Let the player research something each act** (M). Leave one node undone in missions 5, 10 and 15 so metal matters and the new unit is earned in the field.
10. **Edition-aware names** (M). `{human}` tokens resolved in `data/missions.ts`, `FACTION_NAMES` by edition; Fun gets its own commander and its own jokes rather than a human colonel.
