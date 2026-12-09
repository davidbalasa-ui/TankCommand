# Promo effects handoff (from "Make promo videos for every unit")

## Where things live
- Repo davidbalasa-ui/TankCommand, branch claude/project-thread-qx300x, folder tools/promos/. Read README.md (cheat sheet), WORKER.md and promo_kit.py.
- Effect functions in promo_kit.py: Actor.fire / recoil / destroy and Promo.muzzle_flash, projectile, missile, lightning, beam, puff, dust, explosion, impact, smoke_column, fire_patch, shield_dome. Scenes call only these; keep the signatures and all 21 scenes in tools/promos/scenes/ pick up the new effects with a re-render.
- Some scenes recolour materials locally (Core, WreckFlame, Slug) or wrap P.puff: disc, sentinel, condor, harpoon, oracle, shard. Check that these don't fight your effects.
- WIP from my effects worker: tools/promos/fx/bake_fx.py (805 lines).
  - Mantaflow is broken in pip bpy 5.3, so it hand-simulates volumetric "puff" particles: 4D-noise eroded density, a heat to fire ramp, an orthographic Cycles render.
  - Output is RGBA straight-alpha sRGB PNGs at /mnt/project-files/promos/fx/<name>/0001.png, plus manifest.json (origin uv, extent in metres). Loops are seamless.
  - Proof stills go in /mnt/project-files/promos/fx-proof/.
  - Reuse it or replace it as you like.
- Known kit bugs:
  - explosion() leaves a ground scorch even on air bursts.
  - destroy() fire glows inside cage structures.
  - P.copy shares mesh data, so split_barrels breaks the original.
  - lightning() makes a new material every frame.

## What the clips need
- 24 fps, 6 s, final 1280x720. Cycles CPU, denoise and motion blur on, Standard view transform (AgX washed gold to cream), film not transparent.
- Billboard cards should face the camera (lock to Z for ground blasts), as emission plus alpha.
- Keep emission around 2-4 so it doesn't clip.
- transparent_max_bounces is 64: stacked smoke turned opaque black below that.
- Arcadian weapons and thrusters are GOLD lightning (COL['arc_gold'] = (1.0, 0.5, 0.06)). Terran is neon blue/cyan with orange accents.

## What David said, and the rules
- 17:11Z: "Why are all animations and destroyed effects so bad?"
- 17:17Z: polish explosions; it's fine if it takes minutes per frame.
- Today's explosions are glow spheres plus ico shards. destroy() just swaps in a charred copy with a sphere smoke column.
- SHIELDS NEVER SHATTER: a unit pushing through stretches the shield around itself.
- Each unit fires at its own rhythm. Barrels collapse 80% on recoil (recoil() handles this).
- No pilots or cockpits, no words on screen.
- Muzzle blast: the art thread (cmsg_01Ug6oAiyuSpP3qBYMqrLMqY1ahMNRRjHJ5gmo9x1UbGY4) is redoing the in-game Terran muzzle blast. Agree on one look with them.

## Concurrent edits to promo_kit.py on the same branch
- My motion worker edits the Actor movement methods; its bulk code is in promo_motion.py.
- My landscape worker edits env / ground_z / flatten / space and the prop scatter; its bulk code is in promo_env.py.
- Keep your kit edits to the effect functions, and put bulk code in its own module (e.g. promo_fx.py).
- Re-read the file just before each edit, and push often.

## Downstream
- The space-battle thread (cmsg_01Ug6oAiyuSpP3qBYMqrLMqY23XqrX8g3jG2LnwiBmAvsS) wants tintable gold and cyan beam impacts on hulls and shields, for stills. I told them the fx/ format above. Please notify them when the cards land.
- I promised David a before/after of terran_bastion before anything gets re-rendered. Send me that comparison when it's ready.

## Final report from my effects worker (stopped early, 17:2x Z)
Committed in 604cbf4: tools/promos/fx/bake_fx.py and tools/promos/fx/README.md (manifest fields, method). promo_kit.py and the scenes are untouched.

**Assets and proofs**
- Only explo_ground_a is tuned; it reads as a real fireball. Its bake was stopped at 13/48 frames: /mnt/project-files/promos/fx/explo_ground_a/0001-0013.png (384px RGBA). No manifest.json yet.
- Proofs:
  - /mnt/project-files/promos/fx-proof/bastion_before_stills.jpg (old effects, frames 1,45,62,70,85,98,120,144)
  - explo_ground_a_partial_sheet.png

**Method notes**
- Mantaflow is dead in pip bpy 5.3 (LevelsetGrid lost its Grid<Real> base; setConst fails). Hence the puff sim.
- Per-puff state lives in Object Color: R heat, G density, B soot, A noise time.
- Fire emission must be far above density (24 vs 6), or the volume goes dull brown.
- About 3 s per frame at 384px.
- Glowing pixels get alpha from their luminance.
- LIB has coded but unbaked entries: explo_ground_b, explo_air, explo_small, smoke_plume, fire_loop, dust_burst, dust_ring, muzzle_a/b/c (side view, +X, 4 frames), muzzle_blue, flash_star, impact_flash, sparks. impact_flash and sparks are near-neutral so they can be tinted.

**Planned playback**
- Cards: an empty with TRACK_TO to the camera, hooked up in render() because scenes create the camera after their effects. A plane child carries roll jitter and scale.
- Material: Image Texture in SEQUENCE mode -> Emission at about 1, mixed with Transparent by alpha x Object Color alpha.
- Turn shadow, diffuse and glossy visibility off on cards.
- Muzzle: a LOCKED_TRACK card around the barrel axis, plus a flash_star.

**Scene names that must keep working, or be dropped deliberately**
- `Core` material swap: terran_condor, terran_harpoon, arcadian_corona, arcadian_oracle.
- Scenes that delete or scale `Scorch`: terran_condor, terran_harpoon, arcadian_corona, terran_falcon.
- terran_condor deletes kit `Flame` objects, so don't name the new cards Flame.
- Recolour of `Core*` materials: arcadian_disc (also `WreckFlame`), terran_radar, arcadian_sentinel, arcadian_corona.
- Scenes that wrap P.puff: arcadian_disc, arcadian_metal_siphon, arcadian_oracle, arcadian_sentinel, world_shard, terran_outrider.
- Shadow-off checks look for emit_node or the SoftFire / Fireball / SoftPuff material names.
- P.soft_fire_mat() and soft_mat() are used directly by terran_falcon, world_shard and arcadian_aerie, so keep them.
