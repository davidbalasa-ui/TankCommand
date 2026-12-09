# TankCommand audit: `src/sim/` (deterministic game simulation)

Reviewer scope: every file in `/home/user/TankCommand/src/sim/`, plus `src/data/gameplay.json` and the unit, structure, research, map and mission data the sim consumes (read for numbers only).

How this was checked: every file was read in full. The claims marked **[RUN]** were also reproduced by running the real sim headless from a throwaway bundle in `/tmp/audit/scratch_sim/` (esbuild output to `/tmp`, nothing written to the project, no test suite / ci / build run). Claims marked **[READ]** come from tracing the code only.

---

## 1. Score: 5 / 10

The engineering base is good (save/load and replay stayed hash-identical in a mid-battle run, pathing and traffic are carefully built), but three systems a player meets in the first ten minutes are broken in play: aircraft cannot shoot except in one compass direction, a third miner on a deposit stops all mining there, and busy workers ignore move/stop orders.

Evidence for the positive half:
- **[RUN]** A world with mining, hauling, patrols, drops, research, turrets, fog and a 9-unit fight was saved, reloaded and stepped 800 ticks beside the original: hashes equal every tick.
- Fixed tick, seeded RNG, id-ordered iteration and sorted spatial queries are used consistently; no `Math.random`, `Date` or unordered-map iteration found in the sim.
- Serialization covers every `WorldState` field (checked field by field against `worldToPayload` / `payloadToWorld`).

---

## 2. All issues, ranked by how much a player would notice

Severity is player impact. BUG = behaves wrongly. FEEL = works as written but plays badly.

### TOP 10

**1. TOP 10 · Aircraft can only fire along the heading they were spawned with** — BUG, high **[RUN]**
- Where: `src/sim/world.ts:1242-1262` (turret turn), `1271-1279` (fire check); data: all six aircraft have `turretTurnDegPerSec: 0`.
- What: the gun bearing is `unit.turretHeading`, turned at `turretTurnDegPerSec`. For a rate of 0 it never moves, and nothing ties it to the hull, so it stays at the spawn heading forever. Firing needs the target within 5 degrees of it.
- Reproduced: Condor, Falcon, Disc and Halo each killed a target due east (spawn heading 0) and each hovered in range forever, never firing, at a target due north or due west. 12 of 12 runs matched.
- Player sees: bought aircraft fly to the target, sit over it and do nothing until fuel sends them home. The existing air tests place the target due east, so they pass.
- Fix: for units with `turretTurnDegPerSec <= 0`, use `unit.heading` as the gun bearing, and turn the hull toward the target when in range (aircraft have no steering traffic to fight). One block in `updateUnits`.

**2. TOP 10 · A third miner on one deposit stops all mining there** — BUG, high **[RUN]**
- Where: `src/sim/economy.ts:403-405` (`minerAtDeposit`), `src/sim/tuning.ts:55` (`DEPOSIT_REACH = 2`), `src/sim/workers.ts:308-318`, `src/sim/avoidance.ts:356-362`.
- What: a miner only digs within 2 m of the deposit centre; miners are 1.76 m radius and are pushed 3.52 m apart. Two fit exactly; three cannot, so all three flip between "digging" and "toDeposit" every tick and none digs.
- Reproduced: 1 miner dug 240 ore/min, 2 dug 478, 3 dug 0, 4 dug 0. With 3 miners and 2 haulers on a 500-ore site, 0 ore was banked in 3 minutes (1 miner + 1 hauler banked 400).
- Player sees: buying a third miner for the nearest ore turns income off, with no message.
- Fix: raise `DEPOSIT_REACH` to about 5, or keep a miner digging until it is more than reach + 1.5 m away; better, give each deposit 3-4 fixed dig slots like the pad docks.

**3. TOP 10 · Workers with a job ignore move, stop and hold** — BUG, high **[RUN]**
- Where: `src/sim/world.ts:474-508, 623-651` (commands never clear `unit.job`), `1225-1227` (units with a job are skipped), `src/sim/workers.ts:278-319, 557-575`.
- What: only `mine` / `haul` / `assign` change a worker's job. A move order sets `unit.order`, the worker step throws the path away, and the order is later dropped by the stuck check.
- Reproduced: a digging miner, a miner "waiting" at an empty deposit, and an idle-waiting hauler were each ordered to move; none moved a centimetre in 10 s.
- Player sees: taps a miner, taps the ground to pull it out of a raid, nothing happens.
- Fix: in `applyMoveCommand`, `applyStopCommand`, `applyHoldCommand` set `unit.job = null` for workers (spill or keep the load in a `carried` field), and stop haulers self-assigning while on hold.

**4. TOP 10 · Miners never start or move on by themselves** — FEEL, high **[RUN]**
- Where: `src/sim/workers.ts:248-264` (only haulers self-assign), `289-297` ("waiting" is final for a miner), `src/sim/skirmishSetup.ts:102-110`.
- What: a miner fresh off the pad (and the one each side starts with) stands idle until ordered. When its deposit runs out it parks forever. Deposits hold 500 ore and one miner empties one in about 2 minutes, so each miner needs re-tasking every 2 minutes, on a phone, and item 3 means it will not even accept a plain move.
- Fix: give miners the hauler rule: idle with no job, or deposit empty, then pick the nearest ore deposit with a free dig slot within about 60 m.

**5. TOP 10 · A second landing pad adds no production** — FEEL, high **[RUN]**
- Where: `src/sim/drops.ts:358-419` (one delivery at a time per side).
- What: only the oldest order of a side counts down. Four tanks took 58.1 s with one pad and 58.1 s with two.
- Player sees: 300 ore spent on a pad that changes nothing but where units appear.
- Fix: run one countdown per pad (`waiting` filtered by `padId`), so each pad is a production line.

**6. TOP 10 · An attack order turns into "hunt the nearest enemy anywhere on the map"** — BUG, high **[RUN]**
- Where: `src/sim/world.ts:698-722` (fallback to `nearestEnemyUnit`), `585-621` (order accepted even when the target id is already dead).
- What: when the ordered target dies, the order stays and retargets the nearest hostile unit at any distance, ignoring fog and whether the weapon can hit it.
- Reproduced: a heavy tank killed its target at x = -50, then drove 107 m across the map to an ore miner it had never seen.
- Player sees: a group told to kill one scout wanders off into the enemy base.
- Fix: when the ordered target is gone, set the order to idle (or keep fighting only what is within sight range).

**7. TOP 10 · Fog and stealth do not affect who gets shot** — BUG, high **[RUN]**
- Where: `src/sim/world.ts:724-757` and `src/sim/structures.ts:274-300` (no vision check); `src/sim/vision.ts:110-166` (stealth only hides the unit from view).
- Reproduced: with fog on, a Longbow (sight 12) with no spotter killed a miner 30 m away that its side could not see. A stealth-upgraded skimmer invisible to the defender was shot dead by a tower.
- Player sees: own guns firing into black fog; the stealth upgrade (research + 60 ore + 30 metal per unit) protects from nothing that has a gun.
- Fix: in both target loops require `canPerceiveUnit(world, owner, other)`; contacts from sensors could allow artillery only.

**8. TOP 10 · Recalled or out-of-ammo aircraft crash if given any order** — BUG, high **[RUN]**
- Where: `src/sim/air.ts:125-141, 178-202`; `src/sim/world.ts:474-508, 623-651`.
- What: `returning` mode only lands when the plane reaches home, and the fuel check runs only in `flying` mode. A move, stop, hold or attack order during the return replaces the move-home order but leaves the mode, so the plane never lands.
- Reproduced: launch, recall, then one move order: the fighter fell out of the sky 54.5 s later.
- Fix: any player order to a `returning` aircraft sets mode back to `flying` (the fuel check then sends it home again when needed).

**9. TOP 10 · Orders to parked aircraft are thrown away, and attack-move stalls fighters at buildings** — BUG, medium-high **[RUN]**
- Where: `src/sim/air.ts:110-116` (launch sets `order = idle`); `src/sim/world.ts:743` (structure fallback tests `'ground'`, not `'structure'`), `1055-1067`.
- Reproduced (a): a parked fighter given an attack order, then launched, hovered over its base with an idle order. (b): a fighter on attack-move stopped 14 m from an enemy pad it cannot damage (its gun lists air and ground only), speed 0, pad at full health, 15 s later still there.
- Fix: (a) keep the order on launch, or launch automatically when a parked aircraft gets a move/attack order. (b) change line 743 to test `weaponCanHit(type.weapon, 'structure')`.

**10. TOP 10 · Idle units being shelled from outside their own range stand still and die** — FEEL, medium-high **[RUN]**
- Where: `src/sim/world.ts:724-727` (idle acquisition range = own weapon range), `877-900` (damage carries no attacker).
- Reproduced: an idle Lancer shelled by artillery from 30 m never moved or changed order and died.
- Fix: record the last attacker on damage; an idle, free-stance unit hit from beyond its range attack-moves toward the attacker (or backs off if it cannot reach).

### Remaining issues, in rank order

**11. Loading a save grants Hover Drive for free** — BUG, medium **[RUN]**
- Where: `src/sim/research.ts:21-27, 30-43, 53`.
- What: `convertResearchIds` runs on every load and maps any id named `aviation` to `aviation` + `hover_drive`. The current tree still has a node called `aviation`.
- Reproduced: done list before save `[sensors, aviation]`, after load `[sensors, aviation, hover_drive]`; world hash changed.
- Fix: only convert when the save predates the new tree (a save-version field), or drop the `aviation` row from the table.

**12. Artillery is direct-fire in practice** — BUG/FEEL, medium **[RUN]**
- Where: `src/sim/world.ts:1279` (line-of-sight required for every weapon), `1006-1011` (shell bursts on terrain); `src/sim/weaponCycle.ts:65-67` (arcing only changes where a miss lands).
- Reproduced: a Longbow (range 34) 31 m from a target across the centre ridge never fired in 30 s.
- Fix: skip the line-of-sight test and the terrain-hit test for `isArcingWeapon` shells; they already burst on the aimed point.

**13. Accuracy stat does nothing** — FEEL, medium **[RUN]**
- Where: `src/sim/world.ts:806` with `MAX_AIM_ERROR = 0.35` (`tuning.ts:22`).
- What: at accuracy 0.85 the worst aim error is 0.0525 rad, 0.63 m at 12 m, against a 1.6 m hit radius. 382 of 383 shots hit a stationary target (the last was still in flight).
- Fix: raise `MAX_AIM_ERROR` to about 1.2, or roll hit/miss directly and offset misses visibly.

**14. Mission-spawned airborne raiders die on a 60-second timer** — BUG, medium **[RUN]**
- Where: `src/sim/triggers.ts:217-224`, `src/sim/air.ts:173-186`.
- What: `launch: true` on a side with no airfield gives a flying plane with no home; fuel runs out and `hp = 0`.
- Reproduced: lone airborne Dragonfly died at exactly 60.0 s. Data affected: `training_5_air.json` (the "shoot down the drones" step completes itself once the drones fall), `campaign/human_16_bombing_run.json` (fighter patrol at tick 4000).
- Fix: aircraft with no home and no base on their side do not burn fuel, or despawn off-map instead of crashing.

**15. Aircraft whose home base is destroyed in flight re-home only with 1 s of fuel left** — BUG, medium **[RUN]**
- Where: `src/sim/air.ts:179-185` (`distance = 0` when home is gone).
- Reproduced: bomber with a second airfield 12.5 s away crashed after 55 s.
- Fix: when `home` is missing in `flying` mode, adopt `nearestBase(world, unit, false)` immediately.

**16. Buying more aircraft than airfield slots leaves planes stuck on the pad** — BUG, medium **[RUN]**
- Where: `src/sim/drops.ts:150-152` (slot check ignores queued aircraft), `src/sim/air.ts:87-98`.
- Reproduced: 7 fighters bought with 4 slots: 3 delivered with no home, parked on the pad centre at (-50,-50), unable to launch.
- Fix: count queued aircraft in `hasFreeAirSlot`.

**17. A landing-pad kit can be placed anywhere, including beside the enemy pad in unexplored fog** — BUG (exploit), medium **[RUN]**
- Where: `src/sim/spawn.ts:143-268` (`_owner` unused, no vision or distance rule), `src/sim/drops.ts:218-261`.
- Reproduced: pad placed 20 m from the enemy pad on never-seen ground; a tank was then delivered there.
- Fix: require the spot to be explored and within N metres of an own unit or structure. (The UI and AI may already restrict this; the sim does not.)

**18. Bombers and saucers cannot hit anything that moves** — FEEL, medium **[RUN]**
- Where: `src/sim/world.ts:1278` (`fireOnMove` false means speed <= 0.1), data ranges 3 and 4.
- Reproduced (target due east, so item 1 does not apply): Condor and Disc followed a Lancer driving away for 14 s at 3-4 m and never dropped. Halo (alien fighter, `fireOnMove: false`) the same, while the human Falcon is `fireOnMove: true`.
- Fix: let aircraft fire on the move; give bombs a larger release range along the flight line.

**19. Attack-move ignores enemies it can see but not yet reach** — FEEL, medium **[RUN]**
- Where: `src/sim/world.ts:1055-1088`.
- Reproduced: an Outrider (range 8, sight 14) on attack-move drove past a miner 11 m off its line and finished its move.
- Fix: when a target is within sight but out of range, path toward it until in range, then resume.

**20. Haulers always put themselves back to work, including raids up to 70 m away** — FEEL, medium **[READ]**
- Where: `src/sim/workers.ts:248-264, 454-509`, `tuning.ts:66-68`.
- What: an idle hauler takes a job the tick it stops, sets stance to free, and will drive to hostile crate piles within 70 m or loose canisters within 60 m, unescorted. With item 3 it cannot be called back.
- Fix: no self-assignment on hold stance; cap auto-raids to sites inside own vision.

**21. Economy can lock without ending the match** — FEEL, medium **[READ]**
- Where: `src/sim/match.ts:44-97`.
- What: a side with a pad, under 50 ore, miners but no hauler (or the reverse) can never earn again, but is neither dead nor "stranded" (that test needs every ore field on the map empty). Nothing tells the player.
- Fix: treat "no way to buy a worker and no working miner+hauler pair" as stranded, or let the pad trickle a few ore.

**22. Selling and salvaging ignore damage** — BUG (exploit), medium-low **[READ]**
- Where: `src/sim/structures.ts:172-177` (70% of cost at any hit points), `src/sim/economy.ts:333-355` (50% instantly, anywhere, cargo deleted).
- Fix: scale refunds by remaining hit points; make salvage take a second or need the pad.

**23. Metal runs out as a currency** — FEEL, medium-low **[READ]**
- Where: `src/sim/research.ts`, `src/sim/upgrades.ts:55-56`, data.
- What: a start corner has 2 x 250 metal plus 100 at start; the eight research steps cost 500. That leaves about 100 metal, i.e. three 30-metal unit upgrades in a whole match. Upgrades are bought one unit at a time.
- Fix: make upgrades side-wide (one purchase upgrades the type), or make metal sites deeper.

**24. Research names do not say what they grant** — FEEL, medium-low **[READ]**
- Where: `src/sim/research.ts:120-128` with data: "Missiles" unlocks the fire-rate upgrade for every unit, "Fortifications" unlocks unit armor, "Sensors" unlocks stealth.
- Fix: show the granted upgrade on the node, or rename.

**25. Packed metal stations drive to the nearest free site at any distance** — FEEL, medium-low **[READ]**
- Where: `src/sim/unpack.ts:127` (`Number.POSITIVE_INFINITY`).
- What: with both home sites taken, a third station crawls at 2.5 m/s to the next free site, which is usually the enemy's.
- Fix: limit to about 60 m; otherwise park at the rally point and raise an alert.

**26. Repair order does not follow its target** — FEEL, medium-low **[READ]**
- Where: `src/sim/repair.ts:41-63`, `src/sim/world.ts:1416-1428`.
- What: "repair" becomes a plain move to where the target stood. Own units only.
- Fix: keep a follow target on the medic.

**27. Units cannot be told to hold fire, and overkill is total** — FEEL, low-medium **[READ]**
- Where: `src/sim/world.ts:728-742`. Every unit picks the nearest target; no spread, no priority for whatever is shooting it.

**28. Groups do not move together** — FEEL, low-medium **[READ]**
- Where: `src/sim/world.ts:474-534`. Each unit drives at its own top speed (Outrider 11, Bulwark 5), so an attack-move arrives in pieces. Formation slots are handed out by unit id, not nearest slot, so units cross each other at the start.

**29. Shots are aimed at where the target is now** — FEEL, low-medium **[RUN]**
- Where: `src/sim/world.ts:788-847`. A unit crossing at 7 m/s at 11 m was hit 12 of 26 times; a circling skimmer at 7 m was hit 35 of 35. Acceptable, but with item 13 it is the only source of misses.

**30. Hold-stance units get shoved off their spot by passing friends** — BUG, low **[RUN]**
- Where: `src/sim/avoidance.ts:127-135, 229-239`. A holding tank moved 0.6 m when one friend drove through and does not return.
- Related **[READ]**: the shove tests ground with the *mover's* map (`steer(... map ...)`, line 235), so a hover unit can push a parked tracked unit into water.

**31. Stale target id accepted** — BUG, low **[READ]**
- Where: `src/sim/world.ts:589-617`. When the tapped target no longer exists (`targetKind === null`) every unit still takes the order, then item 6 applies.

**32. A drop whose item can no longer be resolved is deleted with no refund** — BUG, low **[READ]** — `src/sim/drops.ts:390-394, 409-413`.

**33. One unit-cap-blocked order blocks every order behind it, including buildings** — BUG, low **[READ]** — `src/sim/drops.ts:398-400`.

**34. `diplomacy.set` is not tied to the issuer** — BUG, low **[READ]**
- Where: `src/sim/world.ts:1395-1397`. Any issuer can set the relation between any two sides. `debug.addCounter` is also live. Single-player, so cosmetic unless commands ever come from outside.

**35. One hauler failing to reach a loose canister deletes it for everyone** — BUG, low **[READ]** — `src/sim/workers.ts:590-597`.

**36. Miner sent to a metal deposit reports "deposit empty"** — BUG, low **[READ]** — `src/sim/economy.ts:225-257` accepts any deposit kind; `src/sim/workers.ts:289-292` then raises the wrong alert.

**37. Projectile hit test uses the default radius for every unit** — BUG, low **[READ]**
- Where: `src/sim/world.ts:955-965`. Heavy tanks (radius 2.08) are as small a target as scouts. Aircraft are tested at ground height, so a tank shell aimed at a ground unit can hit a plane overhead.

**38. Aircraft see from ground level** — BUG, low **[READ]** — `src/sim/vision.ts:90` uses terrain + 1.5 m for planes at cruise height 6-7, so they cannot see over a ridge.

**39. Forgiveness restores the default relation, not the mission's override** — BUG, low **[READ]** — `src/sim/diplomacy.ts:161-171`.

**40. Mission win check can fire a tick early** — BUG (latent), low **[READ]**
- Where: `src/sim/triggers.ts:313-321`. If one trigger marks the last listed primary done and a trigger *earlier in the list* adds the next primary on `objectiveDone`, the mission is won before the next objective exists. Current mission data does both in one trigger, so it does not fire today.

**41. `aiOrder.mode` is ignored** — BUG, low **[READ]** — `src/sim/triggers.ts:270-278`: "defend" behaves as "attack". Not used by current data.

**42. A world with one competing side ends on tick 1** — BUG, low **[RUN]** — `src/sim/match.ts:124-127`. Hit while probing; affects sandboxes and tests more than players.

**43. Last-unit hide and seek** — FEEL, low **[READ]** — `src/sim/match.ts:6-34`: a side with no pad stays alive while any armed unit exists anywhere, including a parked plane.

**44. Time limits end missions with no warning from the sim** — FEEL, low **[READ]**
- Where: `src/sim/triggers.ts:322-326`. 40 of 44 campaign missions carry a limit (900-3600 s); the sim raises no alert at T-60 s.

**45. Two factions, one stat sheet on the ground** — FEEL, low-medium **[READ]**
- Every ground unit and tower has identical numbers on both sides (Lancer = Lumen, Bulwark = Aegis, ...). Only aircraft differ. Outside this scope to fix, but the sim offers no faction-specific mechanic either.

**46. Dead or half-built pieces** — low **[READ]**
- `AirState.patrol` is saved, cloned and never read. `AlertKind` `unitLost` / `structureLost` are never raised by the sim. `recordUnitLost` (`match.ts:130`), `reloadSeconds` (`upgrades.ts:21`), `unitCap`, `unitCanStandHeight` (`economy.ts:407-413`) and `itemName` (`drops.ts:421`, returns the unit *id*) are unused. `REPAIR_IDLE_ONLY` is unused.
- `angleDiff` / `rotateTowards` / `approach` / `canStand` / `ownedUnits` / `structureRadius` / `setOutcome` each exist twice.
- `tuning.ts`: 80 of about 90 constants are commented "placeholder until Stage 0", and camera, audio and toast constants live in the sim's tuning file. `gameplay.json` holds only `autosaveMinutes` and `"placeholder": true`; none of the sim's numbers come from it.

**47. Small timing and geometry notes** — low **[READ]**
- `followPath` re-plans every tick while no waypoint is visible (`motion.ts:303-316`), an A* per tick per affected unit.
- `isBlockedAt` (point: interpolated water height) and `isBlockedCell` (cell: mean corner height) disagree on shorelines (`map.ts:409-425, 467-481`), so a planned cell can be refused at step time.
- Interrupted bursts keep `burstLeft`, and an aircraft that loses its target mid-burst is not charged ammo (`world.ts:1291-1294`, `weaponCycle.ts:29-43`).
- Turrets always start facing +x (`spawn.ts:136`).
- Saves embed the full unit, structure and research tables (`world.ts:1619-1621`), so a balance patch never reaches an old save.

---

## 3. Coverage

| File | Reviewed | Issues | Notes |
|---|---|---|---|
| `air.ts` | yes, full | 6 (1, 8, 9a, 14, 15, 16) | weakest file in scope |
| `avoidance.ts` | yes, full | 2 (30, part of 2) | otherwise careful; deterministic |
| `commands.ts` | yes, full | 1 (34) | schema is clean |
| `constants.ts` | yes, full | 0 | one line; clean, high confidence |
| `diplomacy.ts` | yes, full | 2 (34, 39) | |
| `drops.ts` | yes, full | 5 (5, 16, 17, 32, 33) | |
| `economy.ts` | yes, full | 4 (2, 22, 36, 46) | |
| `index.ts` | yes, full | 0 | re-exports only; clean, high confidence |
| `loop.ts` | yes, full | 0 | clean, high confidence |
| `map.ts` | yes, full | 1 (47) | terrain generation deterministic |
| `match.ts` | yes, full | 4 (21, 42, 43, 46) | |
| `missionSchema.ts` | yes, full | 1 (41) | |
| `motion.ts` | yes, full | 1 (47) | |
| `obstacles.ts` | yes, full | 0 | clean, medium confidence (per-tick cache is stale within a tick, harmless) |
| `pad.ts` | yes, full | 0 | clean, medium-high confidence |
| `pathfinding.ts` | yes, full | 0 | clean, high confidence |
| `repair.ts` | yes, full | 1 (26) | |
| `research.ts` | yes, full | 3 (11, 23, 24) | |
| `rng.ts` | yes, full | 0 | clean, high confidence |
| `skirmishSetup.ts` | yes, full | 1 (4) | |
| `spawn.ts` | yes, full | 2 (17, 47) | |
| `structures.ts` | yes, full | 2 (7, 22) | |
| `triggers.ts` | yes, full | 4 (14, 40, 41, 44) | |
| `tuning.ts` | yes, full | 3 (2, 13, 46) | |
| `types.ts` | yes, full | 1 (46) | |
| `unpack.ts` | yes, full | 1 (25) | |
| `upgrades.ts` | yes, full | 2 (23, 46) | |
| `vision.ts` | yes, full | 2 (7, 38) | |
| `weaponCycle.ts` | yes, full | 2 (12, 47) | |
| `workers.ts` | yes, full | 6 (2, 3, 4, 20, 35, 36) | |
| `world.ts` | yes, full (1822 lines) | 16 (1, 3, 6, 7, 9b, 10, 12, 13, 18, 19, 27, 28, 29, 31, 34, 37) | serialize/deserialize verified by run |
| `data/gameplay.json` | yes | 1 (46) | holds no gameplay numbers |

Not reviewed: none. Out of scope and only skimmed for context: `src/ai`, `src/ui`, `src/app.ts`, `tests/`.

Not verified by running (read only): items 20-28, 31-41, 43-47, and the hover-pushes-tracked-into-water half of item 30.

---

## 4. Fun ideas (in this scope)

1. **Retaliation and "under fire" events (S)** — record `lastAttackerId` in `applySplash` (`world.ts:877`); idle units answer or back off; emit a sim alert the HUD can flash. Fixes item 10 and makes fights feel alive.
2. **Each pad is its own production line (S)** — per-pad countdown in `updateDropQueues` (`drops.ts:358`). Makes the 300-ore pad a real choice and doubles late-game tempo.
3. **Self-starting miners with dig slots (M)** — auto-assign in `updateWorkers` (`workers.ts:248`), 3-4 slots per deposit. Removes the two-minute chore and item 2 together.
4. **Veterancy (M)** — carry `shooterId` into `applySplash`, count kills on `UnitState`, give +10% reload at 3 and 6 kills, and expose a rank for the renderer. Players start caring about individual tanks.
5. **Real artillery (S)** — arcing shells ignore line of sight and terrain (`world.ts:1279, 1008`), but need a visible target or sensor contact (item 7). Scouts and radar suddenly matter.
6. **Strafing and bombing runs (M)** — aircraft fire on the move along their flight line and pull round for another pass instead of hovering (`world.ts:1267-1296`, `air.ts`). The single biggest change to how air feels.
7. **Stolen-ore and spilled-cargo alerts (S)** — `takeSiteOre` and `spillCargo` (`workers.ts:366, 383`) raise "ore stolen" / "cargo spilled" alerts with a position. The raid system already exists and is invisible.
8. **Wrecks worth something (S)** — a destroyed unit leaves a canister worth 15% of its cost (`cleanupDead`, `world.ts:1305`), reusing the loose-canister system. Winning a fight pays, and haulers get a battlefield role.
9. **Group pace toggle (S)** — a move/attack-move issued to several units caps each unit's speed at the slowest in the group (`applyAttackMoveCommand`, `world.ts:510`). Attacks land together.
10. **Side-wide upgrades (S)** — buying an upgrade applies to every current and future unit of that type (`upgrades.ts:60`). Gives metal a satisfying sink and removes per-unit tapping.
