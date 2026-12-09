# TankCommand audit: render, audio, assets

Scope: `src/render/*` (15 files), `src/audio/audio.ts`, `src/assets/*` (5 files). Callers in `src/app.ts`, `src/game/services.ts` and the model files under `public/assets` were read only to confirm how the scoped code is driven. Nothing was run; every finding is from reading code, so frame-time and draw-call numbers are estimates from the code and the model files, not measurements.

## 1. Score: 5 / 10

The visual side is well above the baseline (pooled instanced effects, instanced units with per-part matrices, real recoil, wrecks, ruins), but the game is close to silent: no weapon, explosion, build or win sound is ever triggered, and the music is rebuilt every frame so it never becomes audible during play. With no screen shake and no hit flash either, combat looks good and feels weightless.

Rough split: visuals 7.5, audio 2, low-end phone readiness 5.

## 2. Issues, ranked by how much a player would notice

Severity is high / medium / low. BUG = wrong behaviour that can be pointed to. FEEL = works as written but weakens the experience.

### TOP 10

**1. TOP 10. Battles are silent: 9 of 12 sound events are never fired.** BUG, high.
- Where: `src/audio/audio.ts:160-200` defines `weapon`, `explosion`, `dropBeam`, `mining`, `delivery`, `pack`, `deploy`, `aircraftLaunch`, `aircraftLand`. The only `playSound` callers in the whole of `src` are `src/app.ts:637` (`orderAck`) and `src/app.ts:821` (`selection`), plus alerts at `src/game/services.ts:159`.
- Why a player notices: tanks fire, shells land, buildings collapse and nothing is heard. Only taps and alert beeps make sound.
- Fix: the renderer already detects every event at the right moment. Give `RenderView` an `onSound` callback and call it from `syncProjectiles` (new projectile: `weapon`; removed projectile: small `explosion`), `unitDied`, `structureDied`, the `effects.deploy` call at `renderer.ts:2802`, `canisterLaunch`, pad landing and cargo lift-off. Throttle per event type (see issue 14).

**2. TOP 10. Music is torn down and rebuilt every frame, so it is near-silent in play and only swells when the game is paused.** BUG, high.
- Where: `src/app.ts:2304` calls `services.observe()` every frame; `src/game/services.ts:568-569` calls `audioEngine.setMusic('human', combat)` every time; `src/audio/audio.ts:210-215` calls `rebuildMusic()` with no "same request" check; `audio.ts:275-306` stops 4 oscillators, creates 4 new ones and 2 gain nodes starting at gain 0.0001.
- How it triggers: every frame after the first tap. The gain ramps toward 0.045 with a 0.25 s time constant but is reset after about 16 ms, so it reaches roughly 6% of target, with a phase reset click each frame. When the frame loop stops (pause, tab hidden, match over) the last set of oscillators finally ramps up, so the drone is loudest when nothing is happening.
- Also a performance cost: about 240 oscillators and 120 gain nodes created per second on the audio thread.
- Fix: in `setMusic`, return early if faction is unchanged; if only `combat` changed call `applyMusicMix(combat)`. Rebuild only on faction change.

**3. TOP 10. No screen shake, no hit flash, no kill confirmation anywhere.** FEEL, high.
- Where: `src/render/camera.ts` (whole file, no shake or impulse); `renderer.ts:4101-4118` `updateFlashes` reads `this.flashes`, which nothing ever pushes to (dead code); units have no per-hit tint.
- Why a player notices: a heavy tank exploding next to the camera moves nothing on screen. Damage to a unit is shown only by a DOM bar snapping narrower.
- Fix: add `RtsCamera.addTrauma(amount)` decaying over about 0.4 s, applied as a small offset in `applyCamera`, fed from `unitDied` / `structureDied` / heavy impacts scaled by distance to the camera target. For hit flash see Fun idea 3.

**4. TOP 10. Short-lived glow sprites fade with frame rate and vanish entirely at 40 fps and below.** BUG, high on low-end phones.
- Where: `effects.ts:918-920` (`frameSprite`, life 0.025 s) and the particle loop at `effects.ts:1055-1086`: age is advanced by `dt` before the first draw, so alpha is `1 - dt/0.025`.
- How it triggers: at 60 fps the sprite draws once at 33% alpha; at 45 fps 11%; at 30 fps `t` clamps to 0.999, alpha is 0.001 and `QuadPool.push` rejects it (`fxPools.ts:216`). The comment "Drawn at least once" is defeated. At 120 Hz the sprites overlap and are about three times brighter than at 60.
- What disappears on a slow phone: shell and cannon tracer heads, missile exhaust glow, bomb glow, lightning/beam/shard heads, the warm glow under burning wrecks (`effects.ts:888`). Muzzle cores (0.1 s) are also dimmer the slower the device.
- Fix: compute `t` from the age before adding `dt` (draw, then age), or give frame sprites `fade` = hold.

**5. TOP 10. Health bars force a layout per unit per frame.** BUG (performance), high in big fights.
- Where: `renderer.ts:3762-3807` with `projectPoint` at `renderer.ts:2063-2073`.
- How it triggers: for each damaged unit the loop calls `getBoundingClientRect()` (read) and then writes `style.left/top/width/background` (write). The next unit's read forces a synchronous reflow. In a 192-unit battle most units are damaged, so up to about 190 forced layouts per frame, plus `left/top` positioning that cannot be composited. `syncWorkerLabels` (`renderer.ts:3813-3849`) repeats the pattern.
- Fix: read the canvas rect once per frame (or cache on resize), position with `transform: translate3d`, write `width`/`background` only when the ratio changes. Better: draw bars as one instanced quad batch in the scene.

**6. TOP 10. Projectiles are not interpolated and impacts land short of the target.** BUG/FEEL, medium-high.
- Where: `renderer.ts:3948-3952` uses `projectile.x/y/z` directly (units use `alpha`, projectiles do not; `syncProjectiles()` takes no alpha). Sim runs at 20 Hz (`sim/constants.ts`), shot speeds are 20 to 60 m/s.
- How it triggers: every shot. The tracer holds still for three frames then jumps 1 to 3 m. When the sim removes the shot on the tick it hits, the renderer bursts it at the last position it saw (`renderer.ts:3857-3859`), which is up to one tick of travel (1 to 3 m) short of the target, so explosions appear in front of the hull rather than on it.
- Fix: pass `alpha` and draw at `x + vx * alpha / SIM_TICK_HZ`; on removal, burst at last position plus one tick of velocity (clamped to `aim`).

**7. TOP 10. Recoil, lift, tilt, banking and markers are tied to frame count, not time.** BUG, medium.
- Where: `renderer.ts:2575` (`lift * 0.08`), `2592-2593` (pitch/roll `* 0.25`), `2608` (bank `* 0.1`), `2640` (`recoil *= 0.82`), `2858-2859` (Shard core), `4107`/`4112`/`4124` (`-= 1/60`), `1483` and `1512` (pulses from `this.frame`), `2648` and `2876` (random arcs per frame).
- Why a player notices: at 30 fps turret recoil and aircraft take-off run at half speed; at 120 Hz recoil is over in under 0.1 s and barely visible. `motionDt` is already available.
- Fix: replace `x += (want - x) * k` with `1 - Math.exp(-rate * this.motionDt)` and frame counters with a time accumulator.

**8. TOP 10. Order lines rebuild their geometry every frame for every selected unit.** BUG (performance), medium.
- Where: `renderer.ts:3718-3759`: a new `Vector3` per path point, a new `BufferGeometry`, and a dispose of the old one, each frame, per selected unit with a path. One draw call per line.
- How it triggers: box-select 50 units and give a move order: 50 GL buffer create/destroy pairs and several thousand short-lived objects per frame for as long as they travel.
- Fix: rebuild only when `unit.path` identity/length changes (update just the first vertex otherwise), or draw all paths into one preallocated `LineSegments` buffer.

**9. TOP 10. Classic edition draws full 14k to 28k triangle unit models at the default zoom, and the automatic quality step only reacts below 20 fps.** BUG (performance), medium-high on low-end phones.
- Where: `renderer.ts:60` `LOD_DISTANCE = 60` against `CAMERA_DEFAULT_DISTANCE = 40` (`sim/tuning.ts:28`), so every unit in view is full detail. Model files: Classic units are 11k to 28k triangles (carapace 28,132; bulwark 23,818); their `.lod` files are 2.5k to 5k. `quality.ts:98-106`: step down only when the 1 s average exceeds 50 ms.
- Why a player notices: 190 units near the camera is roughly 3 million triangles, doubled by the shadow pass (all batches have `frustumCulled = false`, `unitInstances.ts:368,402`, so off-screen units are also vertex-processed twice). A phone holding 22 to 35 fps never gets relief because it is not "slow" by the controller's rule. Fun edition models are 1k to 3k triangles and do not have this problem.
- Fix: LOD by projected size or lower `LOD_DISTANCE` to about 30; use the LOD geometry for the shadow pass always; make the slow threshold about 34 ms (target 30 fps).

**10. TOP 10. Quality level can flip up and down for ever, with a full shader recompile each time shadows toggle.** BUG, medium.
- Where: `quality.ts:206-216` (down after 1 s slow, up after 3 s fast, no memory of a failed step up); `renderer.ts:1663-1675` sets `needsUpdate` on every material in the scene when shadows change.
- How it triggers: a device that is fast without shadows and slow with them cycles levels 1 and 2 about every 4 to 5 s; each flip recompiles every program, a visible hitch.
- Fix: after a step up is followed by a step down within about 10 s, raise `fastHoldMs` for that level (back off exponentially) or pin the lower level for the match.

### Remaining issues

**11. Selection rings leak GPU buffers and jitter behind their unit.** BUG, medium.
- Where: `renderer.ts:3621-3657`. Deselect does `scene.remove(ring)` with no `geometry.dispose()` / `material.dispose()`; each ring owns a `RingGeometry` and a material. Position uses `unit.x/z` (20 Hz) while the hull is interpolated, so the ring steps under a gliding unit. One draw call per selected unit.
- Fix: one shared geometry and material, or one `InstancedMesh`; take position from `visual.root.position`.

**12. Health bars and worker labels ignore interpolation, aircraft height and pad decks.** BUG, medium.
- Where: `renderer.ts:3783-3787`, `3824`: `unit.x`, `heightAt(...) + 3.2`.
- How it triggers: bars tick along at 20 Hz beside a smooth unit; an aircraft at cruise height has its bar near the ground under it.
- Fix: project from `visual.root.position` plus a per-type height.

**13. Structure firing parts never animate.** BUG, medium.
- Where: `renderer.ts:2883-2887` calls `updatePartMotions` for structures without `time`, so `now` is 0 (`partMotion.ts:546`) while `fireUnit` stamped `shotAt` with the real clock (`renderer.ts:4024`).
- How it triggers: missile battery fires: `tf` is negative, the tube's missile never hides or reloads (`partMotion.ts:518-521`), recoil sleeves and snap parts on towers never move, and the parts stay `live` for ever.
- Fix: pass `time: performance.now() / 1000` (and `lite`) in that state object.

**14. Audio engine is not ready for combat even once wired.** BUG/FEEL, medium.
- `audio.ts:254-273`: `noise()` allocates and fills a fresh `AudioBuffer` in JS on every call.
- No voice cap or per-type rate limit: 100 guns firing would start 200 oscillators a second.
- No compressor/limiter on `masterGain`, so layered hits clip.
- No pitch or level variation on anything except `orderAck` (4 fixed notes); every cannon would be the same 260 Hz saw blip.
- No position: nothing is quieter off screen or panned.
- Fix: one cached 1 s noise buffer; a `DynamicsCompressorNode` before destination; max about 8 voices per event type with a 40 to 60 ms minimum gap; random detune of plus or minus 8%; gain by distance from the camera target and `StereoPannerNode` by screen x.

**15. The synth mix would be thin on a phone speaker.** FEEL, medium.
- Where: `audio.ts:162` (weapon bases 110 to 420 Hz), `170` (explosion sine at 45 to 450 Hz), `290-303` (music fundamentals 110/130 Hz and a bare fifth), `315-316` (music peak gain 0.045 times 0.45 times 0.8, about -36 dBFS).
- Why: small speakers roll off below roughly 300 Hz, so the explosion body and both calm music oscillators are mostly inaudible; what remains is short square/saw beeps. The "music" is two held notes with no rhythm or melody, and the combat layer is a held saw plus square.
- Fix: layer each hit as click (noise burst through a band-pass around 2 to 4 kHz) plus body (pitch-dropping triangle 300 to 80 Hz) plus tail (filtered noise). For music, a slow arpeggio or pulse pattern scheduled ahead on the audio clock, with a percussion layer for combat.

**16. Combat music flag would flutter.** BUG, medium (visible once issue 2 is fixed).
- Where: `services.ts:568` `combat = world.projectiles.length > 0`, crossfade constant 0.25 s (`tuning.ts:53`, marked placeholder).
- How it triggers: every gap between volleys flips to calm and back, anywhere on the map, including fights the player cannot see.
- Fix: hold combat for about 8 s after the last shot involving the player's units; crossfade over 1.5 to 2 s.

**17. Music faction is hard-coded to `human`.** BUG, low-medium. `services.ts:569` and `app.ts:2151`. The `alien` base pitch in `audio.ts:290` is unreachable. Fix: pass the player's faction.

**18. Audio never suspends or resumes with the app.** BUG, medium on Android.
- Where: `audio.ts:89-114` resumes once; nothing in `src/audio` listens for pause/visibility (`platform/lifecycle.ts` exists but the engine has no `suspend()`/`resume()`).
- How it triggers: background the app: the oscillators keep running (and, because of issue 2, at their loudest). After an OS audio interruption the context can stay suspended with no retry.
- Also: `app.ts:2186-2192` removes the unlock listeners after the first attempt even if `unlock()` returned without a context, and `unlock` sets `unlocked = true` even if `resume()` rejects.
- Fix: add `suspend()`/`resume()` and call them from the lifecycle pause/resume events; keep the unlock listeners until `context.state === 'running'`.

**19. Arcadian muzzle flares ignore the barrel tip.** BUG, low-medium.
- Where: `effects.ts:480-490`: the `at` argument (the real muzzle found by the renderer) is used only in the Terran branch (`effects.ts:495-498`). The alien flare is spawned at the sim shot position one tick after launch, so it floats 1 to 3 m ahead of the hull centre depending on shot speed, while the orb itself starts at the muzzle.
- Fix: use `at` when present in the alien branch too.

**20. Fun edition: purple Xylos fire and burn exactly like Terrans.** FEEL, medium.
- Where: `effects.ts:512` `terranBlast` (cyan halo, orange sparks, grey smoke), tracers at `effects.ts:321-323`; only `unitDeath` receives the `xylos` flag (`renderer.ts:4076`). `structureDeath` has no Xylos variant, wrecks are charred the same way, landing flames are Terran cyan (`renderer.ts:3173`).
- Why: the edition changes the models and ground but the weapons read as the old faction.
- Fix: pass an edition/faction palette into `muzzle`, `drawProjectile`, `impact` and `structureDeath` (violet halo and vein-coloured sparks are already defined as `VIOLET`, `VEIN_HOT`).

**21. Fun edition structures cost several times more draw calls than Classic.** BUG (performance), medium.
- Where: structures are not instanced or merged (`renderer.ts:2729-2747`, one cloned material set per building). Model files: Fun missile battery has 15 meshes (Classic 3), Fun metal station 10, Fun air base 9, Fun turret 8. With shadows each mesh draws twice, so ten Fun batteries are about 300 draw calls against about 60 in Classic.
- Fix: merge each structure template's static meshes by material at load (keep only animated pivots separate), or run structures through `UnitInstances`.

**22. Match views never release their WebGL context.** BUG, medium (shows after several matches).
- Where: `app.ts:2162-2169` calls `view.dispose()` only; the title backdrop at `app.ts:2077-2078` also calls `releaseContext()`. `RenderView.dispose()` (`renderer.ts:1568-1604`) leaves terrain, skirt, far plane, border, water, structure and unit visuals, beam pool, selection rings, order lines, fog texture, environment map, cargo textures, canister meshes, ruins, rubble and every loaded model's geometry and textures undisposed; `loader.release` only names the fallback tank and no `dispose` callback is configured.
- Why: GPU memory from each match waits on garbage collection of the context; phones cap live contexts and memory.
- Fix: call `releaseContext()` in the match dispose path as the title path does, or dispose the scene graph.

**23. `unitInstances.add` walks each unit's node tree and allocates every frame.** BUG (performance), medium.
- Where: `unitInstances.ts:204-212` and `232`: `instancedParts(root)` traverses and builds an array per unit per frame (192 units, plus wrecks), then a closure per merged group.
- Fix: cache the part list on the unit visual (`visual.instParts`) and pass it in.

**24. Per-frame garbage in the hot loops.** BUG (performance), medium in sum.
- `renderer.ts:2536`, `3852`, `3622`, `3664`, `3709`, `3763`, `3815`: new `Set`/array each frame.
- `renderer.ts:2087-2099`: a spread copy of every unit snapshot each tick (swap the two maps instead).
- `renderer.ts:3926`, `3954`, `3959`, `3977`: three to four `Vector3` per projectile per frame.
- `renderer.ts:2657`: a template string per LOD unit per frame.
- `renderer.ts:3424`, `3496-3502`, `3511`: `Vector3` per worker, closures and `filter` per pile per frame.
- `effects.ts:328-341`, `383`: a new ribbon object for every tracer segment every frame (particles are pooled, ribbons are not); `effects.ts:1048` and `fxPools.ts:238`, `327`: small arrays per frame.
- `landscape.ts:553-555`: joins every structure id into a string each frame.
- `partMotion.ts:563` and `572-576`: `getWorldScale` (matrix decompose) and a traverse closure per tread per unit per frame; `partMotion.ts:512` spread into `Math.max`.
- `renderer.ts:2675-2681`: each repair unit scans all units every frame.
- Fix: scratch vectors, a ribbon free list, cached keys, and compute repair "working" once per tick.

**25. Mining judder is written after the unit was already drawn.** BUG, low.
- Where: `renderer.ts:3443-3445` changes `visual.root.position.y` in `syncWorkerCargo`, after `syncUnits` copied the matrices into the instance batch (`renderer.ts:2653-2659`); the position is overwritten next frame. Only the ore heap shakes; the body never does.
- Fix: apply the judder inside `syncUnits` before `updateMatrixWorld`.

**26. Units leaving vision can spawn a false death explosion and wreck.** BUG, low.
- Where: `renderer.ts:2537-2543` treats any unit missing from the fog-filtered view as gone, and `unitDied` (`renderer.ts:4065-4082`) accepts any fresh wreck within 4 m. A unit stepping into fog beside a comrade that just died gets its own explosion and wreck. Visuals are also destroyed and re-cloned (materials, part lists) each time a unit crosses the fog edge.
- Fix: decide "died" from the unfiltered world (or a sim death event); hide rather than destroy on leaving vision.

**27. Loading a save into a live view replays effects.** BUG, low.
- Where: `renderer.ts:2079-2086` clears wrecks and canisters only. Every old projectile visual bursts as an impact (`renderer.ts:3853-3867`), old burners, scorch and smoke stay, and structures with unseen ids play the deploy dust and unfold (`renderer.ts:2790-2809`). New projectile visuals created mid-flight also get a muzzle blast in mid-air (`renderer.ts:3916`).
- Fix: on `tick < lastTick` clear projectile visuals without impact, call an `effects.reset()`, and reset `frame`/`structureSeen`.

**28. One unknown unit model id silently drops every model.** BUG, low (latent; all 35 current ids resolve).
- Where: `loader.ts:57` `registry.get(id)` throws synchronously; `renderer.ts:2184` maps unit ids without a `registry.has` check (structures are checked at `2176`), so the throw escapes `Promise.allSettled`, rejects `loadTemplate`, and `renderer.ts:905` swallows it. Result: all units stay fallback tanks, all structures plain boxes, no error shown.
- Fix: make `load` return a rejected promise for unknown ids, and log the swallowed error.

**29. The Shard dies in Arcadian gold.** FEEL, low. `renderer.ts:2699` sets `structureAlien` from `type.faction === 'alien'`, and the Shard structures are `faction: alien` in the data, so `structureDeath` uses gold lightning for the "neutral violet crystal". The deploy effect uses a different test (`typeId.includes('.alien.')`, `renderer.ts:2807`). Fix: one helper returning a palette (terran, xylos, arcadian, shard).

**30. Drop beam and landing are placeholder next to the rest.** FEEL, medium.
- Where: `renderer.ts:3582-3619`: an untextured blue cylinder with flat opacity. `renderer.ts:3233-3262`: a delivery descends on a cone flame and simply stops; no touchdown dust, ring, thump or shake. Cargo lift-off (`3300-3317`) has no trail.
- Fix: on `t >= 1` call an `effects.touchdown()` (dust ring plus the `canisterLand` look scaled up); draw the beam through the ribbon pool with a flicker.

**31. Nothing rewards income or depletion.** FEEL, medium. Ore reaching the pad just rises and vanishes; a deposit running dry is removed in one frame and props pop in around it (`landscape.ts:675-677`, `553-559`). Fix: a short sparkle burst and "+N" at lift-off; shrink-and-crumble over a second with a dust puff when a site empties.

**32. Projectile and muzzle effects from enemies hidden by fog are drawn.** BUG/design, low. `viewWorld` filters units and structures but not `projectiles`; `renderer.ts:3916` draws the muzzle blast at the hidden shooter. This reveals positions. Either accept it as "you see incoming fire" and drop only the muzzle blast, or filter.

**33. Fog texture snaps cell by cell.** FEEL, low-medium. `renderer.ts:1430-1451` overwrites the texture each time vision changes; revealed ground pops in blocks at tick rate. Fix: keep a second buffer and ease toward it over about 0.3 s.

**34. Shadows crawl when the camera pans.** FEEL, low. `renderer.ts:2039-2051` moves the shadow camera continuously with the target; with a 1024 map over 60 m the texels are 6 cm and shimmer. Fix: snap the light target to shadow-texel steps.

**35. Effect pools drop the newest effect when full.** BUG, low. `fxPools.ts:215-217` ignores pushes past capacity and particles are pushed in spawn order, so in a long artillery duel (scorch decals last 8 to 20 s, capacity 160, `effects.ts:202`) new craters and shock rings stop appearing while old ones remain. Fix: recycle the oldest decal.

**36. Burner cap can strip fire from fresh wrecks.** FEEL, low. `effects.ts:162`, `868-873`: 28 burners while up to 48 wrecks plus ruins exist; the oldest burner is cut regardless of age, so in a big fight early wrecks stop burning in seconds. Acceptable, but prefer dropping burners that are already in the smoke phase.

**37. Idle Arcadian crackle favours the first units in the list.** FEEL, low. `renderer.ts:2548`, `2648-2651`: budget of 3 per frame is spent in iteration order, so late-built units rarely arc; also frame-rate dependent.

**38. Ore colour is inconsistent.** FEEL, low. Loose ore heap is dark rock with orange (`renderer.ts:174-176`), the ore cargo texture is orange (`renderer.ts:230`), sealed ore canisters glow pink (`canisters.ts:12`), and the fallback ore site is pink (`landscape.ts:726`). Pick one ore colour.

**39. Edition choice is sticky and has no in-app route.** BUG, low. `assets/edition.ts:15-30` stores the edition from the URL and reads it back for ever; the Android build has no URL, so Fun cannot be chosen there and a web player who once opened `?edition=fun` cannot return without typing `?edition=classic`. `applyEdition` also keeps the Classic entry's `credit` for the swapped Fun file (`edition.ts:44`). Fix: a settings toggle; copy the Fun credit.

**40. Renderer always asks for MSAA at up to 2x pixel ratio.** BUG (performance), low. `renderer.ts:716-719`, `853`. On a phone, antialiasing on top of 2x DPR is costly and the quality ladder drops shadows before resolution. Consider `antialias: false` when DPR is 2 or more.

**41. Dead and unreachable code.** Low. `Flash`/`flashes`/`updateFlashes` (`renderer.ts:306-309`, `749`, `4101-4118`); `placementGhostType` (`renderer.ts:4136`); the whole `spore` weapon path (`effects.ts:40`, `268-272`, `647-650`, `1008-1015`; no unit uses it); `fallbackModel` (`threeDecoders.ts:31`); `audio` decoder path (manifest has 0 audio assets).

**42. Health bar and label coordinates assume the canvas sits at the viewport origin.** BUG, low (latent). `projectPoint` returns viewport coordinates (`renderer.ts:2068-2072`) that are then used as `left/top` inside an overlay positioned relative to the canvas parent (`renderer.ts:880-882`). Correct only while the canvas is full-screen.

**43. Real-time animations run on during pause.** FEEL, low. Unfold (`renderer.ts:2449`, `2823`) and ruin collapse use `performance.now()`; pausing mid-unfold resumes at the finished pose.

## 3. Coverage

| File | Reviewed | Issues | Notes |
|---|---|---|---|
| `src/render/renderer.ts` (4214 lines) | Yes, all | 24 | #3, 5, 6, 7, 8, 9, 11, 12, 13, 19 (caller), 21, 22, 24, 25, 26, 27, 28, 29, 30, 32, 33, 34, 40, 41, 42, 43 |
| `src/render/effects.ts` | Yes, all | 7 | #4, 19, 20, 24, 35, 36, 41. Pooling design is sound. |
| `src/render/fxPools.ts` | Yes, all | 2 | #4 (reject threshold), #35. Shaders look correct. |
| `src/render/unitInstances.ts` | Yes, all | 2 | #9 (no culling), #23. Growth and release paths look correct. |
| `src/render/partMotion.ts` | Yes, all | 2 | #13 (root cause is the caller), #24. |
| `src/render/quality.ts` | Yes, all | 2 | #9, #10. |
| `src/render/camera.ts` | Yes, all | 1 | #3 (no shake). Otherwise clean, high confidence. |
| `src/render/landscape.ts` | Yes, all | 3 | #24, #31, #38. |
| `src/render/wrecks.ts` | Yes, all | 0 own | Clean, medium-high confidence; affected by #26, #36. |
| `src/render/canisters.ts` | Yes, all | 1 | #38. No dispose (part of #22). |
| `src/render/shellArc.ts` | Yes, all | 0 | Clean, high confidence. Allocates one small object per shell per frame. |
| `src/render/unfold.ts` | Yes, all | 0 | Clean, medium confidence (not checked against real model extras). |
| `src/render/groundDetail.ts` | Yes, all | 0 | Clean, medium confidence. |
| `src/render/outerLand.ts` | Yes, all | 0 | Clean, medium confidence. Build-time only. |
| `src/render/groundPalette.ts` | Yes, all | 0 | Clean, high confidence. |
| `src/audio/audio.ts` | Yes, all | 7 | #1, 2, 14, 15, 16, 17, 18 |
| `src/assets/edition.ts` | Yes, all | 1 | #39 |
| `src/assets/loader.ts` | Yes, all | 1 | #28 |
| `src/assets/registry.ts` | Yes, all | 0 | Clean, high confidence. |
| `src/assets/threeDecoders.ts` | Yes, all | 1 | #41 |
| `src/assets/manifestSchema.ts` | Yes, all | 0 | Clean, high confidence. Validates ids, paths, licences and LOD links. |
| `public/assets` model files | Headers only | n/a | Read to count meshes, materials and triangles for #9 and #21. All manifest byte sizes match the files; all 35 unit model ids resolve. |

Draw calls with 192 units (estimate, not measured): unit models have at most 2 materials, so each batch (type, own/enemy, full/LOD) is 1 to 2 draws. A mixed army is roughly 30 to 80 unit draws, doubled with shadows. Effects add 8, canisters 2, props up to 24. The real draw-call risks are structures (#21), selection rings and order lines (one each per selected unit, #8, #11), and deposits (2 per site, doubled). The triangle count (#9) is a bigger risk than the call count.

Per-shot checklist:

| Weapon | Recoil | Muzzle flash | Impact | Sound |
|---|---|---|---|---|
| Terran cannon / autocannon / heavy / shell | Yes | Yes (rich) | Yes | No |
| Terran missile | Yes (tube empties) | Small bloom | Yes | No |
| Terran fighter laser | No (airborne) | One small sprite | Small | No |
| Terran bomber | No | None (by design) | Big | No |
| Arcadian ground guns | Yes | Yes, misplaced (#19) | Yes | No |
| Arcadian lightning / ground beam | No (airborne) | Yes | Yes | No |
| Tower guns | Yes (`measureGun`) | Yes | Yes | No |
| Missile battery | Tube animation broken (#13) | Small bloom | Yes | No |
| Shard | Core flare | None | Prism burst | No |

Kills: explosion, secondary blast, debris, wreck, fire and smoke are all present and good. No shake, no sound, no haptic. Builds: dust ring and unfold are good; no sound, no landing thump. Wins: nothing in this scope responds to a win or loss (no sting, no music change, no camera move).

## 4. FUN IDEAS

1. **Wire combat sound from the renderer, with a limiter.** `RenderView` gets an `onSound(event, x, z)` callback fired from `syncProjectiles`, `unitDied`, `structureDied`, deploy and pad traffic; `AudioEngine.play` gains per-type throttling, random detune and distance gain. `renderer.ts:3851-3920`, `4065-4099`; `audio.ts:139-208`. Size M. Biggest single gain.
2. **Fix the music rebuild and give it a pulse.** Early return in `setMusic`, then replace the held notes with a scheduled 8-step pattern and a combat percussion layer held 8 s after the last shot. `audio.ts:210-317`, `services.ts:568`. Size S for the fix, M for the pattern.
3. **Hit flash through the part texture.** The fourth texel of each part row has three unused channels (`unitInstances.ts:278`). Write a 0..1 flash value there when a unit's hp drops, and add it to emissive in `partMaterial`. No extra draw calls. Size M.
4. **Camera trauma shake.** `RtsCamera.addTrauma()` plus a decaying offset in `applyCamera`; call from deaths, structure collapses and heavy impacts within about 40 m of the target, scaled by size. Respect a reduced-motion setting. `camera.ts`, `renderer.ts:992-1000`. Size S.
5. **Layered kill: sound plus haptic plus a brief slow frame.** On a player kill of a heavy unit or structure, play explosion (click, body, tail), a medium haptic, and hold the sim for 40 to 60 ms using the existing `freezeSimUntil` hook. `renderer.ts:4065`, `services.ts:418`. Size S.
6. **Health bar with a damage ghost.** A second lighter strip that lags the fill for 0.4 s, and a 1.15x pop on hit; do it while moving bars to transforms (#5). `renderer.ts:3762`, `styles.css:231`. Size S.
7. **Touchdown and lift-off juice.** Dust ring, small shake and a thump when a delivery lands; a rising spark trail and a short chime with a "+ore" tick when cargo lifts. `renderer.ts:3250-3261`, `3300-3317`, `effects.ts` (new `touchdown`). Size S.
8. **Xylos weapon palette for the Fun edition.** Violet halo, vein-pink sparks, pale smoke for muzzle, tracer, impact and structure death. `effects.ts:459`, `512`, `619`, `774`. Size M.
9. **Selection pop and order ping.** Scale a new selection ring from 1.3 to 1 over 120 ms; vary `selection` pitch by unit class (light high, heavy low); make the move marker a quick double ring. `renderer.ts:3634-3650`, `1225`, `audio.ts:149`. Size S.
10. **Win and loss moments.** New `victory`/`defeat` sound events (a rising or falling four-note figure), music swell, and a slow camera pull-back over the surviving base while remaining enemy wrecks burn. `audio.ts:3-15`, `renderer.ts` (new `playOutro`). Size M.
