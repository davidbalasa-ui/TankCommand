# TankCommand: units, structures, research inventory

Read-only inventory of /home/user/TankCommand (branch `main`, HEAD cd5724d "Fun opening film v2 ... (#49)"). Nothing was built, rendered or modified. Triangle counts come from parsing the glTF JSON chunk (index count / 3, times node instance count) of the shipped GLBs. "Fun" tri counts are noticeably lower than Classic.

## 0. How editions work (evidence)

- `src/assets/edition.ts:1-58`. `detectEdition()` reads `?edition=fun|classic` and `localStorage tc.edition`. `applyEdition()` swaps any manifest asset `X` for its sibling `X.fun`. It then drops the `.fun` entries and drops `X.lod` (the Fun models have no LOD). Called from `src/app.ts:313`.
- Classic and Fun share one build and one set of data rows. Unit and structure stats do not differ per edition (`src/data/units.placeholder.json`, `structures.placeholder.json`). The only per-edition data is which GLB gets loaded.
- Fun display names: no per-edition name table exists. `grep` for "edition" in src finds only `ui/introFilm.ts`, `app.ts`, `assets/edition.ts`, `render/renderer.ts` (funEdition flag, line 3330), `render/effects.ts` and `render/groundPalette.ts`. So the in-game UI shows the data-row name (Lancer, Outrider, ...) in both editions. The Xylos names (Manta, Shade, ...) and Fun structure names (Hive Crater, Stab Pump, ...) exist only as manifest `credit.title` strings (`public/assets/manifest.json`). I did not find the UI reading them (not exhaustively verified).
- Fun-specific code paths: Xylos death effect (violet vein rupture, `effects.ts:719-757`, called at `renderer.ts:4076`), Xylos canister launch (`effects.ts:759`, `renderer.ts:3508`), ground palette (`groundPalette.ts`), charging turret glow (`renderer.ts:2765-2880`, driven by a node `extras.charge` flag only present in Fun turret models), intro film.
- Texture model: every GLB embeds its own textures (no external atlas file). Classic units carry 4-5 JPEGs each (emissive, normal, base, ORM, plus a shared `terran_tread` on Terran tanks). Fun models carry one shared atlas as 3 PNGs (`atlas_xylos_{emis,base,mr}` for Xylos, `atlas_arcadian_{emis,base,mr}` for Arcadian, with no normal map). Classic `*_lod.glb` files contain geometry only (0 materials, 0 images). Fun deposit models have no images (plain materials).
- No GLB in the game contains glTF `animations` (all 0). All motion is procedural, driven by `extras.anim` on pivot nodes (`src/render/partMotion.ts:1-60`) plus renderer code.

## 1. Animation systems used for the matrix (generic, apply to every unit)

| Capability | Where | Applies to |
|---|---|---|
| Hover bob (0.07 m ground hover, 0.18 m airborne), keyed only on `movement==='hover'` or lift>0.3 | `renderer.ts:2596-2609`; `floats` set at `renderer.ts:2528` | hover tanks (Skimmer/Glider) and all aircraft |
| Aircraft lift easing (rise/descend) and banking into turns | `renderer.ts:2575, 2597-2609` | aircraft |
| Hull pitch/roll from terrain | `renderer.ts:2585-2592` | all ground units |
| Turret tracking: `TurretPivot` rotates to `turretHeading` | `renderer.ts:2611-2623`; `wrecks.ts:44-50` | only models with a `TurretPivot` node (see per-unit table) |
| Fire fallback: turret kick 0.28*recoil and hull rock | `renderer.ts:2614-2640` | any unit that fires; stronger when the GLB has scene `extras.fire` |
| Muzzle flash/blast drawn by the game, not the GLB's `flash` parts | `effects.ts:459-560`; `partMotion.ts:30-31` | all units |
| Alien idle gold arcs (random, 2.5% per frame) | `renderer.ts:2648-2651`; `effects.ts:390` | every alien-faction unit, both editions |
| Death: blast + debris + persistent burning wreck (blackened own model, turret tossed, sinks after 30 s) | `renderer.ts:4064-4083`; `wrecks.ts:1-137`; `effects.ts:719` | all units, both editions. Arcadian adds gold lightning, Xylos in Fun adds violet burst |
| Structure death: blast + slumped ruin + burner | `renderer.ts:4085-4097`; `effects.ts:774` | all structures |
| Structure idle: node `anim` spin/swing/slide `when:always` | `partMotion.ts:1-60`; set in the GLBs | per-structure table |
| Gun recoil on tower guns (barrel/turret) | `renderer.ts:2890-2900, 4038, 4152-4211` | towers with `TurretPivot` |
| Unfold: packed pose to deployed, per part, plus reverse for packing | `unfold.ts`; `renderer.ts:2812-2830` | structures whose GLB nodes carry `extras.packed` |
| Plain rise (scale-up with overshoot, 1.2 s) when no fold data | `renderer.ts:2443-2458`, `UNFOLD_MS` at line 57 | structures without `packed` data |
| Deploy puff | `effects.ts:848`; `renderer.ts:2801-2809` | all structures on deploy |
| Pad delivery landing (dropship descends on the pad, 42 m drop) | `renderer.ts:3236-3262` | any bought item (packed unit, or the pad itself) |
| `when:'idle'` motions (turret sweeping, hull shake) | `partMotion.ts:144-146` says these belong to the art viewer only | NOT played in game |

## 2. Units (35 rows in `src/data/units.placeholder.json`)

Stats source for all rows: `src/data/units.placeholder.json` (schema `src/data/unitSchema.ts`, loaded by `src/data/dataRegistry.ts`, built in `src/data/simData.ts`). Model id is `modelAssetId` in that file, resolved through `public/assets/manifest.json`. All units are "Built+live (on main)" and appear in both editions, unless a Gap is flagged. "Fun = distinct" means a `.fun` manifest sibling exists.

Notation: tris C/F = Classic / Fun triangles. LOD = `*_lod.glb` exists (Classic only; Fun never has LOD by design). TP = model has a `TurretPivot` node. Anim columns state the Classic GLB first, then Fun after a slash.

### 2a. Terran (id `human`) vs Xylos (Fun)

| Unit id | Classic name | Fun model (manifest title) | Role | Stats | Classic file | Fun file | Tris C/F | LOD | Texture C / F | Idle | Move | Turret tracking | Fire | Death/wreck | Packed to structure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| unit.human.light_tank | Lancer | Xylos Manta | light tank | ore100 hp220 spd8 cannon d22 r12 | human/lancer.glb | fun/xylos_manta.glb | 15662 / 2598 | yes | lancer_* x4 + terran_tread / atlas_xylos | no (viewer-only idle) / no | yes: tread scroll when moving / no | yes TP / yes TP | yes: 8 recoil parts + scene fire kick / partial: generic kick + muzzle only | yes / yes (violet) | n/a |
| unit.human.scout | Outrider | Xylos Shade | scout | ore75 hp80 spd11 autocannon d6 r8 | human/outrider.glb | fun/xylos_shade.glb | 11110 / 1242 | yes | outrider_* / atlas_xylos | partial: 2 spin always / no | yes: 6 parts when moving (spin x7, slide) / no | yes / yes | yes recoil 4 + kick / partial generic | yes / yes | n/a |
| unit.human.ore_miner | Prospector | Xylos Leech | miner | ore100 hp120 spd6, carry 20, mine 4/s | human/prospector.glb | fun/xylos_leech.glb | 14718 / 2062 | yes | prospector_* / atlas_xylos | no / no | yes: tread scroll / yes: 12 leg swings when moving | n/a (no weapon) | n/a | yes / yes | n/a |
| unit.human.tug | Hauler | Xylos Coil | hauler | ore50 hp100 spd7, carry 30 | human/hauler.glb | fun/xylos_coil.glb | 13912 / 1676 | yes | hauler_* / atlas_xylos | no / no | yes: tread scroll / yes: 12 leg swings moving | n/a | n/a (swing arm when `working`; Coil swing is `moving` only) | yes / yes | n/a |
| unit.human.repair | Mender | Xylos Suture | repair truck | ore150 hp120 spd7 | human/mender.glb | fun/xylos_suture.glb | 14004 / 1180 | yes | mender_* / atlas_xylos | no / no | yes: scroll / no | TP on Mender / none on Suture | n/a; works anim: swing x2 + flicker when `working` / no | yes / yes | n/a |
| unit.human.radar | Watchman | Xylos Gaze | radar truck, sensor 60 | ore100 hp100 spd7 | human/watchman.glb | fun/xylos_gaze.glb | 13246 / 1424 | yes | watchman_* / atlas_xylos | yes: dish spin x2 always / no | yes: scroll / no | spinner (TP is a spinner) / none | n/a | yes / yes | n/a |
| unit.human.hover_tank | Skimmer | Xylos Wraith | hover tank | ore150 hp180 spd10 cannon d15 r11 | human/skimmer.glb | fun/xylos_wraith.glb | 13640 / 1456 | yes | skimmer_* / atlas_xylos | yes: fan spin x4 always, plus code hover bob / code hover bob only | yes: bob + pitch/roll / same | yes / yes | yes: recoil 8 + kick / partial generic | yes / yes | n/a |
| unit.human.fighter | Falcon | Xylos Razor | fighter (air) | ore300 hp90 spd18 laser d12 r14 | human/falcon.glb | fun/xylos_razor.glb | 3064 / 790 | yes | terranhornet_* / atlas_xylos | no part anim; code bob+bank / same | code lift+bank / same | no TP / no TP | partial: laser muzzle only / same | yes / yes | n/a |
| unit.human.bomber | Condor | Xylos Brood | bomber (air) | ore400 hp130 spd12 bombs d40 | human/condor.glb | fun/xylos_brood.glb | 2824 / 1052 | yes (but `condor_lod` is 2824 tris, no reduction) | terranhammerhead_* / atlas_xylos | no part anim / same | code only / same | no TP / no TP | no part anim; bombs effect / same | yes air-crash / yes | n/a |
| unit.human.heavy_tank | Bulwark | Xylos Talon | heavy tank | ore300 hp520 arm9 spd5 heavy_cannon d70 | human/bulwark.glb | fun/xylos_talon.glb | 23818 / 2572 | yes | bulwark_* / atlas_xylos | partial: swing x2 always / no | yes: scroll / no | yes / yes | yes: recoil x8 + swing + kick / partial generic | yes / yes | n/a |
| unit.human.missile_tank | Javelin | Xylos Lash | missile tank | ore200 hp150 spd7 missile d14 r18 | human/javelin.glb | fun/xylos_lash.glb | 13700 / 1498 | yes | javelin_* / atlas_xylos | partial: swing+spin always / no | yes: scroll / no | yes / yes | yes: 4 `launch` tubes + kick / partial generic | yes / yes | n/a |
| unit.human.artillery | Longbow | Xylos Spire | artillery | ore400 hp140 spd4 shell d22 r34 (arc) | human/longbow.glb | fun/xylos_spire.glb | 15084 / 774 | yes | longbow_* / atlas_xylos | partial: spin always / no | yes: scroll / no | yes / yes | yes: recoil x4 + kick; shell arc `shellArc.ts` / partial generic | yes / yes | n/a |

### 2b. Arcadian (id `alien`, internal ids may say kesh/alien) Classic vs Fun restyle

| Unit id | Name | Role | Stats | Classic file | Fun file | Tris C/F | LOD | Texture C / F | Idle | Move | Turret | Fire | Death |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| unit.alien.light_tank | Lumen | light tank | as Lancer | alien/stinger.glb | fun/lumen.glb | 18128 / 2352 | yes | stinger_* / atlas_arcadian | no part anim; alien arcs / same | no part anim / no | TP / TP | partial: recoil+flash parts + scene fire kick / partial generic | yes |
| unit.alien.light_skimmer | Darter | scout | as Outrider | alien/darter.glb | fun/darter.glb | 14916 / 2508 | yes | darter_* / atlas_arcadian | no / no | no / no | TP / TP | recoil x2 + kick / generic | yes |
| unit.alien.ore_miner | Sifter | miner | as Prospector, modelScale 1.3 | alien/gorger.glb | fun/sifter.glb | 16612 / 2196 | yes | gorger_* / atlas_arcadian | no / no | no / no | n/a | n/a (drum spin `mining` Classic only) | yes |
| unit.alien.tug | Ferrier | hauler | as Hauler | alien/ferrier.glb | fun/ferrier.glb | 14640 / 1080 | yes | ferrier_* / atlas_arcadian | no / no | no / no | n/a | n/a | yes |
| unit.alien.repair | Weaver | repair | as Mender | alien/weaver.glb | fun/weaver.glb | 14032 / 1774 | yes | weaver_* / atlas_arcadian | yes: spin always / no | no / no | spinner / none | n/a | yes |
| unit.alien.radar | Seer | radar truck | sensor 60 | alien/seer.glb | fun/seer.glb | 11892 / 1472 | yes | seer_* / atlas_arcadian | yes: spin always / no | no / no | spinner / none | n/a | yes |
| unit.alien.glider | Glider | hover tank | as Skimmer | alien/glider.glb | fun/glider.glb | 16964 / 1708 | yes | glider_* / atlas_arcadian | code hover bob only / same | bob + pitch/roll / same | NO TP in either edition | recoil x2 parts / none; generic only | yes |
| unit.alien.saucer | Disc | heavy gunship (air) | ore500 hp260 ground_beam d35 r4 | alien/disc.glb | fun/disc.glb | 19092 / 1888 | yes | disc_* / atlas_arcadian | yes: spin always / no (bob+bank only) | code lift+bank / same | spinner / none | beam effect only | yes air-crash |
| unit.alien.fighter | Halo | fighter (air) | lightning d12 r14 | alien/halo.glb | fun/halo.glb | 3184 / 1504 | yes | keshhalo_* / atlas_arcadian | no part anim / same | code only / same | none | lightning muzzle / same | yes |
| unit.alien.dragonfly | Dragonfly | interceptor (air) | ore250 hp110 spd20 lightning d26 | alien/dragonfly.glb | fun/dragonfly.glb | 7196 / 3298 | yes | dragonfly / atlas_arcadian | yes: 2 swings always (wing/tail) / no | code only / same | none | lightning muzzle / same | yes air-crash |
| unit.alien.heavy_tank | Aegis | heavy tank | as Bulwark | alien/carapace.glb | fun/aegis.glb | 28132 / 2412 | yes | carapace_* / atlas_arcadian | no / no | no / no | TP / TP | recoil + kick / generic | yes |
| unit.alien.missile_tank | Flare | missile tank | as Javelin | alien/spitter.glb | fun/flare.glb | 15756 / 3092 | yes | spitter_* / atlas_arcadian | no / no | no / no | TP / TP | yes: 6 `launch` parts + kick / generic | yes |
| unit.alien.artillery | Sunfall | artillery | as Longbow, modelScale 1.5 | alien/mortar_beast.glb | fun/sunfall.glb | 19192 / 2330 | yes | mortar_beast_* / atlas_arcadian | no / no | no / no | TP / TP | scene fire kick only, flash part / generic | yes |

### 2c. Packed deployable towers (units that deploy into structures). Role: deployable tower, hp 100-240, spd 2.5, cost 0 (obtained by buying the structure; `deploysTo`, `deploySec` 1-1.5)

| Unit id | Name | Deploys to | Classic file (tris, LOD) | Fun file (tris) | Fun distinct? |
|---|---|---|---|---|---|
| unit.human.turret_packed | Bastion (packed) | structure.human.turret | human/bastion_packed.glb (11796, yes) | fun/structures/xylos_s_turret_packed.glb (1886) | yes |
| unit.human.missile_battery_packed | Harpoon (packed) | structure.human.missile_battery | human/spire_packed.glb (7172, yes) | xylos_s_missile_packed.glb (1332) | yes |
| unit.human.radar_tower_packed | Radar Tower (packed) | structure.human.radar | human/radar_tower_packed.glb (6864, yes) | xylos_s_radar_packed.glb (1284) | yes |
| unit.human.metal_station_packed | Metal Station (packed) | structure.human.metal_station | human/metal_station_packed.glb (7288, yes) | xylos_s_metal_packed.glb (1946) | yes |
| unit.human.air_base_packed | Airfield (packed) | structure.human.air_base | human/air_base_packed.glb (7296, yes) | xylos_s_air_packed.glb (1606) | yes |
| unit.alien.turret_packed | Sentinel (packed) | structure.alien.turret | alien/thornmound_packed.glb (8310, yes) | arcadian_s_turret_packed.glb (2994) | yes |
| unit.alien.missile_battery_packed | Corona (packed) | structure.alien.missile_battery | alien/spore_tower_packed.glb (7244, yes) | arcadian_s_missile_packed.glb (2024) | yes |
| unit.alien.radar_tower_packed | Oracle (packed) (manifest title "Seer Spire (packed)") | structure.alien.radar | alien/radar_tower_packed.glb (7144, yes) | NONE | NO: falls back to the Classic file in Fun |
| unit.alien.metal_station_packed | Metal Siphon (packed) | structure.alien.metal_station | alien/metal_station_packed.glb (8252, yes) | arcadian_s_metal_packed.glb (2872) | yes |
| unit.alien.air_base_packed | Aerie (packed) | structure.alien.air_base | alien/air_base_packed.glb (8688, yes) | arcadian_s_air_packed.glb (2048) | yes |

Animation of packed towers:
- Move: the Terran packed vehicles have a tread `scroll` when moving (`human/*_packed.glb`, 1 `anim` each). Arcadian packed and all Fun packed models have no `anim`, so there is no move motion.
- Idle and turret: none.
- Fire: none (they do not fire while packed).
- Deploy/unfold: played by the structure side (section 3). Death uses the generic wreck.
- Missing from packed set: there is no packed pad or packed lab. Pads arrive by landing, and labs are not buyable (campaign only).

### 2d. Other model files not tied to a unit row

- `public/assets/models/human/poc_tank.glb` (2230 tris, 5 materials, no textures). Manifest id `unit.human.poc_tank`, tag `poc`. No unit row references it. `renderer.ts:55` loads it as `TANK_ASSET_ID` (fallback tank, line 2105, 2171). It is a "proof-of-concept placeholder" and has no Fun sibling.

## 3. Structures (16 rows in `src/data/structures.placeholder.json`; schema `structureSchema.ts`)

All 14 real structures are `placeholder:false`. The two Shard structures are `placeholder:true, buyable:false`. Footprints are in the stats file.

| Structure id | Classic name / Fun name | Role | Stats (ore, hp, notes) | Classic file (tris) | Fun file (tris) | Fun distinct? | Texture C / F | Idle | Turret tracking | Fire anim | Deploy/unfold | Build/land anim |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| structure.human.landing_pad | Landing Pad / Hive Crater | pad, hp1200, 6x6 | structures/terran_landing_pad.glb (3892) | fun/structures/xylos_s_pad.glb (1512) | yes | terranpad* / atlas_xylos | yes: spin always / yes: spin always | n/a | n/a | no (no `packed` data) | yes: whole pad descends with flame (`renderer.ts:3236`), same in both |
| structure.alien.landing_pad | Landing Ring / Crescent Gate | pad | structures/kesh_landing_nest.glb (7788) | arcadian_s_pad.glb (1444) | yes | kesh / atlas_arcadian | yes: 2 spins / yes: spin | n/a | n/a | no | yes (same code) |
| structure.human.metal_station | Metal Station / Stab Pump | ore->metal, ore200 hp600, 1.5 metal/s, must sit on a metal deposit | terran_metal_station.glb (8392) | xylos_s_metal.glb (1946) | yes | / atlas_xylos | yes: spin always / yes: slide always | n/a | n/a | yes (`packed` x7 / x10) | via packed unit landing + unfold |
| structure.alien.metal_station | Metal Siphon / Cutter Bore | same | kesh_metal_siphon.glb (8252) | arcadian_s_metal.glb (2872) | yes | / atlas_arcadian | yes spin / yes spin | n/a | n/a | yes | same |
| structure.human.turret | Bastion Gun / Lance Bulb | gun tower, ore150 hp400, d15 r14 | terran_turret.glb (12900) | xylos_s_turret.glb (1886) | yes | / atlas_xylos | no / no | yes TP / yes TP | yes: barrel recoil measured from the model (`renderer.ts:4152-4211`) / yes recoil plus charge glow (`extras.charge`, `renderer.ts:2865-2880`) | yes (`packed` x4 / x8) | packed unit then unfold |
| structure.alien.turret | Sentinel / Horned Lance | gun tower | kesh_thornmound.glb (8310) | arcadian_s_turret.glb (2994) | yes | / atlas_arcadian | no / no | TP / TP | recoil / recoil + charge | yes | same |
| structure.human.missile_battery | Harpoon Battery / Quill Mound | missile tower, ore200 hp350, missile d11 r20 | terran_missile_battery.glb (8276) | xylos_s_missile.glb (1332) | yes | / atlas_xylos | no / no | TP / TP | partial: generic gun recoil only (no `launch` parts) / yes: 12 `launch` parts | yes | same |
| structure.alien.missile_battery | Corona / Pod Banks | missile tower | kesh_spore_tower.glb (7244) | arcadian_s_missile.glb (2024) | yes | / atlas_arcadian | no / no | TP / TP | partial / yes: 6 launch parts | yes | same |
| structure.human.radar | Radar Tower / Caged Eye | radar, ore150 hp250, sensor 30 | terran_radar.glb (7968) | xylos_s_radar.glb (1284) | yes | / atlas_xylos | yes: dish spin always / yes spin | spinner | n/a | yes | same |
| structure.alien.radar | Oracle / (Fun) Oracle | radar, footprint 1x1 | kesh_seer_spire.glb (7144) | fun/oracle.glb (1762), a unit-style model reused | yes (model), but see Gaps | / atlas_arcadian | yes spin / no | n/a | n/a | Classic yes (`packed` x4), Fun NO: oracle.glb has no `packed` data so it plain-rises | classic packed unit; Fun uses the Classic packed vehicle |
| structure.human.lab | Research Lab / Crystal Brain | lab, ore300 hp500, `buyable:false` (campaign only per `research.ts:1-8`) | terran_lab.glb (3392) | xylos_s_lab.glb (1648) | yes | / atlas_xylos | no / yes: spin always | n/a | n/a | no | plain rise only |
| structure.alien.lab | Star Vault / Gimbal Sun | lab, `buyable:false` | kesh_gene_vault.glb (7818) | arcadian_s_lab.glb (1156) | yes | / atlas_arcadian | yes spin / yes spin | n/a | n/a | no | plain rise |
| structure.human.air_base | Airfield / Tongue Roost | airbase, ore300 hp500, capacity 4 | terran_air_base.glb (8400) | xylos_s_air.glb (1606) | yes | / atlas_xylos | yes spin / yes: spin + 5 swings | n/a | n/a | yes | packed unit then unfold |
| structure.alien.air_base | Aerie / Arch Dish | airbase | kesh_hive_roost.glb (8688) | arcadian_s_air.glb (2048) | yes | / atlas_arcadian | yes spin / yes spin | TP spinner | n/a | yes | same |
| structure.alien.shard_core | The Shard (placeholder, campaign alien_22 only) | crystal core, hp6000 arm10, shard weapon d70 r26 | structures/shard_core.glb (2690) | none | NO, shared | own | n/a (heart bobs, spins, flares in code `renderer.ts:57, 4044`) | yes TP | yes lance (`effects.shardLance`) | no | plain rise |
| structure.alien.shard_spire | Shard Spire (placeholder) | crystal tower hp1000 | structures/shard_spire.glb (1282) | none | NO, shared | own | n/a | yes TP | yes lance | no | plain rise |

Notes on structures:
- No Classic structure model has a LOD file. Manifest has `.lod` entries only for units, packed units and props.
- Structure death: all structures use the generic blast, ruin and burner (`renderer.ts:4085-4097`). Arcadian vs Terran/Xylos differ only by the `alien` flag.
- Shard files sit in `structures/` and have the manifest ids `structure.shard.core` and `structure.shard.spire` (faction neutral). They are used only by `src/data/missions/campaign/alien_22_vesper_falls.json:263-275`.
- Ore and metal deposits are props, not structures: `props/deposit_ore.glb`, `deposit_metal.glb` (with LOD) and Fun `fun/structures/deposit_ore_fun.glb` (1776 tris), `deposit_metal_fun.glb` (2086 tris). Living ore light in Fun: commit bb05b27.
- Scenery props (boulder, cliff, dead_tree, grass, rock_cluster, shrub, slab, tendril) and `textures/terrain_detail.jpg` are shared by both editions (no Fun variants). Only the ground colours differ (`groundPalette.ts`).

## 4. Research and upgrades (separate table)

Source: `src/data/research.placeholder.json` (16 nodes, 8 per faction), logic `src/sim/research.ts`, `src/sim/upgrades.ts`, costs in `src/sim/tuning.ts:95-98`. Research costs ore+metal and takes time. The side researches one thing at a time, ordered from a locked card, with no lab needed (`research.ts:1-8`). The lab is campaign-only. None of the nodes has data-level "visual" fields.

Same 8 nodes per faction (`research.human.*` and `research.alien.*`):

| Node | Cost (ore/metal), sec | Requires | Unlocks | Upgrade kinds it enables | Visual in game |
|---|---|---|---|---|---|
| sensors | 100/50, 30 | none | structure radar, unit radar truck | stealth | none (UI card only); stealth only changes vision rules (`vision.ts:111-156`), no cloak shader or effect |
| field_repair | 100/50, 30 | none | repair truck (Mender/Weaver) | none | only the unlocked unit |
| fortifications | 100/50, 30 | none | structure missile_battery | armor | none |
| heavy_armor | 100/50, 30 | none | heavy tank (Bulwark/Aegis) | none | only the unlocked unit |
| missiles | 100/50, 30 | none | missile tank (Javelin/Flare) | fireRate | none |
| heavy_ordnance | 150/100, 45 | missiles | artillery (Longbow/Sunfall) | none | only the unlocked unit |
| hover_drive | 100/50, 30 | none | hover tank (Skimmer/Glider) | none | only the unlocked unit |
| aviation | 150/100, 45 | sensors | structure air_base; human: fighter, bomber; alien: fighter, dragonfly, saucer | none | only unlocked units/structure |


Per-unit upgrades (`upgrades.ts`, `tuning.ts:95-98`): each costs 60 ore + 30 metal, once per vehicle.

| Upgrade | Effect | Which units/structures offer it (data `upgrades` arrays) | Visual |
|---|---|---|---|
| fireRate | reload x0.7 (`UPGRADE_FIRE_RATE_FACTOR`; burst spacing unchanged, `weaponCycle.ts:34-42`) | tanks and towers listing it | none |
| armor | +3 armor (`UPGRADE_ARMOR_BONUS`, `upgrades.ts:11-18`) | same | none (no plating or tint) |
| stealth | unit hidden from enemies beyond a reduced sight range (`vision.ts:111-158`) | units listing it | none |

Grep of `src/render` finds no read of `unit.upgrades` or research state, so there is no render-side visual for any research or upgrade (HUD labels only: `app.ts:1082`, `ui/hud.ts:489, 857`, `ui/basePanel.ts`). Per-unit upgrade lists are in each unit/structure row's `upgrades` field (e.g. Lancer `["fireRate","armor"]`; towers `["fireRate","armor"]`).

## 5. Art source folders under /mnt/project-files/ (only the named subfolders were listed)

- fun-game-models/: Dec 3 snapshot of 26 Fun GLBs (14 Arcadian restyle + 12 Xylos) plus 6 atlas PNGs (`atlas_{arcadian,xylos}_{base,emis,mr}.png`) and `glbsheet.png`. All 26 model names exist in the game under `public/assets/models/fun/` (game copies are different sizes, so they are later re-exports, e.g. game `aegis.glb` 78 KB vs 56 KB here). No structures here. Nothing built-but-not-installed.
- arcadian-2500/: Arcadian rework scripts (`arc.py`, `arc_more.py`, `arc_more2.py`, `xyl_more*.py`, `post.py`), `set1/` (darter, disc, dragonfly, flare, oracle as `*_2500.glb` plus mp4), `set2/` (aegis, ferrier, glider, halo, lumen, seer, sifter, sunfall, weaver), `sketches-1500/` (1500-tri sketch GLBs and a JPG). All 14 Arcadian roster members are installed in the game. These `_2500` and `_1500` files are earlier iterations, not installed as such.
- xylos-2500/: 13 mp4 turntables of the Xylos units plus `xylos_new8_sheet.jpg`. No GLBs here (no unit named without a game model: brood, coil, gaze, lash, leech, manta, razor, shade, spire, suture, talon, wraith are all installed).
- xylos-examples/: early Xylos design rounds: `xylos.py`, GLBs `xylos_maw.glb`, `xylos_shard.glb`, `xylos_wraith.glb` (early), `round2/` (xylos2.py plus manta/spire/talon/wraith GLBs), `round3-wip`, `round5`, `round6`, `round6-terrifying` (mp4 comparisons). Models NOT in the game: `xylos_maw.glb` and `xylos_shard.glb` (early concept creatures with no unit row; unverified whether used as a base for another model). The round2 GLBs are superseded by the installed `xylos_manta/spire/talon/wraith`.
- fun-rework/: 25+ mp4 turntables (one per Fun unit), `miners-haulers/` (coil, leech, sifter, ferrier videos), `structures/` (mp4 for Arcadian air-base, lab, metal-station, missile-battery, pad, turret; Xylos air-base, lab, metal-station, missile-battery, pad, radar, turret; ore-site, metal-site; plus `in-game-arcadian-base.png`, `in-game-xylos-base.png`). There is NO Arcadian radar structure video (matches game, where the Arcadian radar is the unit-style `oracle.glb`). Folder holds a `structures/round2` subfolder, not listed further.
- fun-roster-scripts/: the Blender scripts that generate the Fun roster. `arc.py` (Arcadian units, 78 KB), `arc_more*.py`, `xyl_more.py`, `xyl_more2.py` (Xylos units), `mh.py` (miners/haulers), `xs.py` (Xylos structures: `x_s_pad/metal/turret/radar/lab/air/missile`), `as_.py` (Arcadian structures: `a_s_pad/metal/turret/lab/air/missile`, no radar), `fun2.py` (unfold packing, "same order and easing as the game's unfold.ts", exports structures with `packed` poses and packed vehicles), `dep.py` (deposits), plus `*_bak*.py` backups and helpers (`glbinfo.py`, `glbsheet.py`, ...). Every Fun unit and structure in the game has a script here; the Arcadian radar is covered only as `oracle` in `arc.py`/`as_.py` (references only; no `a_s_radar` builder exists).
- art-v2/ (top level and pass folders only): `pass1`-`pass8` (JPG/MP4 review renders per model: pass1 50 files, pass2 69, pass3 5 shard/alien before-after, pass4 13 unfold videos for hive_roost/metal_siphon/seer_spire/terran air base/metal station/radar, pass5 15 dragonfly v3-v5 files, pass6 28 before/after plus firing videos, pass7 18 scifi Terran samples, pass8 `blast/`, `scenery/` (with `models/props` GLBs: boulder, cliff, dead_tree, deposit_metal, deposit_ore, grass, rock_cluster, shrub, slab, tendril, all installed), `terran/`), `arcadian-readability/` (closeups, in-game before/after), `handoff/` (`dragonfly.glb`, `dragonfly_lod.glb`, Classic dragonfly handoff, installed as `alien/dragonfly*.glb`), `unfold/` (`tower-unfold-frames.png`). These are Classic renders; the Blender source for Classic is in the repo at `tools/art/v2/*.py`.
- art-samples/: Nov 11 first-pass samples: `crystal.glb`, `lancer.glb`, `stinger.glb` (v1), `v2/` (crystal, darter, lancer, myco, ore_opal, ore_pink), `v3/`, `sets/` (comparison PNGs), `anim/` (mushroom-crawl, end-game-crystal). Superseded drafts; none installed as-is. The `myco` mushroom tank and `crystal` end-game model are not installed under those names (the Shard files are the crystal heir; verified only by name, not by geometry).
- spore-design/: Nov 11-12 design exploration for the mushroom/spore faction: `sketch.py`, `spore.py`, `spore2.py`, `spore_sample1.py`, sketch PNGs, walk-and-fire gif/mp4 of two sample units (sample1, sample2 "root crawler/artillery"). No GLBs. Not installed (the faction became Arcadian; unverified link).
- capital-ships/: only `v1/` with 4 images (`arcadian-mothership.jpg`, `terran-dreadnought.jpg`, `kesh_hero.png`, `terran_hero.png`). Concept art only; no capital-ship unit exists in the game.
- landing-pads/: 4 PNG previews (`kesh-nest*.png`, `terran-pad*.png`). Both are installed (`kesh_landing_nest.glb`, `terran_landing_pad.glb`).
- weapons/: `halo-blades-v1.{gif,mp4}` and `weapon-effects-v1.{gif,mp4}`. Preview videos only. Halo ring blades rotating (shown in v1) are not in the installed `halo.glb` (no `anim` extras, see Gaps).

Game units with Blender source visible:
- Classic: every unit, structure and packed vehicle has a builder in `tools/art/v2/` (terran_units.py, terran_structures.py, kesh_units.py, kesh_structures.py, towers.py, shard.py, props.py, gamepack.py, lod.py, motion.py). Grep by unit name hit at least one script for every Classic name.
- Fun: every unit has a builder in fun-roster-scripts/.
- No Blender source found for `poc_tank.glb` (no builder named for it in tools/art/v2; `blender-poc/` exists in /mnt/project-files but was not part of the requested list and was not opened).

## 6. Gaps

1. Missing Fun asset, shared across editions. There is no `unit.alien.radar_tower_packed.fun` and no `arcadian_s_radar_packed.glb` (manifest checked; no file in `public/assets/models/fun/structures/`). In Fun the Arcadian radar is delivered in the Classic Kesh packed model `alien/radar_tower_packed.glb`, a different visual language and atlas. `fun/oracle.glb` has no `packed` extras, so it cannot unfold part by part and plain-rises (`renderer.ts:2443`). Also, `as_.py` has no `a_s_radar` builder and fun-rework/structures has no Arcadian radar video. Evidence: `public/assets/manifest.json` (no `.fun` for this id), `edition.ts:36-40`.
2. Fun units have almost no part animation. Of 26 Fun unit models only `xylos_coil.glb` and `xylos_leech.glb` carry `anim` (12 leg swings, `when:moving`). The other 24 have none: no tread or leg motion, no fan or dish spin, no recoil or launch parts, no wing or tail motion. Classic ones do (section 2). Fun units rely on generic code only (bob for hover/air, hull pitch/roll, turret kick, muzzle flash).
3. Fun combat visuals are generic. No Fun unit has barrel recoil, a missile `launch` part or a charge glow. Only Fun structures do (missile `launch` on both Fun missile batteries, `charge` on both Fun turrets).
4. Glider (both editions) has no `TurretPivot`, although it is a cannon hover tank (`alien/glider.glb`, `fun/glider.glb`). Turret tracking: no. Whole-hull aim is unverified.
5. Aircraft have no part animation in Classic Terran or Fun: Falcon, Condor, Razor, Brood, Halo (both editions), Disc in Fun, Dragonfly in Fun. Halo's blade ring does not spin (no `anim` in `alien/halo.glb` or `fun/halo.glb`) although `/mnt/project-files/weapons/halo-blades-v1.mp4` exists (whether that design was meant to be installed: unverified).
6. Classic Arcadian ground units have no move animation (no treads or legs): Lumen, Darter, Aegis, Flare, Sunfall, Ferrier. Sifter spins only while mining, Weaver and Seer spin always.
7. `when:'idle'` motions (turret sweep, hull shake) exist in 10 Classic Terran models (hauler, javelin, bulwark, lancer, longbow, prospector, watchman, outrider, mender, skimmer) (the scene-level `idle.shake` extras are also not read by the game: unverified) but are viewer-only and not played in the game (`partMotion.ts:144-146`). No idle motion beyond spin/hover/alien arcs.
8. Structures without unfold data (plain 1.2 s scale-up only): Landing pads (both editions, both factions), Labs (both), Shard core/spire, and the Fun Arcadian radar (Oracle). Packed-tower deploy exists only for turret, missile, radar (not Fun Arcadian), metal station, air base.
9. Research Lab (both factions, both editions) is `buyable:false` and only used in campaign maps; no packed form.
10. Shard Core and Shard Spire (placeholder:true, `structures.placeholder.json`) are used only by campaign mission alien_22; one model each, shared by both editions, no Fun variant. `poc_tank.glb` is a fallback placeholder shared by both editions.
11. Scenery props (10 model types with LOD) and terrain texture are shared by both editions. Only ore and metal deposits (and ground colour) have Fun versions.
12. Fun display names are not implemented. UI shows Terran data names (Lancer, Outrider, Prospector, Hauler, Mender, Watchman, Skimmer, Falcon, Condor, Bulwark, Javelin, Longbow, and structure names Landing Pad, Metal Station, Bastion Gun, Radar Tower, Research Lab, Airfield, Harpoon Battery) when playing Xylos in Fun. The Xylos and Fun structure names exist only in the manifest credit titles. (UI use of those titles not found; not exhaustively verified.)
13. LOD: Fun has none (by design in `edition.ts`; models are 774-3298 tris). Classic structures have no LOD at all. `human/condor_lod.glb` is 2824 tris, the same as the full model (no reduction).
14. Data inconsistencies: `unit.alien.radar_tower_packed` name "Oracle (packed)" vs manifest title "Seer Spire (packed)". `structure.alien.radar` footprint 1x1 vs human radar 2x2 (and alien turret 2x2 vs human 3x3, alien lab 2x2 vs human 3x3). The `deliverySec` of packed units is 1 while `deploySec` is 1-1.5. The upgrade and tuning values are marked "placeholder until Stage 0" in `tuning.ts:95-98`, and `gameplay.json` has `"placeholder": true`.
15. Research and upgrades have no visual feedback in the renderer (no armour plating, stealth shimmer, fire-rate effect). HUD text only.
16. Built outside the game but not installed: `xylos-examples/xylos_maw.glb` and `xylos_shard.glb` (no unit); art-samples `myco.glb` and `crystal.glb` (mushroom tank, end-game crystal drafts); spore-design faction (no GLBs); capital-ships concept art (no unit rows). The `*_2500.glb` and `*_1500.glb` sets in arcadian-2500 and the early fun-game-models copies are superseded by installed `fun/*.glb`. Arcadian structures `a_s_*` and Xylos `x_s_*` are all installed.
17. Source gaps: no Blender source visible for `human/poc_tank.glb`. The Arcadian radar has only the unit-style `oracle` source, no `a_s_radar`. Classic structure `_packed` models share structure scripts (`towers.py`); fine.
