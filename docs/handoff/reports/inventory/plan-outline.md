# Plan outline (stopped 2026-12-09 14:11Z, plans NOT yet written into the doc)

Doc: https://claude.ai/artifact/F4ypVkwo3gfD2mQBpDDKs1 (Summary section written; 5 sections still to fill).
Inventory source reports are the four .md files beside this one. Mushroom/Morels faction and the third-faction campaign: on hold, do not plan.

Sections still to write and the design decisions already made:

Inventory section: tables from the four reports (units, structures, terrain, effects, audio, missions, films, screens, systems, release), status Live / Built not live / Missing / On hold.

A1 Ship fix build (claude/project-thread-29n5hh): typecheck, full unit suite (about 28 failing at merge time), soak AI-07/AI-11, e2e, Android build, AI/balance report, phone play-through, PR. privacy.html "[contact email]" needs David.
A2 Cutscenes (claude/project-thread-ighne0): render classic a3 (resume from partial tar), fun t1 a1 t3 a3, redo classic t1 a1; watch all 12; copy to public/film as cut-human|alien-7|14|22[-fun].mp4; rebase on the fix build (both touch app.ts, screens.ts, router.ts, introFilm.ts); PR.

B1 Fun unit animation set: 24 of 26 Fun units have no part motion. Add pivot nodes with extras.anim in fun-roster-scripts (never rebuild models). Extend structure-only "charge" glow to units; idea: one per-instance charge value driving an emissive band that travels along the body (energy visibly builds, no ball at barrel tip). Enable when:'idle' in game (partMotion.ts:144 is viewer-only). Respect David's rules: weapon turns before hull, Dragonfly tail stiff and fires from the front, Oracle heartbeat pulse.
B2 Fun Arcadian radar: a_s_radar builder in as_.py, packed vehicle + packed extras for unfold, manifest unit.alien.radar_tower_packed.fun.
B3 Small fixes: Glider TurretPivot (both editions), Halo blade ring spin, Classic Arcadian move motion (lightning thrusters), condor_lod reduction, pad and lab unfold, retire poc_tank.
B4 Fun scenery props (8 props, one shared small atlas or plain materials).
B5 Effects: shield, repair beam, build/research complete, upgrade visuals (armor, fire rate, stealth shimmer), drop beam, soft fog edge, water, use fx-library flipbooks, map themes (theme field) and light weather.

C1 Fun text and names: token system for mission text, FACTION_NAMES per edition, Xylos unit names from manifest titles (Manta, Shade, Leech, Coil, Suture, Gaze, Wraith, Razor, Brood, Talon, Lash, Spire), Fun structure names; optional units.fun.json balance overlay. Open for David: who the Xylos are in the Fun story.
C2 Arcadian campaign rewrite: copies are alien_01,02,03,05,08,09,10,11,12,13,14,15,20; near copies 07, 22. Ideas: 01 pick a landing zone and silence the radar on a visible timer; 02 bank ore partly by stealing canisters; 03 ambush a convoy with pre-placed Sentinels; 05 hunt the Watchman trucks before they find your hidden nests; 07 radar calls enemy drops until destroyed; 08 escort Ferriers with metal to the vault; 09 spotter-directed Sunfall fire; 10 hover hit-and-run on depots, no base; 11 starve the colony by killing its economy; 12 start with strike group and 3 packed Siphons only; 13 the Colonel hunts you, kill his Menders first; 14 survive the sally then break in; 15 Dragonflies intercept bomber waves; 20 flip the mercenaries neutral with setRelation; 22 add an evacuation phase. Also 4 new Arcadian maps or swapped corners; visible timers and win payoff.
C3 Films: audio for both opening films (215 sfx wavs in promos/sfx), store trailer from the 54 promo clips, in-engine win/lose stingers, fix weak shots (Classic 1:02-1:10, Fun 0:48-0:52).
C4 Sound library: OGG files, about 12 MB budget, CC0 sources credited, per-faction weapons (Terran, Arcadian, Xylos), UI taps, win/lose stings, ambient loops, 3 music themes calm/combat, non-verbal unit chirps.
C5 Unit glossary: screen from title and pause, live 3D viewer, stats, counters, edition-aware names, glossary.json blurbs.
C6 Backstory (Origins) campaigns: 12 episodes per proposal https://claude.ai/artifact/2oNR7wwmQwSzd4omMHFzJa; needs David's answers to its open questions first.
C8 Skirmish: clear placeholder flags, 3 AI personalities.
Owner-only: Play Console, signing secrets, privacy email, store name, Play Games id, Vercel GITHUB_TOKEN.
