# Opening video brief: 60-second space-to-ground battle (Blender)

You are being asked to produce a 60-second opening cinematic for a mobile real-time strategy game, rendered with Blender driven by Python (`bpy`) scripts. Another team is rendering the same timeline. Yours will be compared against theirs, and the better video wins.

**You have full creative and technical freedom.** The timeline below is the approved story and timing, but you may change anything in how it is built: the Blender commands, render engine, scene structure, materials, lighting, camera work, effects, simulation methods, compositing, shot splits, even the order or length of beats if you can show it plays better. If you change the story or timing, say what you changed and why. The only fixed points are in section 1.

## 1. Fixed points (do not change)

- 60 seconds total. No words anywhere: no title, captions, logos or voices. The final second is empty dark sky where a logo can be added later.
- Two sides. **Terrans** (human): dark angular hulls with glowing neon blue lines along panel seams, orange running lights, blue weapons fire. **Arcadians** (alien): gold hulls with etched curved shapes, gold lightning, gold weapons fire. A third force, **the Shard**, is violet crystal and attacks both.
- Colour tells the sides apart: Terran fire is blue, Arcadian fire is gold, violet belongs only to the Shard.
- Original designs only. Do not imitate ships, shots or scenes from any existing film or game.
- Played on a phone held sideways: wide 20:9 frame. It must read clearly on a small screen.
- This is intended as final production quality, not a prototype.

## 2. What to deliver

1. The Blender Python scripts that build every scene and render every shot, runnable headless.
2. A rough 60-second cut first (low samples, simple effects) to check pacing, then the final render.
3. A final H.264 .mp4, 24 frames per second, 20:9 (for example 1920x864 or 1280x576), with sound if you can produce it.
4. A short note listing what you changed from this brief and why.

## 3. Technical baseline (change freely)

This is how the other team is doing it. Treat it as a starting point, not a requirement.

- Blender run headless through the `bpy` Python module. Cycles on CPU, about 20 samples plus denoise, roughly 20 seconds per frame at 1280x576. EEVEE was not available headless in their environment. If you have a GPU or EEVEE, use them.
- Post step adds bloom and encodes H.264 at about CRF 28. Target file size about 10 MB with sound.
- **One shared, saved battle scene per location.** One scene holds the whole space fight (0:00 to 0:39, reused at its end state for 0:55 to 1:00). A second holds the ground fight (0:39 to 0:55). Every ship has one position and one path on a single clock, and damage happens once on that clock. A shot is only a camera plus a frame range inside the scene, so background ships can never drift between shots.
- **Deterministic effects.** Lightning, debris, explosions and tentacle motion use fixed random seeds or are baked to disk, so any frame renders identically on any day and shots can be rendered in any order.
- Each change of camera angle is its own render, stitched afterwards. Sound is laid over the whole minute at the end.
- Four independent render blocks: the space fight, the drop, the land battle with the Shard, and the return to space.
- Big ships and the camera near them move slowly so they feel heavy. Fast camera moves are only for fighters, missiles and impacts. Keep motion blur light.

## 4. The cast

You will not receive the other team's models. Build your own to these descriptions, or better ones in the same spirit. If reference images are supplied alongside this file, use them for style only.

**Arcadian (gold)**
- **Crescent mothership.** The largest ship in the video. A huge gold crescent with two horns, rows of blade-like spines, and a glowing gold core floating between the horns. Lightning arcs from the horns into the core.
- **Hooked shell ship.** A very large gold ship shaped like a long ridged shell that ends in a great hook. It fires a sustained beam from the hook's tip.
- **Lens ship.** A very large gold ship built around a big round lens.
- **Squid ship.** Mid-sized. A scaled gold body with spiked dorsal fins and two tail fins, and ten long segmented tentacles that float free of the body. Each tentacle has glowing joints and ends in a three-pronged claw. Gold lightning jumps between the claws.
- **Corvette.** Small gold escort.
- **Stingray fighter.** A small flat gold fighter shaped like a ray. Flies in flocks.
- **Shields.** A dome of gold honeycomb cells around each large ship. Cells flare white when hit, crack, and shatter like glass.

**Terran (dark with blue lines)**
- **Dreadnought.** The Terran flagship and their largest ship, though much smaller than the Crescent. Terrans bring more, smaller ships.
- **Three-cannon battleship.** A long slab-sided hull with three very large fixed cannons along one side. The whole ship has to roll or spin to aim them.
- **Triple-hull frigate.** Three parallel hulls joined together, with launch bays.
- **Forked corvette.** Small escort with a split, two-pronged bow.
- **Missile ship.** Big and slow, with two front tubes that fire a constant stream of missiles.
- **Twin-X fighter.** No cockpit. A violet plasma core with eight separate wings floating around it, joined to the core by violet arcs. The wings spin as one. Long thin gun barrels with blue glowing tips.
- **Shields.** Made of triangles in see-through blue. Each triangle is lighter in the middle and darker toward its edges. A triangle that is hit goes dark blue, then recovers. They shatter into blue splinters.
- **Jump gate.** A flat ring of blue triangles that unfolds out of nothing, with a calm mirror surface inside. It must look nothing like the Arcadian rift.

**Ground**
- **Lancer.** Terran tank: dark, angular, armoured, twin long barrels, cyan glow, orange accent lights, tracked.
- **Stinger.** Arcadian hover tank: a curved etched gold hull that floats, crescent fins, a glowing gold core and barrel.
- **Condor** (Terran aircraft) and **Dragonfly** (Arcadian aircraft with long translucent wings).
- **Drop ship** (Terran, lands on a pad), **seed pod** (Arcadian, hits the ground and opens like petals into a nest), **landing pad** (a Terran base structure that is already built).
- **Crystal fields.** A valley of glowing pink-white crystals.
- **The Shard.** A towering violet crystal that rises out of the ground, far taller than anything on the field.

**Places**
- **Vesper.** The planet, seen from orbit at sunrise, with a few colony lights on the night side.
- **The rift.** A round, churning swirl of violet and gold with lightning round its rim. The Arcadians arrive and leave through it.

## 5. The minute at a glance

| Shot | Time | Length | What happens |
| --- | --- | --- | --- |
| 1 | 0:00 to 0:03 | 3 s | Dawn over Vesper |
| 2 | 0:03 to 0:06 | 3 s | The rift tears open |
| 3 | 0:06 to 0:10 | 4 s | The Arcadian fleet arrives |
| 4 | 0:10 to 0:13 | 3 s | The Terran line, shields up, fighters launch |
| 5A | 0:13 to 0:17 | 4 s | An Arcadian laser punches through the Terran flagship |
| 5B | 0:17 to 0:23 | 6 s | The battleship spins and answers with a ten-shot barrage |
| 6 | 0:23 to 0:26 | 3 s | Dogfight and missile stream |
| 7 | 0:26 to 0:35 | 9 s | The squid hunt |
| 8 | 0:35 to 0:39 | 4 s | The drop |
| 9 | 0:39 to 0:47 | 8 s | The ground war |
| 10 | 0:47 to 0:55 | 8 s | The Shard |
| 11 | 0:55 to 1:00 | 5 s | Orbit: the Shard's beams destroy most ships on both sides, the rest escape through two portals, empty sky |

The idea that drives the escalation: both sides think they are the strongest thing in this fight, and the Shard shows they are both wrong. Make the beam look unstoppable, the squid frightening and the armies world-conquering, so that the Shard makes all of it look small.

## 6. Second by second

Each row covers the second that starts at the time shown.

### Shot 1: Dawn over Vesper (0:00 to 0:03)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:00 | Still, high orbit, looking at the planet's night side | Black screen. Stars fade in | Star field only | Silence, then a low drone starts |
| 0:01 | Very slow drift to the right | A thin line of sunrise creeps along Vesper's curve. A few colony lights show on the dark side | Blue-white rim of atmosphere, small warm city lights | Drone, one soft high note |
| 0:02 | Drift continues, tilts up toward open space | The sun's edge clears the horizon. The stars above the planet ripple | Sun flare, a faint wobble in the stars | Drone bends downward, a faint crackle |

### Shot 2: The rift tears open (0:03 to 0:06)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:03 | Cut. Medium view of empty space, the planet low in frame | A hairline crack of violet light splits the stars | Thin violet line, stars stretch toward it | A sharp crack, like ice breaking |
| 0:04 | Slow push in | The crack rips wide into a swirl of violet and gold. Lightning lashes outward | Swirling rift, gold lightning round its rim, violet light on the planet's clouds | Tearing roar and thunder |
| 0:05 | Holds, a slight shake | Two gold horn tips push out of the rift | Rift light streams off the horns, gold arcs jump between the tips | Deep horn-like groan rising |

### Shot 3: The Arcadian fleet arrives (0:06 to 0:10)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:06 | Cut to a low angle under the rift, looking up | The Crescent mothership slides out overhead, filling the frame | Lightning arcs from both horns into the gold core between them | The music hits here: one huge drum beat and a brass chord |
| 0:07 | Tilts slowly to follow the Crescent | The Crescent's full length passes. Its gold core pulses | Core glow lights the hull from inside | Music, deep engine rumble |
| 0:08 | Pulls back slowly to a wide view | The hooked shell ship and the lens ship come through behind it. Corvettes follow and a flock of Stingray fighters pours out around them | Honeycomb shields flicker on around the big ships, dozens of small gold engine trails | Music, rising shield hums, a rush like a flock of birds |
| 0:09 | Wide, holds | The fleet turns toward the planet. Far ahead of it, a line of small blue lights is waiting | Gold ships in front, the blue Terran line tiny in the distance | Music holds a tense note |

### Shot 4: The Terran line (0:10 to 0:13)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:10 | Cut to the reverse angle, from behind the Terran fleet | The Terran fleet holds formation above Vesper: the dreadnought flagship in the middle, the three-cannon battleship beside it, the triple-hull frigate, forked corvettes and the missile ship. Their shields come up | Dark hulls with blue seam lines. Blue triangle shields flicker on around the big ships, one triangle at a time | Music switches to a steady marching pulse, an alarm tone, a soft chime as each shield closes |
| 0:11 | Slides slowly along the frigate's side to a launch bay | The bays open. Twin-X fighters drop out, their eight floating wings spin up and the plasma cores light | Blue light from the bays, violet cores igniting | Bay doors, a rising whine as each core lights |
| 0:12 | Swings round to follow the fighters forward | The squadron streaks away. Both fleets are in one frame, closing on each other | Spinning blue and violet trails heading for the gold | Fighters roar past, music climbs |

### Shot 5A: The flagship is hit (0:13 to 0:17)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:13 | Cut. Wide, the shell ship on the right, the Terran dreadnought on the left | The shell ship swings its hook toward the dreadnought. Gold light gathers at the hook's tip | A gold glow growing brighter, lightning crawling along the hook | Music drops to a low pulse. A rising gold hum |
| 0:14 | Stays wide for half a second, then cuts to beside the dreadnought | The shell ship fires one sustained gold beam. It strikes the dreadnought's blue triangle shield and the shield holds | Thick gold beam with a white centre. The triangles it hits go dark blue, and dark ripples spread out triangle by triangle | A heavy crack, a steady roaring beam, a strained shield whine |
| 0:15 | Slowly circles toward the dreadnought's far side | The shield breaks. The beam burns into the hull. Half a second later it bursts out the far side | Dark triangles shatter into blue splinters. Hull glows white-hot. A cone of molten metal sprays out the far side | Shatter, a metal scream, a boom on the exit |
| 0:16 | Holds on the far side, drifting back slowly | The beam cuts off. A glowing hole runs right through the flagship. Its blue lines go out section by section and it starts to roll over, burning | Molten edges, the rest of the shield flickering out, a chain of blasts along the hull | The beam sound stops dead. Blasts, a long falling groan |

### Shot 5B: The barrage (0:17 to 0:23)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:17 | Cut. Close on the three-cannon battleship | The battleship spins fast, one and a half turns in a second, and stops hard with all three cannons pointing at the shell ship. Twin-X fighters shoot past the camera as it turns | Thruster bursts all along the hull, blue seam lines flaring, fighter trails crossing | Thrusters hammering, fighters ripping past, a hard clunk as it locks |
| 0:18 | Close on the cannon mouths | A half-second charge: a blue ribbon of light snaps round each barrel in turn. Then the guns fire in rotation, one, two, three. The first two shots are away | Blue ribbons, then giant glowing blue energy balls with long comet tails. Each cannon kicks back as it fires | A quick rising whine, then deep booms four to the second |
| 0:19 | Cut wide, following the comets across space | Four more comets leave while the first four hit the shell ship's shield. Each hit lands harder | A line of blue comets in flight. Gold honeycomb flaring white, cracks spreading further with each hit | Booms from the guns, huge bell-like strikes on the shield |
| 0:20 | Cut to beside the shell ship | The fifth hit shatters the shield. The sixth and seventh hit bare hull and break pieces off, including the tip of the hook. The eighth punches inside | Gold cells scattering like glass. Blue fire on each hit, big hull pieces spinning away | Glass-like shatter, then crunching hull hits |
| 0:21 | Drifts back slowly to show the whole ship | The ninth and tenth hits rip the ship into three. Blue fire bursts out through every gap | Blue-white blast from inside, thousands of gold fragments, three tumbling hull sections | Two last hits, then one enormous blast |
| 0:22 | Wide. Both wrecks drift, the dreadnought near, the shell ship far. The Crescent sits beyond, untouched | The battleship's cannons glow and vent. The Crescent turns toward it and lightning gathers between its horns | Blue heat haze from the cannons, gold lightning building on the Crescent | Hissing vents, distant thunder, the music slams back in |

### Shot 6: Dogfight and missiles (0:23 to 0:26)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:23 | Cut. Riding just behind one Twin-X fighter | The fighter dives through the shell ship's wreckage into a swarm of Stingrays | Blue bolts going out, gold bolts coming in, gold debris tumbling past | Fast drums, rapid laser fire |
| 0:24 | Rolls with the fighter, then lets it go and settles on the missile ship | The Twin-X shoots a Stingray apart. Behind it the big, slow missile ship comes into view, both front tubes firing | Gold fireball, then blue-white missile trails | Explosion, then a heavy thump for each launch |
| 0:25 | Follows the missile stream across the frame | The missiles curve into a Stingray flock and an Arcadian corvette. A line of blasts runs across the screen | A string of explosions, shield flickers on the corvette | Rolling chain of blasts, music cuts to near quiet |

### Shot 7: The squid (0:26 to 0:35)

The camera sits close behind the squid like a chase view and swings out to the side only for the catch. The triple-hull frigate is small in the background from the first second.

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:26 | Cut. Close behind and a little above the squid's tail fins | The squid drifts in a quiet patch of space, tentacles trailing, claws opening and closing. A dead Stingray tumbles past and looks tiny beside it. The frigate is a small shape far off | Soft gold glow from each tentacle joint, far-off battle flashes | Near silence, slow clicking, a low throb |
| 0:27 | Holds | Three Twin-X fighters cross right in front of it, left to right. One tentacle tip flicks toward them | Blue and violet streaks crossing close | Three fast flybys. The clicking stops |
| 0:28 | Whips round with the squid | The squid snaps round, sweeps its tentacles into a tight bundle and lunges | Core flashes bright gold, an engine burst from the tail | A rising shriek and an engine surge |
| 0:29 | Rides behind the squid, fighters ahead in frame | The chase. The fighters weave. The squid gains, and its tentacles fan out forward like an opening hand | Gold lightning between the claws. Blue bolts fired backward glance off its scales | Chase drums, crackling electricity |
| 0:30 | Still behind, very close | One claw clamps the rear fighter and stops it dead. The fighter is wrenched sideways, its engines still burning and getting nowhere | Sparks, the violet core flickering, engine flame bending | A huge metal clang, an engine straining |
| 0:31 | Swings out to the side | The second fighter sees it and runs flat out. Two tentacles uncoil after it without hurry and take it anyway. The third escapes. Far behind, the frigate turns toward us and its blue lines brighten | Gold arcs down the tentacles. Small blue glow growing on the distant frigate | Engine scream cut short by a second clang |
| 0:32 | Close side view against plain dark space | It pulls the first fighter apart. Four tentacles draw the wings off in four directions in one clean outline | One violet burst as the core goes, wings spinning away | Ripping metal, one sharp burst |
| 0:33 | Holds | It rips the second fighter in two. Then blue light falls across its scales and it turns to look | A second violet burst. Blue ribbons coiling round the frigate behind, blue glow on the squid | A second rip, slow clicking, a rising blue hum |
| 0:34 | Pulls back wide, then tilts down toward the planet | The frigate's sustained blue beam hits the squid in the middle. It cracks and bursts. The frigate flies through the cloud and the loose tentacles drift apart | Blue beam, gold-white core blast, tentacle segments scattering like beads | Beam roar, a big blast, engines passing overhead |

### Shot 8: The drop (0:35 to 0:39)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:35 | Carries on the tilt down until Vesper fills the frame, then falls in behind one drop ship | Terran drop ships and Arcadian seed pods fall toward the planet side by side. One drop ship noses down with a seed pod level with it | Blue engine dots and gold pod glows against the clouds | Music drops to a fast low pulse, engines rushing past, a thin wind |
| 0:36 | Stays behind the ship, shaking | Both hit the air. Fire wraps around them | Orange fire round the drop ship, gold-white fire round the pod, long burning trails | Roaring air, rattling metal |
| 0:37 | Dives with them into the cloud tops | They punch into the clouds. The screen goes fully white and holds for a moment. This is a deliberate jump in time | Cloud rushing past, then pure white | The roar goes muffled, then almost nothing |
| 0:38 | Out of the white, now low, the ground rushing up | The crystal valley is right below. A faint violet pulse runs under the crystals and is gone. The drop ship fires its landing thrusters | Blue thruster flare, pink-white crystals, one quick violet ripple | Thrusters roar back in at full volume |

### Shot 9: The ground war (0:39 to 0:47)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:39 | Cut to ground level at a Terran forward base, low | The drop ship slams down on a landing pad that is already built. A wall of dust rolls over the camera | Shockwave ring, dust filling the frame, pad lights glowing through it | A heavy landing boom |
| 0:40 | Holds as the dust thins | Lancers roll out of the dust off the pad, twin barrels up. More drop ships are landing on pads behind them | Cyan glow through the dust, crystal crunching under the treads | Treads grinding, engines, more landing booms behind |
| 0:41 | Cut across the valley, low | Seed pods stand in their craters. They split open like petals into nests and Stingers hover out | Gold light pouring out, dust still settling | A deep chime, humming hover engines |
| 0:42 | Cut to a high, wide, slow view down the whole valley | A few hundred units on each side roll toward each other across the crystal fields. A second violet pulse passes under the ground and nobody notices | Two long lines of cyan and gold lights, long shadows, one violet ripple | War drums begin |
| 0:43 | Stays wide, drifting forward | Both lines open fire. Condors and Dragonflies cross overhead | Streams of cyan and gold shots crossing the valley, aircraft shadows | Massed cannon fire, aircraft passing over |
| 0:44 | Cut low, right beside one Lancer, moving with it | The Lancer charges through explosions. Dirt and crystal shards rain on it | Blasts on both sides, crystals shattering, shots flashing past | Close engine roar, blasts, drums faster |
| 0:45 | Stays with the same Lancer | The lines meet. A gold shot hits the Lancer next to it and flips it end over end. Our Lancer fires and kills a Stinger at close range | A tank tumbling past the camera, a gold fireball ahead | A huge hit, tumbling metal, a cannon blast |
| 0:46 | Stays with the Lancer, tilts down to its treads | The ground shakes. The crystals under the treads turn violet, and the violet spreads across the whole field. The shooting falters | Violet glow racing outward through every crystal | A deep rumble that drowns the drums |

### Shot 10: The Shard (0:47 to 0:55)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:47 | Cut to ground level between the two armies | The ground splits open down the middle of the battlefield. Tanks on both sides brake hard | Violet light pouring from the crack, rocks lifting into the air | Stone cracking. The music stops |
| 0:48 | Low, tilting up slowly | The Shard rises out of the ground | Violet crystal, dust and rock sliding off its sides | A deep rising tone, like a huge glass bell |
| 0:49 | Cut wide, from far back | It keeps rising. The tanks are specks at its foot | The Shard towering over the whole valley, both armies lit violet | The bell tone grows |
| 0:50 | Wide, still | It stops and pulses once. Nothing on the field moves | One violet pulse rolls across both armies | The tone cuts off. Total silence |
| 0:51 | Cut low behind our Lancer, the Shard filling the sky ahead | Still silent. The Lancer's barrels slowly lift toward it. Across the field Arcadian guns turn the same way. The Shard begins to glow | Glow building inside the crystal | Silence for half a second more, then a thin rising ring |
| 0:52 | Stays with the Lancer | Jagged violet lightning forks out into the Terran line. Crystal grows over every tank it touches, ours included | Violet bolts, crystal crusting over hulls, cyan lights going out | Sharp cracks, glass growing, engines dying |
| 0:53 | Swings across to the Arcadian line | The same strike hits the Arcadians. Hover tanks drop to the ground, crusted in crystal | Violet bolts, gold lights going out | The same cracks, hover engines winding down |
| 0:54 | Back to the Shard from far away, still | A fan of violet beams shoots from the Shard's tip straight up into the sky | Violet beams, clouds blown open in a ring around them | A huge choir-like swell |

### Shot 11: Made small (0:55 to 1:00)

| Time | Camera | Action | Effects | Sound |
| --- | --- | --- | --- | --- |
| 0:55 | Hard cut to a far view from orbit, still | Both fleets are small against the planet and still firing at each other. Half a second in, violet beams burst up through the clouds. The first two strike a Terran corvette and an Arcadian corvette, and both explode | Tiny blue and gold flickers, then violet beams far thicker than any ship. Blue triangles and gold cells shattering, two fireballs | Faint distant gunfire, one deep note, two blasts |
| 0:56 | Still | More beams rise and sweep through both lines. Ship after ship is cut apart. About four in five on each side are destroyed | A row of blasts across the frame, blue and gold wrecks tumbling, violet light on everything | Blast after blast, the note holds under them |
| 0:57 | Still | The survivors run, each side its own way. On the left a Terran jump gate snaps open: a flat ring of blue triangles unfolding out of nothing, with a calm mirror surface inside. On the right the Arcadians turn back to their rift | The gate is sharp, flat and steady blue. The rift is round, churning and stormy | A hard electric snap for the gate, a rolling roar for the rift |
| 0:58 | Drifts slowly up, away from the planet | The three-cannon battleship and a few Terran ships plunge through the gate. The Crescent, its shield gone and burning, leads a few Arcadian ships into the rift. A last beam catches one straggler. Then the gate folds flat to a line and vanishes, and the rift curls shut | Blue streaks into the gate, gold streaks into the rift, a final blast, both portals closing as they slide off the bottom of the frame | Two different closing sounds: a clean snap and a long sucking rumble. The note thins out |
| 0:59 | Still, dark sky and stars with an empty middle | Hold on empty sky, where a logo goes later. Fade to black over the last half second | Stars only, one last faint violet flicker from below | Silence, one soft low note at the end |

## 7. Exact frame timing for the key moments

Frames count from the start of the video at 24 per second.

### The Arcadian beam on the flagship

| When | Frame | What happens |
| --- | --- | --- |
| 0:13.00 | 312 | Gold light starts gathering at the tip of the shell ship's hook |
| 0:14.00 | 336 | Beam on, seen in the wide view. It crosses to the dreadnought in 3 frames |
| 0:14.50 | 348 | Cut to beside the dreadnought. Hit triangles are dark blue. A dark ripple spreads outward every 6 frames |
| 0:15.00 | 360 | After one full second the shield breaks. About 30 triangles shatter into splinters |
| 0:15 to 0:15.5 | 360 to 372 | Half a second on the hull. A white-hot spot, plating peeling back |
| 0:15.50 | 372 | The beam bursts out the far side |
| 0:15.5 to 0:16 | 372 to 384 | The beam runs clean through the ship for half a second |
| 0:16.00 | 384 | The beam cuts off within 2 frames |
| 0:16 to 0:17 | 384 to 408 | The flagship's lights go out section by section and it rolls over, burning |

### The barrage

| When | Frame | What happens |
| --- | --- | --- |
| 0:17 to 0:18 | 408 to 432 | The battleship spins one and a half turns and stops hard |
| 0:18 to 0:18.5 | 432 to 444 | Charge. A ribbon snaps round cannon 1, then 2, then 3, four frames each |
| 0:18.50 | 444 | Shot 1 fires from cannon 1. A shot leaves every 6 frames after that, in the order 1, 2, 3, 1, 2, 3, 1, 2, 3, 1 |
| 0:20.75 | 498 | Shot 10 fires. The barrage has lasted two and a quarter seconds |
| Each shot | 12 frames | Flight time from cannon to target |
| 0:19.00 to 0:19.75 | 456 to 474 | Hits 1 to 4 land on the shield. More cells crack with each one |
| 0:20.00 | 480 | Hit 5 shatters the shield |
| 0:20.25 and 0:20.50 | 486 and 492 | Hits 6 and 7 strike the hull and break pieces off |
| 0:20.75 | 498 | Hit 8 punches inside the ship |
| 0:21.00 and 0:21.25 | 504 and 510 | Hits 9 and 10 rip it into three |
| 0:21.25 to 0:22 | 510 to 528 | The blast spreads and the three sections tumble apart |

### The squid

| When | What happens |
| --- | --- |
| 0:27.0 | The first fighter enters from the left edge |
| 0:27.5 | The last fighter leaves on the right |
| 0:28.0 | The squid starts its turn |
| 0:28.5 | Tentacles bundled, the lunge begins |
| 0:30.0 | First grab |
| 0:30.25 | The fighter has stopped dead and is twisted sideways, engines still burning |
| 0:31.0 | The second fighter breaks away at full power. The frigate behind starts to charge |
| 0:31.5 | Second grab. The third fighter escapes upward |
| 0:32.0 | The first fighter is pulled apart |
| 0:32.5 | Its core bursts |
| 0:33.0 | The second fighter is ripped in two and its core bursts |
| 0:33.5 | Blue light on the squid's side. It turns to look |
| 0:34.0 | The frigate's beam hits |
| 0:34.25 | The squid's core blows |
| 0:34.5 | The frigate passes through the cloud |
| 0:34.75 | The camera starts its tilt down to the planet |

Tentacle jobs: four on the first fighter (one holds the body, three pull wings), three on the second, and three spread wide and crackling so the squid's shape stays readable.

### The three violet warnings before the Shard

| When | Where |
| --- | --- |
| 0:38 | Under the crystals as the drop ship comes in, for a quarter of a second |
| 0:42 | Across the valley floor in the wide view, for half a second |
| 0:46 | Under the Lancer's treads, and this time it spreads and stays |

## 8. Effects that will decide the quality

These are the hardest parts and where the comparison will be won or lost. Put your effort here.

- Terran triangle shields that go dark where hit and shatter into splinters
- Gold honeycomb shields that crack a little more with each hit, then shatter
- A sustained beam burning through a ship: entry hole, glowing tunnel, exit burst
- Giant blue comet shots with long tails, cannon recoil, and a large ship losing pieces then breaking into three
- Ten floating tentacles that chase, grab, hold and tear, without looking stiff
- Fire and plasma around the drop ships, and a white-out inside cloud
- A crowd of a few hundred ground units that still reads on a phone
- A tank flipped by a hit
- Violet lightning that grows crystal over a tank
- Violet beams that reach orbit and destroy ships
- Two portals that look nothing alike

## 9. Where you are invited to do better

Anything, but these are open questions the other team has not solved:

- How to make huge ships feel huge at phone size.
- Whether the minute is still too crowded, and what you would cut.
- Lighting and colour grading for dark ships against black space.
- Sound design and music with no words.
- Faster or better-looking rendering than Cycles on CPU at 20 samples.
