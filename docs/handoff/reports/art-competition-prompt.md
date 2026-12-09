# Model brief: two units for a phone RTS (Kesh saucer + Terran fighter)

You are designing two 3D unit models for an original real-time strategy game for Android phones. It is a tribute to classic 1990s 3D RTS games, with modern sci-fi graphics. The camera is a top-down RTS camera tilted about 40-55 degrees, so units appear roughly 60-120 pixels long on a phone screen. The silhouette from above and from a 3/4 view matters most. Small greebles that vanish at that size are wasted triangles.

Make both models fully original. Do not copy or imitate any existing game's units.

## The two factions

**Terran (human):** a near-future military force. Dark gunmetal, almost black, angular armoured panels with hard bevelled edges and visible panel seams. Cyan energy glow on vents, intakes, edge strips and weapon emitters. Small orange accent lights for navigation lights and warning markers. Heavy, purposeful and engineered, like a stealth jet crossed with a tank.

**Kesh (alien):** a very sci-fi hovering species. Smooth curved hulls in etched silver-bronze metal with fine engraved line patterns. Crescent-shaped fins and blades. A glowing gold core orb, with gold energy veins and gold emitters. Organic-mechanical, elegant and a little menacing. No purple. Parts can float detached from the body, as if held by an energy field.

## Unit 1: Kesh saucer ("Disc"), an alien attack aircraft

- A flying saucer that hovers and strafes ground targets.
- It reads instantly as a disc from above, but not as a plain plate. Give it a strong shape language: layered rings, crescent blades around the rim, a raised core dome with the gold orb, and emitters underneath or on the rim.
- Front is +X. The design should still show a clear direction of travel, for example a leading crescent blade or forward emitters.

## Unit 2: Terran fighter ("Falcon"), a human air-superiority jet

- A fast interceptor.
- It needs a distinctive top-down silhouette, not a generic delta. Consider forward-swept or cranked wings, canards, twin tails or an unusual engine layout.
- It needs a readable cockpit canopy, engine glow at the back, and visible weapon points (cannon or missile rails).
- Front is +X.

## Hard technical rules

1. **Triangles:** 2,300 to 2,500 triangles per model after triangulation. Spend them on the silhouette and the big forms, not on tiny bolts.
2. **Texture:** one material per model, using a single 512x512 texture set: base colour plus emissive. A 512 normal map and a 512 ORM (occlusion, roughness, metalness) map are optional. Put panel lines, etching, decals and wear in the texture.
3. **Format:** glTF binary (.glb) with everything embedded. File size under 500 KB per model.
4. **Axes:** in Blender, front is +X and up is +Z. Export with glTF's default Y-up conversion. The origin sits at the model's centre, with the bottom at z = 0. Size it about 4.5 units long; the game rescales it.
5. **Rigid parts only:** no skinning and no bones. Separate moving parts are fine as child objects. A part that should aim independently, such as a turret or gun, goes under an empty named `TurretPivot`.
6. **Optional animation:** you may include one looping clip named `Idle` that uses only rigid object transforms. Examples are a hover bob, spinning rings, or pulsing floating parts. Keep it 2 to 4 seconds and seamless.
7. **Phone budget:** the scene may show up to 192 units at once on a mid-range Android phone. Do not use transparency-heavy tricks, high-poly bevels, or per-model extra materials.

## Deliverables (for each model)

- `kesh_disc.glb` and `terran_falcon.glb`.
- Two renders at 1200x750: a front 3/4 view and a top-down RTS view, on a neutral dark ground.
- The final triangle count and texture sizes.
- Three to five sentences on the design idea.
