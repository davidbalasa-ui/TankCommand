# TankCommand inventory: terrain/world, effects, audio (read-only, main @ cd5724d)

Edition mechanism (src/assets/edition.ts): both editions share ONE sim and ONE data set (units.placeholder.json etc). Fun differs only by (a) manifest swap `X` -> `X.fun` model files, (b) groundPalette.ts FUN colours, (c) renderer.ts `funEdition` flag, which on main only changes unit death (renderer.ts:4076), canister launch (renderer.ts:3508), and the ore/metal site "gem light" (landscape.ts:792-856). Fun "Xylos" = the non-alien (human) faction rendered with violet effects only in those two places. Everything else (weapon looks, sounds, music) is Classic/Terran.

## 1. TERRAIN AND WORLD

| Item | What it is | Where | Edition | Status |
|---|---|---|---|---|
| Heightmap generator | Seeded noise terrain; ridges, hills, flats, lakes, rivers w/ fords, optional symmetric/fourWay; centre ridge for old skirmish | src/sim/map.ts:213 generateMap, :321 carveWater, features types :7-83 | shared | Built+live |
| Ground mesh + shader | Terrain mesh coloured by height/slope from palette, detail texture, fog hook | src/render/renderer.ts buildTerrain (~1727, 1953), landscape.ts addFogHook:86 | shared code, palette per edition | Built+live |
| Ground palette | CLASSIC green/tan; FUN teal/sand/blue-grey | src/render/groundPalette.ts:20-47 | Distinct (Fun own colours) | Built+live |
| Ground detail | Detail texture (public/assets/textures/terrain_detail.jpg, the only texture in manifest) + CPU/GPU broad noise, grass/gravel/rock | src/render/groundDetail.ts | shared | Built+live |
| Outer land | Rings of hills past map edge fading to haze; edge band marker | src/render/outerLand.ts:90,182 | shared (uses palette) | Built+live |
| Water | Flat water plane at map.waterLevel (maps with lakes/rivers) | renderer.ts:1731-1744 | shared | Built+live (single flat plane, no shader/animation seen) |
| Sky dome | 3-stop gradient dome (zenith/mid/horizon), hemisphere + sun light | renderer.ts:80-128 SceneMood, DAYLIGHT_MOOD:317, sky 1772 | shared, one mood only | Built+live. SceneMood is parametrised but nothing outside renderer.ts passes another mood, so there are no per-map or per-edition skies |
| Map themes/biomes | No theme/biome field in the map schema (src/data/mapSchema.ts) or JSON; maps differ only by terrain features + deposits | src/data/maps.*.json | n/a | MISSING (one look for all maps) |
| Weather | No rain/snow/wind/dust-storm anywhere in src/render | grep: none | n/a | MISSING |
| Fog of war visuals | Vision string -> DataTexture (cols x rows, nearest) sampled in ground/prop/structure shaders; fog snaps cell by cell | renderer.ts:1420-1452, landscape.ts addFogHook:86 | shared | Built+live (audit #33: pops, no easing) |
| Scenery props | 8 GLBs scattered by seeded rules, tinted by ground noise, lush/dry; LOD each | landscape.ts:17 PROP_IDS, scatterProps:199, scatterOutside:310; public/assets/models/props/*.glb | shared; NO Fun variants | Built+live |
| - boulder, rock_cluster, slab, cliff | rocks | props/boulder.glb etc | shared | Built+live |
| - shrub, grass, dead_tree, tendril | plants (tendril = alien flora) | props/*.glb | shared | Built+live |
| Trees (living) | only `dead_tree` and `shrub`; no live trees | - | - | MISSING/limited |
| Ruins (scenery) | No ruin scenery props. Only generated ruins from destroyed structures (scorched clone of the building, slumped) | renderer.ts makeRuin ~3035, wrecks.ts (tank wrecks) | shared | Built+live (destruction only) |
| Obstacles | Terrain slope/water blocking + dynamic shapes from structures and ore/metal sites (inflated), pad lane shapes | src/sim/obstacles.ts:32-208, map.ts isBlockedAt:409, terrainCells:431 | shared | Built+live. Props (rocks/trees) are NOT obstacles (footprintUndrivable at landscape.ts:180 only keeps props off undrivable ground) |
| Ore deposits | Ore sites, ore model + LOD, shrinking gems as depleted | landscape.ts:27 DEPOSIT_MODEL_IDS, makeDeposit:719; props/deposit_ore.glb | Classic: deposit_ore.glb; Fun: fun/structures/deposit_ore_fun.glb (`prop.deposit.ore.fun`) + animated gem light | Built+live, both distinct |
| Metal sites | Same, metal | props/deposit_metal.glb, fun/structures/deposit_metal_fun.glb | both distinct | Built+live |
| Ore/metal canisters | Instanced sealed canisters beside deposits/pads, loose when a miner/hauler dies (stealable); two instanced meshes, ore glow pink 0xff5fc8, metal cyan | src/render/canisters.ts:34 CanisterField; sim LooseCanister types.ts:283, workers.ts; launch FX effects.ts:759, landing dust :766 | Shared mesh; launch puff gold (Classic) vs violet (Fun) | Built+live. (src/sim/drops.ts is NOT canisters: it is the buy/delivery queue and drop beams.) |
| Drop beam / landing | Blue cylinder beam for arrivals; landing flame cone for delivery; cargo lift beam | renderer.ts:3582 syncDropBeams, 3147 makeLandingVisual, 3300 | shared | Built, placeholder-looking (audit #30) |
| Mission goal markers | Pulsing ground ring + tall beam | renderer.ts:1455-1496 | shared | Built+live |
| Title backdrop | Scenery view using same renderer | src/titleBattle.ts, app.ts:2077 | shared | Built+live |

### Maps (src/data/maps.placeholder.json = skirmish; maps.campaign.json = campaignOnly). No theme field; "theme" below = terrain character from features.
| id | name | size | features | used by |
|---|---|---|---|---|
| map.wp02_skirmish | Cinder Basin | 160 | none (default noise + centre ridge), placeholder:true | Skirmish (free map, fullGame.ts:20) |
| map.wp08_lakeside | Lakeside Crossing | 160 | water -0.5, 2 lakes, 1 river | Skirmish (free map) |
| map.s_twin_ridges | Twin Ridges | 180 | symmetric, 6 ridges, hills | Skirmish |
| map.s_fordwater | Fordwater | 180 | 2 lakes, 1 river | Skirmish |
| map.s_high_table | High Table | 190 | 8-ridge ring around raised centre plateau | Skirmish |
| map.s_crossfall | Crossfall | 200 | fourWay, 4 starts, 8 ridges | Skirmish (4 players) |
| map.s_fourfold_fen | Fourfold Fen | 200 | fourWay, 1 lake, 4 rivers | Skirmish (4 players) |
| map.c_halden | Halden Outpost | 160 | ridges, hills | 8 missions: human_01-04, alien_01-04 |
| map.c_blind_ridge | Blind Ridge | 180 | 4 big hills | human_05, alien_05 |
| map.c_relay_road | Relay Road | 200 | 4 ridges | human_06, alien_06 |
| map.c_kessra_valley | Kessra Valley | 200 | ridges | human_07, alien_07 |
| map.c_quiet_fields | Quiet Fields | 180 | gentle hills, rough 0.6 | human_08, 11, 12; alien_08, 11, 12 |
| map.c_long_reach | Long Reach | 200 | big central hill, 2 ridges | human_09, 13; alien_09, 13 |
| map.c_delta | Sallow Delta | 200 | lake + 2 rivers | human_10, alien_10 |
| map.c_iron_gate | Iron Gate | 220 | ridges as gate | human_14, alien_14 |
| map.c_highwater | Highwater | 200 | 1 lake | human_15-17, alien_15-17 |
| map.c_twin_colonies | Twin Colonies | 220 | 3 starts | human_18, alien_18 |
| map.c_crystal_fields | Crystal Fields | 220 | roughness 1.0, 5 small flats (shard sites) | human_19, 21; alien_19, 21 |
| map.c_rift | The Rift | 240 | 3 starts, 14 deposits | human_20, 22; alien_20, 22 |
| map.t_drill_yard | Drill Yard | 150 | training | training_1, 2, 3 |
| map.t_kestrel_field | Kestrel Field | 160 | training | training_4, 5 |
Mission mapping from `mapId` in src/data/missions/{campaign,training_*}.json. Maps themselves are shared by both editions (only palette/models differ). Skirmish list = rows with no campaignOnly (app.ts:477).

## 2. EFFECTS

Architecture: src/render/effects.ts (1227 lines) draws everything through 6 instanced pools in fxPools.ts (QuadPool glow/smoke/decals/halo, RibbonPool tongues). Weapon "kind" = the weapon `id` in unit data (src/data/simData.ts:40); structure weapons without `kind` fall to the default tracer. Faction look is chosen by `alien` flag (Arcadian = gold) else Terran (orange/cyan). **On main there is no Fun palette for weapons.**

### Weapon types in data (units.placeholder.json, structures.placeholder.json) vs effects
| kind/id | Used by | Projectile | Muzzle | Impact | Dedicated? |
|---|---|---|---|---|---|
| cannon | Lancer/Lumen (light tank), Skimmer/Glider (burst 2) | tracer streak + hot head effects.ts:~335 | terranBlast / gold flare :513 | generic shell burst :~690 | Yes (scale table WEAPON_SCALE:41) |
| autocannon | Outrider, Darter | same tracer, scale 0.65 | terranBlast "quick" | generic | Yes (scale only) |
| heavy_cannon | Bulwark, Aegis | tracer scale 1.45 | blast + ground dust (H>=0.5) | generic, bigger, scorch decal | Yes (scale only) |
| shell (arcing) | Longbow, Sunfall | flash + streak :315, ballistic arc shellArc.ts, isArcingWeapon weaponCycle.ts:~66 | blast + dust | generic big | Yes |
| missile | Javelin, Flare, missile battery (both factions) | mesh built by buildMissileGeometry :1190, exhaust + smoke trail :304 | small bloom | generic | Yes |
| laser | Falcon | cyan streak :273 | cyan flash :473 | cyan sparks :621 | Yes |
| bombs | Condor | finned bomb mesh :233 | none by design | big explosion :651 | Yes |
| lightning | Halo, Dragonfly | arc from gun to head every frame (renderer.ts:3980) | gold | gold star :664 | Yes |
| ground_beam | Disc | thick beam (renderer.ts:3982, effects.beam:448) | gold | ground eruption :655 | Yes |
| shard | Shard core/spire (structures) | kinked lance shardLance:414 | none | prism burst :626 | Yes |
| (none/undefined) | structure.*.turret (human + alien) | default tracer | blast | generic | Falls to default tracer (acceptable) |
| spore | no unit/structure uses it | pod + cloud :268, :647 | none | cloud | Dead code (audit #41). Third faction sample |
No weapon is missing a projectile/impact effect. weaponCycle.ts is pure sim timing (burst/reload/armor), no visuals.

### Effect catalogue
| Effect | Where | Used by | Fun variant on main? | Status |
|---|---|---|---|---|
| Muzzle flash (Terran blast: cyan halo, plasma tongue, side jets, sparks, smoke, dust) | effects.ts:513 terranBlast | all non-alien guns | NO (Xylos fire Terran cyan/orange) | Built+live |
| Muzzle flash (Arcadian gold flare+arcs) | :473-490 | alien guns, lightning, ground_beam | n/a (alien shared) | Built+live (alien flare ignores barrel tip, audit #19) |
| Projectiles (tracer, orb, missile, bomb, laser, shell, beam, lance) | :231-345 drawProjectile; renderer.ts syncProjectiles ~3855-3990 | per table above | NO | Built+live |
| Impacts (per kind) | :619-720 | per kind | NO | Built+live |
| Unit death explosion + secondary blast, debris | :731-768 unitDeath | all units | YES: Xylos violet veins flash, ring, sparks (flag xylos) | Built+live |
| Structure death (chain blasts) | :774 structureDeath | all structures | NO (alien gold only; Shard dies gold, audit #29) | Built+live |
| Wrecks (blackened model, tilted turret, burn, smoke, sink) | src/render/wrecks.ts, addBurner :865 | vehicles | NO | Built+live |
| Ruins (scorched structure clone) | renderer.ts makeRuin 3035 | structures | NO | Built+live |
| Deploy/unfold dust (packed -> structure) | effects.deploy :848; unfold.ts (part-by-part unfold); renderer.ts:2802 | tower/structure unpack | Dust Terran vs gold Arcadian; models differ in Fun | Built+live |
| Landing pad delivery (flame cone, no touchdown dust on main) | renderer.ts:3147-3262 | deliveries | NO | Partial (no touchdown FX) |
| Canister launch / land | effects.ts:759/766 | miners/haulers | YES (violet vs gold puff) | Built+live |
| Arcadian idle crackle (arcAround) | :391, renderer.ts:2650, 2878 | alien units, charging Shard/towers | n/a | Built+live |
| Charging turret glow (Fun) | renderer.ts:2866-2878 | charge turret models | model-driven | Built+live |
| Moving-part animation (treads, drums, dishes, wings, recoil kick, barrels, missile tubes) | partMotion.ts | models with `anim` extras | shared | Built+live (structure fire parts broken on main, audit #13) |
| Shell arc | shellArc.ts planShellArc:29 | shell kind | shared | Built+live |
| Smoke columns / burners | effects.ts:865 addBurner, :1018 update | wrecks, ruins | NO | Built+live |
| Selection ring | renderer.ts:3621 syncSelection (green RingGeometry per unit, not disposed) | all | shared | Built+live (leaks, audit #11) |
| Structure footprint / placement ghost | renderer.ts:1267 showPlacement, 410 | build | shared | Built+live |
| Move-order marker + order lines | renderer.ts:1225 pulseMarker, ~3718 | orders | shared | Built+live |
| Health bars | DOM divs, renderer.ts:3762 syncHealthBars (mode damaged/always) | all | shared | Built+live (layout-thrash on main) |
| Damage tint on structures | renderer.ts:2845-2850 (darken, red emissive when critical) | structures | shared | Built+live |
| Enemy tint | renderer.ts:112 red / colour-blind blue | enemy units | shared | Built+live |
| Mission markers | renderer.ts:1455 | missions | shared | Built+live |
| Shields | none anywhere | - | - | MISSING |
| Heal / repair beams | none (repair only animates the repair unit's parts, renderer.ts:2672) | Mender, Weaver | - | MISSING |
| Screen shake | none on main (camera.ts) | - | - | MISSING on main (built on branch) |
| Unit hit flash | `flashes` array is dead code (audit #3) | - | - | MISSING on main (branch adds) |
| Research complete / build complete FX | none | - | - | MISSING |
| fx-library flipbooks | tools/fxlib builds smoke-sim flipbooks (jobs.json: explo_ground, explo_ground_arc, explo_air, explo_small, explo_big, explo_space, fire_loop, smoke_plume, dust_burst) | not loaded by game (no reference in src/ or manifest) | - | Built offline, UNUSED |

## 3. AUDIO (src/audio/audio.ts, 335 lines on main)

All audio is synthesised with Web Audio oscillators/noise. There are NO audio files: no .mp3/.ogg/.wav under public/ (manifest.json has 0 audio assets; AssetKind 'audio' decoder exists but is unused). The opening film public/film/*.mp4 has no audio track (ffprobe shows video only; introFilm.ts:2 says "no words or sound"). No voice lines, no ambient loops, no per-faction or per-edition SFX. Volumes: master/music/effects sliders in src/ui/settingsScreen.ts:91-93 -> services.ts:682.

| Sound | Produced by | Triggered from | Actually fired on main? |
|---|---|---|---|
| selection | 2 sine tones, audio.ts:~160 | app.ts:821 (when selection changes to non-empty) | YES |
| orderAck | 4 rotating square+triangle notes | app.ts:637 | YES (move/attack-move/other orders) |
| alert (underAttack 980 Hz, all other kinds 720 Hz two-beeps) | square pair | services.ts:159 via AlertCenter.onAlert | YES. Kinds: underAttack, unitLost, structureLost, padLost, depositEmpty, researchDone, dropArrived, objectiveUpdated, notEnoughResources (alerts.ts:11); only underAttack has own pitch |
| weapon (missile 180, artillery 110, pulse 420, else 260 Hz saw + noise; by substring of weapon name, so laser/lightning/beam/shard/bombs all fall to the 260 Hz default) | tone+noise | NO caller | NEVER FIRED |
| explosion(size) | noise + sine | NO caller | NEVER FIRED |
| dropBeam | 2 tones | NO caller | NEVER FIRED |
| mining | 2 square ticks | NO caller | NEVER FIRED |
| delivery | 2 triangle tones | NO caller | NEVER FIRED |
| pack | noise+saw | NO caller | NEVER FIRED |
| deploy | saw+square | NO caller | NEVER FIRED |
| aircraftLaunch | saw+triangle | NO caller | NEVER FIRED |
| aircraftLand | triangle+sine | NO caller | NEVER FIRED |
| Music (calm: triangle+sine drone; combat: saw+square) | 4 oscillators, rebuildMusic:~275 | services.ts:569 observe() every frame with ('human', combat = projectiles>0); app.ts:2151 on match start | Called, but rebuild-per-frame makes it barely audible during play (audit #2, still true on main: setMusic has no same-request early return). Faction hard-coded 'human'; alien base pitch (110 Hz) unreachable. Same for Fun |
| Per-faction/edition music | `faction` param exists | never 'alien' passed | MISSING |
Events with NO sound on main: weapon fire (every type), impacts, explosions/deaths, structure collapse, build/deploy/pack, landing/touchdown, ore income, cargo, mining, aircraft, build complete, research complete (only the generic 720 Hz alert beep), win/lose/mission complete, UI button taps/menus, camera, unit voice, ambient. Unit select and move order DO have a sound.

## 4. UNMERGED BRANCH origin/claude/project-thread-29n5hh ("Built, not live")
`git diff --stat main...branch -- src/render src/audio`: audio.ts +745/-, camera.ts +58, effects.ts ~316, feedback.ts (new, 14), landscape.ts 20, mergeStatic.ts (new, 94), partMotion.ts 34, quality.ts 45, renderer.ts ~1066, unitInstances.ts 39, wrecks.ts 6; tests audio.test.ts, renderFeedback.test.ts. (177 files in whole branch.)

Audio (src/audio/audio.ts on branch):
- New events: impact, collapse, touchdown, oreTick (16 types total). Still all synthesised, still no files.
- Layered voices (click + pitch-drop body + noise tail), +-8% detune, per-type rate limits (LIMITS), 28-voice cap, DynamicsCompressor limiter, cached noise, stereo pan + distance gain via SoundPlace.
- Per-weapon patches: laser, lightning, beam, shard, missile, bomb, alien plasma, default Terran cannon.
- Music: scheduled pattern on audio clock (100 bpm, 16 steps), calm bass pulse + arpeggio, combat layer (kick/snare/hats), two themes: human (A minor, also used for Xylos in Fun) and alien (G lydian). Fun edition has no separate theme.
- setSuspended() for app background; unlock retry; setMusic early return if unchanged.
- Wiring: renderer.ts calls `soundAt()` (2319) for aircraftLaunch/Land (2933/2935), deploy/touchdown (3195/3197, 3676), pack (3208), delivery (3727), oreTick (3781), mining (3968), dropBeam (4078), explosion/impact on projectile end (4446/4449), weapon on new projectile (4525), unit death (4730), structure death + collapse (4757/4759). RenderFeedback interface (feedback.ts) -> services.renderFeedback (services.ts:~496). Combat music held 8 s after last visible shot (COMBAT_MUSIC_HOLD_MS), faction passed via musicFaction.
- Still no: UI taps, research-complete/build-complete/win/lose sting, voice, ambient, distinct alert sounds per kind (alert patch unchanged), per-edition SFX.

Effects (branch):
- Fun palette: `XYLOS` Palette (violet/magenta) vs `TERRAN`; effects.setFunEdition(); applies to projectiles (tracer, missile, laser, shell), muzzle blast (terranBlast), impacts, bomb explosion, unit death, structure death (xylos flag), burners/flames (landing flame 0xd45cff in Fun, renderer.ts:3581).
- effects.touchdown() (pad delivery landing flash+dust ring+sparks), richer structureDeath (shock ring, 6 chained blasts, fire column, debris rain, dust skirt, Shard violet via `shard` flag), alien muzzle uses barrel tip, ribbon free-list, frame sprites drawn once whatever the fps.
- Screen shake: RtsCamera.addTrauma/updateShake/shakeOffset/setShakeStrength (camera.ts), fed from renderer.ts:2350.
- Hit flash on units (renderer.ts:2939), time-based recoil (exp decay), projectile interpolation (syncProjectiles(alpha)), structure part motion given clock, shared ring geometry, translate3d health bars with cached canvasRect, mergeStatic.ts (structure mesh merge), quality slowFrameMs 50 -> 34, cheaper landscape fingerprint.

### Audit defects (/mnt/project-files/audit-2026-12-08/render-audio.md, score 5/10) vs main and branch
| # | Headline defect | Still on main? | Branch fixes? |
|---|---|---|---|
| 1 | 9 of 12 sounds never fired | YES (verified: only selection, orderAck, alert callers) | YES (soundAt wiring; weapon, explosion, etc.) |
| 2 | Music rebuilt every frame | YES (setMusic/rebuildMusic no early return; services.ts:569 per frame) | YES |
| 3 | No screen shake / hit flash | YES | YES (trauma shake + hull flash) |
| 4 | Glow sprites vanish at <=40 fps | YES (not changed on main) | YES (draw-once at fixed alpha) |
| 5 | Health bars force layout per unit | YES (renderer.ts:3762-3810 uses left/top) | YES (translate3d, cached canvasRect) |
| 6 | Projectiles not interpolated | YES | YES (syncProjectiles(alpha)) |
| 7 | Frame-count animation (recoil 0.82 etc) | YES (renderer.ts:2640) | YES (exp decay, motionDt) |
| 8 | Order lines rebuild every frame | YES (not re-checked in code, audit claim) | unverified (orderLines map still exists on branch) |
| 9 | Full-detail models at default zoom, quality step too slow | YES (LOD_DISTANCE 60, slowFrameMs 50) | PARTIAL: slowFrameMs 34; LOD_DISTANCE still 60 |
| 10 | Quality flip-flop / recompile | YES (assumed unchanged) | unverified (quality.ts changed +45 lines) |
| 11 | Selection ring leaks | YES (new geometry per ring) | YES (shared ringGeometry) |
| 13 | Structure fire parts never animate | YES | YES (time passed to updatePartMotions) |
| 14 | Engine not combat ready (no limiter, voice cap, pan) | YES | YES |
| 16 | Combat music flutters | YES | YES (8 s hold) |
| 17 | Music faction hard-coded human | YES | YES (musicFaction), but Xylos still use the human theme |
| 18 | No audio suspend/resume | YES | YES (setSuspended) |
| 19 | Arcadian muzzle ignores barrel | YES | YES |
| 20 | Fun: Xylos burn like Terrans | PARTLY (only unit death + canister launch) | YES (full XYLOS palette), except wrecks charring unchanged (unverified) |
| 22 | WebGL context not released after match | YES (app.ts:2078 only on title path) | unverified (releaseContext exists at renderer.ts:1786; app.ts caller at 2333 for view) |
| 29 | Shard dies gold | YES | YES (DeathLook 'shard') |
| 30 | Drop beam/landing placeholder, no touchdown | YES | PARTIAL (touchdown FX+sound added; beam still a cylinder: unverified) |
| 21 | Fun structures many draw calls | YES | PARTIAL (mergeStatic.ts added, unverified) |
Items not individually verified: #12, 15, 23-28, 31-43 (branch has oreTick sound for #31, shared rings for #11, fx cap recycle for #36 "oldest already-smoke burner goes first").

## 5. /mnt/project-files asset folders (not in repo; reference/proof material)
- fx-library/ (3 dirs): atlases/ (18 files: json+png sprite atlases for dust_burst, explo_air, explo_big, explo_ground, explo_ground_arc, explo_small, explo_space, fire_loop, smoke_plume); flipbooks/ (9 dirs, ~479 PNG frames, e.g. explo_big/0001.png); proofs/ (destroy/ before-after jpgs of Arcadian disc, Bastion, Falcon, Lancer, Lumen, radar/Sentinel; tests/dust_burst.jpg; weapons/). Output of tools/fxlib (Blender/VDB smoke sim). USED IN GAME: no. Nothing under src/ or public/assets/manifest.json references atlases/flipbooks; game effects are all procedural sprites in effects.ts.
- landscape/ (8 png): base-wide, kesh-nest-in-game/v2, ore-and-metal-sites, rocks-on-steep-ground, scenery-props, terran-pad-in-game/v2. Screenshots/concept renders of the in-game landscape; not game assets (the actual GLBs live in public/assets/models/props etc).
- canisters/ canisters-and-deaths.jpg: proof/screenshot of canisters + unit deaths (matches canisters.ts + effects.unitDeath); not an asset.
- weapons/: halo-blades-v1.gif/.mp4, weapon-effects-v1.gif/.mp4: preview captures of weapon effects (halo blades = Halo fighter lightning). Not loaded by game.
- economy/ (3 png): haulers-and-crates, miner-and-hauler-closeup, raw-ore-hauling. Screenshots of the miner/hauler/crate economy visuals; not loaded.
Conclusion: all five folders are reference/proof captures or offline tool output; none feeds the shipped game.

## GAPS
Terrain/world
1. No map themes/biomes: one shared DAYLIGHT_MOOD sky, one ground palette per edition; no per-map or per-campaign skies (SceneMood unused beyond default).
2. No weather of any kind.
3. Scenery props identical in both editions (8 props, no Fun rocks/plants/alien flora); only deposits and ground colour are Fun-specific. Fun palette teal + Classic props = possible mismatch (unverified visually).
4. No live trees, no ruin scenery props, no water shader/animation (flat plane), no destructible/solid props (props never block units).
5. Fog of war snaps by cell, no soft edge; drop beam is a plain cylinder (placeholder look).
6. Skirmish only 7 maps; theme field absent from schema; two training maps and campaign maps share the same look.
Effects
7. Fun edition on main: weapon muzzle/projectile/impact/missile/laser/shell, structure death, wrecks, ruins, landing flame all still Terran (branch fixes most).
8. No shield effect, no heal/repair beam, no build-complete or research-complete effect, no touchdown FX on main (branch adds), no screen shake or unit hit flash on main (branch adds).
9. `spore` weapon path is dead code. Structure turrets (human+alien, same data) share default tracer; Fun turrets get no distinct fire.
10. Wrecks/ruins/selection rings/health bars identical in both editions.
11. fx-library flipbooks and atlases (explo_*, fire_loop, smoke_plume, dust_burst) are rendered but never used in the game.
Audio
12. On main 9 of 12 SoundEvent types never fire: weapon, explosion, dropBeam, mining, delivery, pack, deploy, aircraftLaunch, aircraftLand. Music is rebuilt per frame (effectively silent in play) and always 'human'.
13. No sound on main for: any weapon, impacts, deaths, building collapse, build/deploy, landing, income, mining, aircraft, build/research complete, win/lose, UI taps and menus.
14. Even on the branch: no UI tap sounds, no win/lose/mission-complete sting, no research-complete/build-complete sound (generic alert beep only), all alert kinds except underAttack share one tone, no voice lines, no ambient loops, no sound files (everything synthesised).
15. No Fun-edition audio: Xylos use the Terran music theme and Terran weapon patches (weapon patch only switches on `alien` flag); no Xylos SFX.
16. Weapon sound lookup in main matches by substring (missile/artillery/pulse); `pulse` and `artillery` do not match any real weapon id (real ids: shell, cannon, etc.), so main would give most guns the same 260 Hz blip even if fired.
17. Opening film has no audio track in either edition.
Branch status caveat: all branch fixes are unmerged; main remains as described above.
