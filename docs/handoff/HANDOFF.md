# TankCommand handoff

Written 2026-12-09 so another agent can take over from GitHub alone. Read this first, then `ASSETS.md`, then `reports/`.
The repo is **public**: never commit keys, keystores, account IDs or personal contact details.

## 1. What it is
A single-player phone-first real-time strategy game (tribute to the 1998 game Armor Command, with original names, art and story). TypeScript, three.js, Vite, deterministic headless sim in `src/sim`, Capacitor wrapper for Google Play. Web build auto-deploys from `main` to https://tankcommand.vercel.app (Vercel). No server or accounts; saves on device (plus optional Play Games cloud saves, built but off). Only server piece: `api/bug-report.ts` (forwards bug reports to GitHub).
- 44-mission campaign (Terrans vs Arcadians; 22 missions per side), 7 skirmish maps, 5 training missions, 3 AI difficulties.
- Monetization plan: free, no ads, one unlock (`full_game_unlock`, about $4-6). First 5 missions per campaign + 2 skirmish maps free.
- Goal after launch: feature freeze; only bug fixes and the yearly Android target-SDK update.
- Not now: multiplayer, iOS, the mushroom/spore faction ("Morels", on hold), backstory "Origins" campaigns, real sound libraries (sound is synthesized with Web Audio).

## 2. Two editions
- **Classic** (default): Terrans (dark angular armored tanks, cyan glow, orange accents) vs Arcadians (hovering curved silver-bronze hulls, gold orb/lightning). Opening film `public/film/opening.mp4`. Classic shields never shatter.
- **Fun** (`?edition=fun`, Settings switch on the unmerged branch): glowing purple **Xylos replace the Terrans**; Arcadians stay (restyled lighter). 26 units, 13 structures, ore/metal sites and ground palette are shipped. Fun opening film `opening-fun.mp4` (shield is destroyed in this one).
- Fun UI text and mission names still say "Terran" (no per-edition names yet). 24 of 26 Fun units have no part animation. Details: `reports/inventory/`.

## 3. Art rules (phone-level)
~2,500 triangles per normal unit, ~5,000 for big units; detail in textures not triangles; 512 px textures per unit type (1024 for big units/terrain), compressed; total art memory under ~100-150 MB, Play download under 150 MB; one shared atlas per faction, variation via tints/decals; animate rigid parts (turrets, treads), bending skeletons rarely; batch repeated units; must pass a low-end phone frame-rate check. Refine approved designs, never rebuild from scratch. Every tank gets recoil/flash/kick. All units must look distinct.
Quality bar for Xylos: the approved "terrifying" 2,500-tri versions (see `docs/handoff/blender-scripts/xylos-examples`, GLBs in ASSETS.md). Weapons must visibly build energy; show both 3/4 and top-down views and movement (turret turns before hull) in review renders.

## 4. Build, test, run
Node 22. `npm ci`, then: `npm run dev` (Vite), `npm run typecheck`, `npm run lint`, `npm test` (vitest), `npm run ai:soak` (long AI soak), `npm run test:e2e` (Playwright; slow, use `PW_BASE_URL` on the unmerged branch to avoid shared preview servers), `npm run build`, `npm run ci` (everything). Android: `npm run cap:sync`; the `Android` GitHub workflow builds a signed AAB and debug APK on pushes to `main`. Version comes from `package.json` (`0.1.1` -> versionCode 101; bump before each Play upload).
Tests carry requirement IDs (`npm run coverage:req`). Read `docs/progress.md`, `docs/decisions.md`, `docs/requirements.md`, `docs/plan-content.md`.

## 5. Branch map (what is on GitHub, 2026-12-09)
main is untouched by the 12-08 push. Nothing below is merged.
| Branch | What | State |
|---|---|---|
| `claude/project-thread-29n5hh` | **Audit fixes + AI/balance rework**, 53 commits ahead of main: all six `push/*` fix branches (sim, render, ui, shell, campaign, balance) merged, plus integration work (counter-attacks, air missions, UI wired to sim, Android save fix, Edition switch, medals, haptics, audio firing 12 events). | typecheck + lint clean. NOT verified: ~28 unit failures at merge time (MSN-03/04 losable missions, CMP-01 winnable missions, TRN-05, AI-17; soak AI-07/AI-11 "hard beats easy"), full e2e (only phone screens 16/16), Android build never run. Last commit in ai.ts/aiData.ts was "WIP (session cut off)". Contents also bundled in `/mnt/project-files/audit-2026-12-08/` (all six push/* heads verified to be ancestors of this branch). |
| `claude/project-thread-ighne0` | **Six new cutscenes** (after missions 7/14/22, both editions): scripts in `tools/cinematics/opening` (`cut_stage.py`, `cut_scenes.py`, `cuts.py`, `run_cuts.sh`), `src/ui/introFilm.ts` wiring, faststart fix, `tests/unit/cutscenes.test.ts` (fails until the 12 mp4s are in `public/film`). | No mp4s on GitHub. 7 of 12 rendered (see ASSETS.md); Classic t1/a1 need re-render with smoke/pod fixes. |
| `claude/fun-structures-unfold-*`, `claude/project-thread-9jcg2e`, `-nvivle`, `-mzym5p` | Fun structures, ore canisters, Fun film v2 | Described in memory as merged (PRs 45-49); squash merges leave these "ahead". Safe to ignore. |
| `claude/project-thread-1milzd` | Google Play Games cloud saves | Merged as PR 25. |
| `claude/project-thread-ga6f1e`, `-v7r2l7`, `-h25c4p`, `-w3pun3`, `-oofzgs`, others | Old art/film/promo/WP work | Historical; check `git log` before reusing. |
| `intro-film` | Early opening-film work | Historical. |
To land the audit work: rebase/merge `29n5hh` onto main, get unit suite, soak and e2e green (fix the failures above), run the Android build, then PR. Then merge the cutscene branch after renders.

## 6. Open work (priority order, from the inventory)
Full list with plans: `reports/inventory/plan-outline.md` and the four catalog reports. Summary: A1 ship the audit-fix build; A2 finish and render cutscenes; B1 Fun unit animation set; B2 Fun Arcadian packed radar; B3-B5 small art/effects; C1 Fun text/names per edition; C2 rewrite 15 mirrored Arcadian missions; C3 film audio/trailer; C4 sound library; C5 glossary; C6 Origins campaigns. Audit findings (47+46+43+38+31 issues): `reports/audit/*.md`. Audits not done: AI/balance report and a phone play-through.

## 7. Rendering
- Blender is `pip install bpy` (headless, CPU only, no GPU). Scripts: `tools/art/`, `tools/fxlib/`, `tools/promos/`, `tools/cinematics/` in the repo; extra Fun/Xylos/Arcadian build scripts in `docs/handoff/blender-scripts/` (many import each other; keep folder structure; some reference `/mnt/project-files` paths, change them).
- Cutscene render: `tools/cinematics/opening/run_cuts.sh <classic|fun> <dest-dir> <scene ids t1 a1 ...>` on branch ighne0. Ship quality 960x432, about 12 s/frame on 4 CPUs, ~1.5-4 h per two-scene group, resumable (skips existing mp4s). Run as a background job and keep the session alive. Output mapping: t1/t2/t3 -> `public/film/cut-human-7/14/22[-fun].mp4`, a1/a2/a3 -> `cut-alien-7/14/22[-fun].mp4`.
- Fun models directory is built by `run_cuts.sh`.

## 8. David's standing rules
- Standing go to merge to `main` when asked-for work is done (he tests in game and rolls back); do not ask for merge OKs or send renders for review; ask only real questions. (Auto-mode may still block merges; use a decision card then.)
- He plays on a phone: prioritize touch. Ore buys everything; metal only research. Unit caps: 64 player + 64 per NPC (max 2 NPCs).
- Run token-efficiently; hard problems first; max two parallel threads. Do not check in on settled decisions.
- Every finished Blender design goes to a second model (Astra/Gemini via the Agent Bridge) for critique before David sees it; show only finished-looking work.
- Use an outside model only for parallel code-audit passes, not art or main coding. No DeepSeek for new work.
- David approves anything posted under his name. Original name required (not "Armor Command"); "tribute to" wording pending attorney check.
- Text style: short, plain, something a person would say.

## 9. Needs David himself (cannot be automated)
See `docs/play-release.md` for the full list. In short: create the Android upload keystore and add the four `ANDROID_*` GitHub secrets; create the app in Play Console and the `full_game_unlock` product; add license testers (closed test: 12 testers x 14 days); Play Games Services setup then paste the project ID (cloud saves stay off until then); final store name and a public contact email for `public/privacy.html` (still "[contact email]"); the keyless GitHub-to-Play upload (Workload Identity) needs the app created by hand first and repo added to the identity provider; attorney check on "tribute to" wording; approve anything published under his name.

## 10. Other handoff material
- `ASSETS.md`: what binaries exist outside git and where they should go.
- `reports/`: audit reports, inventory catalogs, plan outline, UI redesign spec, opening film shot lists.
- Project notes (design history) live in the Claude project memory, not in git; the substance is summarized here and in `docs/`.
