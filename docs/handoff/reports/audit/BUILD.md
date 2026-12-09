# Build brief (all fix agents)

Project: TankCommand, single-player phone RTS (TypeScript, three.js, Vite, Capacitor Android). You are working in your own git worktree of the repo, on your own branch. Several other agents are fixing other areas in parallel in their own worktrees; their branches will be merged with yours afterwards, so:
- Stay inside the files you own (listed in your task). If a fix truly needs a small edit in a file you do not own, keep it minimal and local (few lines), and list it in your final message.
- Do not reformat or reorganise code you are not changing. No drive-by renames.

Setup: your worktree has no node_modules. Run `ln -s /home/user/TankCommand/node_modules node_modules` in the worktree root first (do not commit the link; it is git-ignored).

Method:
1. Read your audit report (path in your task). It was written by an outside reviewer and may contain mistakes. For each BUG: open the code and confirm it is real before fixing. Skip ones that are wrong and say so.
2. Fix every confirmed high and medium bug, then as many low ones as are cheap. Then build the fun ideas named in your task. Favour changes a player will feel within the first five minutes.
3. Add or update unit tests (tests/unit, vitest) for behaviour you change. Existing tests that encoded the old buggy behaviour may be updated; do not delete or skip tests to get green.
4. Before each commit run `npm run typecheck` and `npm run lint`, plus the unit tests relevant to your files (`npx vitest run tests/unit/<file>`); before finishing run the whole `npx vitest run` once. Do NOT run Playwright e2e tests or `npm run build` (too slow, shared machine).
5. Commit early and often on your branch with clear messages (work may be cut off at any time; uncommitted work is lost). Do not push. Do not open pull requests.

Standing project rules: touch-first (owner plays on a phone in landscape); performance on low-end phones matters (no per-frame allocations, pool and instance); single-player only; ore buys everything, metal only research; the sim in src/sim must stay deterministic and must serialize any new state (tests/unit/determinism.test.ts); sound is synthesized with Web Audio (no audio files); two art editions, Classic (Terrans vs Arcadians) and Fun (?edition=fun, purple alien "Xylos" replace Terrans); Classic shields never shatter; no new npm dependencies. Player-facing text: short, plain, something a person would say.

Final message (short): your branch name, what you fixed (one line each, grouped), what you verified as not a bug, what you left undone and why, and any edits outside your owned files.

NOTE (overrides Setup above): your worktree already exists at the path given in your task, on the branch given there, with node_modules already linked. cd into it and work ONLY there. Never edit files under /home/user/TankCommand itself or under another agent's worktree. If `git status` shows node_modules as untracked, leave it uncommitted.
